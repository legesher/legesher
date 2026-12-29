"""Guard for every ``[tool.semantic_release]`` config in the workspace (CORE-1852).

python-semantic-release resolves every configured path against the git root:
it finds ``repo_dir`` by walking up to ``.git/`` and never looks at the config
file's own directory or the working directory. A pack config that said
``version_toml = "pyproject.toml:project.version"`` therefore read, and on a
real run would have rewritten, the ROOT ``pyproject.toml``. PSR 10 also
rejects that bare-string form outright, and it ignores keys it does not know
(``version_variable``, a top-level ``upload_to_vcs_release``), so a config can
look complete and move nothing. No pack had ever been released, which is why
none of it had surfaced.

Each config is loaded through PSR's own ``RawConfig`` model, and then checked
for what the model cannot see: every path lies inside the package that owns
the config and exists; the release commit's subject matches the
``chore(release)`` skip the workflows use; tag formats cannot collide; nothing
is spelled in a way PSR ignores. The configs come from the ``pyproject.toml``
files under git, never from a list.

Two release-hygiene rules ride the same configs. Each train counts only the
commits that change its own packages (CORE-2627), checked by running PSR's own
parser over probe commits in a scratch repository. The foundation release
attaches only the three packages, never the root workspace package, and no
commit a train writes names a ticket (CORE-2604).

The language packs sit under ``libs/i18n`` and ship in ``legesher-packs``, not
in a foundation wheel, so the foundation leaves them out twice (CORE-3104):
its ``path_filters`` do not count a commit that changes only pack files, and
its workflow's ``paths`` do not start a run for one.

The workflows that run the trains are checked here too. Each train pushes once
(CORE-2933): ``semantic-release version --no-push`` commits and tags in the
runner, the lock and changelog commits join them, and one ``git push --atomic``
sends the commits and the tag together. semantic-release's own push sends the
commit and then the tag; when GitHub refused the tag, main kept a version no
tag matched, and the train could not run again. Without its push
semantic-release creates no GitHub release, so each train posts the release
for its tag after the push.
"""

from __future__ import annotations

import os
import re
import shlex
import subprocess
import tomllib
from pathlib import Path
from typing import Any

import pytest
import yaml
from git import Repo
from semantic_release.cli.config import RawConfig
from semantic_release.commit_parser import (
    ConventionalCommitMonorepoParser,
    ConventionalCommitMonorepoParserOptions,
    ParsedCommit,
)
from semantic_release.enums import LevelBump

REPO = Path(__file__).resolve().parents[2]
WORKFLOWS = REPO / ".github" / "workflows"
SKIP_MARKER = "chore(release)"
STAMP_SUBJECT = "docs(changelog): stamp release"
STAMP_SKIP = "docs(changelog): stamp"
#: The one build_command step that builds nothing: it writes the foundation's
#: sibling floors into the release commit (CORE-3121).
FLOORS_STEP = "python scripts/write_foundation_sibling_floors.py"
TICKET = re.compile(r"\[[A-Z]+-\d+\]")
FOUNDATION = "pyproject.toml"
#: Where the language packs are generated. They ship in legesher-packs.
PACK_TREE = "libs/i18n/language-packs"
#: The directories each config leaves out of its count, inside the packages it
#: versions. Only the foundation has one: the pack tree lies inside libs/i18n.
LEFT_OUT = {FOUNDATION: [PACK_TREE]}


def _tracked_pyprojects() -> list[Path]:
    output = subprocess.run(
        ["git", "ls-files", "-z", "--", "pyproject.toml", "*/pyproject.toml"],
        cwd=REPO,
        capture_output=True,
        check=True,
    ).stdout
    return [REPO / p for p in output.decode().split("\0") if p]


def _section(pyproject: Path) -> dict[str, Any] | None:
    document = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    return document.get("tool", {}).get("semantic_release")


CONFIGS = {
    pyproject.relative_to(REPO).as_posix(): section
    for pyproject in _tracked_pyprojects()
    if (section := _section(pyproject)) is not None
}
RELEASE_WORKFLOWS = sorted(p.name for p in WORKFLOWS.glob("release-*.yml"))

#: The trains a merge to main starts. Only these can be started again by
#: their own release commit. release-packs.yml is dispatched and commits
#: nothing, so it has no release commit to skip (CORE-3102).
PUSH_TRIGGERED = re.compile(r"^on:\n(?:[ #].*\n)*?  push:", re.M)
TRAIN_WORKFLOWS = [
    name
    for name in RELEASE_WORKFLOWS
    if PUSH_TRIGGERED.search((WORKFLOWS / name).read_text(encoding="utf-8"))
]

configs = pytest.mark.parametrize("config", sorted(CONFIGS), ids=str)


def _owner(config: str) -> Path:
    """The directory whose package this config releases, relative to the root."""
    return Path(config).parent


def _inside(path: str, owner: Path) -> bool:
    """True when ``path`` stays inside ``owner`` without climbing out.

    ``is_relative_to`` does not normalise ``..``, so a path that climbs to the
    root through the owner's directory is rejected by name.
    """
    candidate = Path(path)
    if ".." in candidate.parts or candidate.is_absolute():
        return False
    return owner == Path(".") or candidate.is_relative_to(owner)


def _package_dirs(config: str) -> list[str]:
    """The directories of the packages a config versions, read from its version_toml.

    The root config versions the root ``pyproject.toml`` too, but the root
    workspace package is never published, so the root itself is not one of them.
    """
    dirs = {
        Path(entry.partition(":")[0]).parent.as_posix()
        for entry in CONFIGS[config].get("version_toml", [])
    }
    dirs.discard(".")
    return sorted(dirs)


def test_the_discovery_found_every_train() -> None:
    assert len(CONFIGS) >= 4, f"only {sorted(CONFIGS)} carry a semantic-release config"
    assert "pyproject.toml" in CONFIGS, "the foundation (root) config is missing"


#: Where the language packs live. They ship in one package, legesher-packs,
#: released by release-packs.yml, which is not a semantic-release train.
LANGUAGE_PACKS = Path("libs/i18n/language-packs")


def test_no_language_pack_carries_a_release_config() -> None:
    """Each of the 56 packs once carried a config for its own train.

    That train was switched off and never ran, and the configs went with it
    (CORE-2414). A config here again would read as if a pack were released on
    its own.
    """
    packs = sorted(c for c in CONFIGS if Path(c).is_relative_to(LANGUAGE_PACKS))
    assert not packs, (
        f"{len(packs)} language packs carry a [tool.semantic_release] config, "
        f"first {packs[:3]}; every pack ships in legesher-packs instead"
    )


@configs
def test_psr_10_loads_the_config(config: str) -> None:
    RawConfig.model_validate(CONFIGS[config])


@configs
def test_no_key_psr_ignores(config: str) -> None:
    """A key PSR does not read is a setting that is not in force.

    ``version_variable`` (singular) and the top-level ``upload_to_vcs_release``
    and ``upload_to_pypi`` were all silently dropped by PSR 10.
    """
    unknown = sorted(set(CONFIGS[config]) - set(RawConfig.model_fields))
    assert not unknown, f"{config}: PSR 10 ignores {unknown}"


@configs
def test_version_files_belong_to_the_owner(config: str) -> None:
    section = CONFIGS[config]
    owner = _owner(config)
    toml_entries = section.get("version_toml")
    assert isinstance(toml_entries, list) and toml_entries, (
        f"{config}: version_toml must be a non-empty list, got {toml_entries!r}"
    )
    assert f"{config}:project.version" in toml_entries, (
        f"{config}: version_toml does not name this file's own project.version"
    )
    for entry in [*toml_entries, *section.get("version_variables", [])]:
        path, _, key = entry.partition(":")
        assert key, f"{config}: {entry!r} has no :key"
        assert _inside(path, owner), f"{config}: {entry!r} lies outside {owner}/"
        assert (REPO / path).is_file(), f"{config}: {entry!r} does not exist"
    for entry in section.get("version_variables", []):
        path, _, key = entry.partition(":")
        # PSR's own search accepts `=` or `:` after the key, so a JSON file
        # (`"version": "x.y.z"`, key spelled with its quotes) qualifies as
        # well as a Python or TOML `__version__ = "x.y.z"`.
        pattern = re.compile(rf"^\s*{re.escape(key)}\s*[:=]\s*['\"]", re.M)
        assert pattern.search((REPO / path).read_text(encoding="utf-8")), (
            f"{config}: {path} declares no {key}"
        )


@configs
def test_changelog_and_dist_belong_to_the_owner(config: str) -> None:
    section = CONFIGS[config]
    owner = _owner(config)
    loaded = RawConfig.model_validate(section)
    changelog = loaded.changelog.default_templates.changelog_file
    if owner != Path("."):
        assert "default_templates" in section.get("changelog", {}), (
            f"{config}: changelog_file is not set, so a run without --no-changelog "
            "rewrites the repo-root CHANGELOG.md"
        )
    assert _inside(changelog, owner), (
        f"{config}: changelog_file {changelog!r} lies outside {owner}/"
    )
    assert (REPO / changelog).is_file(), (
        f"{config}: changelog_file {changelog!r} does not exist"
    )
    for pattern in loaded.publish.dist_glob_patterns:
        assert _inside(pattern, owner), (
            f"{config}: dist_glob_patterns entry {pattern!r} lies outside {owner}/, "
            "so the GitHub release would get no wheel"
        )


@configs
def test_release_commit_matches_the_workflow_skip(config: str) -> None:
    message = CONFIGS[config].get("commit_message", "")
    assert message.startswith(f"{SKIP_MARKER}:"), (
        f"{config}: commit_message {message!r} does not start with '{SKIP_MARKER}:', "
        "so the release commit retriggers its own train and ci.yml"
    )
    assert "{version}" in message, f"{config}: commit_message carries no {{version}}"


@configs
def test_release_commit_author_is_an_email_address(config: str) -> None:
    """PSR's default author is a bare word with no ``@``, which author-validating
    tooling downstream rejects."""
    author = CONFIGS[config].get("commit_author", "")
    assert "@" in author, f"{config}: commit_author {author!r} is not an email address"


@configs
def test_parser_is_conventional_with_pinned_defaults(config: str) -> None:
    section = CONFIGS[config]
    assert section.get("commit_parser") == "conventional-monorepo", (
        f"{config}: commit_parser {section.get('commit_parser')!r}; the plain 'conventional' "
        "parser counts every commit in the repository, and 'angular' is removed in PSR 11"
    )
    options = section.get("commit_parser_options", {})
    for key in ("parse_squash_commits", "ignore_merge_commits"):
        assert options.get(key) is False, (
            f"{config}: commit_parser_options.{key} must be pinned to false; "
            "the conventional parser's default differs from angular's"
        )


@configs
def test_path_filters_name_the_packages_the_config_versions(config: str) -> None:
    filters = CONFIGS[config].get("commit_parser_options", {}).get("path_filters")
    assert filters, (
        f"{config}: commit_parser_options.path_filters is not set, so the train counts "
        "every commit in the repository"
    )
    counted = sorted(f for f in filters if not f.startswith("!"))
    left_out = sorted(f[1:] for f in filters if f.startswith("!"))
    assert counted == _package_dirs(config), (
        f"{config}: path_filters {filters!r} differ from the packages it versions, "
        f"{_package_dirs(config)!r}"
    )
    assert left_out == LEFT_OUT.get(config, []), (
        f"{config}: path_filters {filters!r} leave out {left_out!r}; this config "
        f"should leave out {LEFT_OUT.get(config, [])!r}"
    )


@pytest.fixture(scope="module")
def probe_repo(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, dict[str, str]]:
    """A scratch repository with one ``fix:`` commit per package directory.

    Returns its root and the commit sha for each directory, plus ``"."`` for a
    commit that changes only a root file.
    """
    root = tmp_path_factory.mktemp("probe-repo")
    repo = Repo.init(root)
    writer = repo.config_writer()
    writer.set_value("user", "name", "probe")
    writer.set_value("user", "email", "probe@example.invalid")
    writer.release()
    shas: dict[str, str] = {}
    dirs = sorted({d for config in CONFIGS for d in _package_dirs(config)})
    for directory in [".", *dirs]:
        target = root / directory / "probe.txt"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(directory, encoding="utf-8")
        repo.index.add([target.relative_to(root).as_posix()])
        shas[directory] = repo.index.commit(f"fix: probe {directory}").hexsha
    return root, shas


@configs
def test_a_train_counts_only_its_own_packages_commits(
    config: str,
    probe_repo: tuple[Path, dict[str, str]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A ``fix:`` in the config's own package bumps it; one anywhere else does not.

    PSR resolves ``path_filters`` against the working directory, and every
    train runs from the repository root, so the probe runs from the scratch
    repository's root.
    """
    root, shas = probe_repo
    monkeypatch.chdir(root)
    loaded = RawConfig.model_validate(CONFIGS[config])
    parser = ConventionalCommitMonorepoParser(
        ConventionalCommitMonorepoParserOptions(**loaded.commit_parser_options)
    )
    repo = Repo(root)

    def bump(directory: str) -> LevelBump:
        [result] = parser.parse(repo.commit(shas[directory]))
        return result.bump if isinstance(result, ParsedCommit) else LevelBump.NO_RELEASE

    own = _package_dirs(config)
    elsewhere = [".", next(d for d in ("libs/core", "libs/mcp") if d not in own)]
    for directory in own:
        assert bump(directory) == LevelBump.PATCH, (
            f"{config}: a fix: under {directory}/ does not bump it"
        )
    for directory in elsewhere:
        assert bump(directory) == LevelBump.NO_RELEASE, (
            f"{config}: a fix: under {directory}/ bumps it, though it versions only {own}"
        )


def _tracked(*pathspecs: str) -> list[str]:
    output = subprocess.run(
        ["git", "ls-files", "-z", "--", *pathspecs],
        cwd=REPO,
        capture_output=True,
        check=True,
    ).stdout
    return [p for p in output.decode().split("\0") if p]


def _one_of_each_kind(paths: list[str]) -> list[str]:
    """One tracked pack-tree path for each kind of file the tree holds.

    Two paths are the same kind when they differ only in the language: the
    folder under ``<tree>/<target>/`` and the module named after it.
    """
    kinds: dict[str, str] = {}
    depth = len(Path(PACK_TREE).parts)
    for path in sorted(paths):
        parts = Path(path).parts
        if len(parts) > depth + 2:
            code = parts[depth + 1]
            kind = "/".join(
                part.removesuffix(f"_{code}") + "_<code>"
                if part.endswith(f"_{code}")
                else part
                for part in (*parts[: depth + 1], "<code>", *parts[depth + 2 :])
            )
        else:
            kind = path
        kinds.setdefault(kind, path)
    return sorted(kinds.values())


PACK_TREE_FILES = _tracked(PACK_TREE)
PACK_TREE_KINDS = _one_of_each_kind(PACK_TREE_FILES)


def test_the_pack_tree_kinds_were_found() -> None:
    assert len(PACK_TREE_FILES) > 300, (
        f"only {len(PACK_TREE_FILES)} files under {PACK_TREE}"
    )
    names = {Path(p).name for p in PACK_TREE_KINDS}
    assert {"__init__.py", "pyproject.toml", "version-index.yml"} <= names, names
    assert any(
        Path(p).suffix == ".yml" and Path(p).parent.name == "packs"
        for p in PACK_TREE_KINDS
    )


def _foundation_bump(
    root: Path, files: list[str], monkeypatch: pytest.MonkeyPatch
) -> LevelBump:
    """What a ``fix:`` commit that changes ``files`` does to the foundation."""
    repo = Repo.init(root)
    writer = repo.config_writer()
    writer.set_value("user", "name", "probe")
    writer.set_value("user", "email", "probe@example.invalid")
    writer.release()
    for name in files:
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(name, encoding="utf-8")
    repo.index.add(files)
    commit = repo.index.commit("fix: probe")
    monkeypatch.chdir(root)
    loaded = RawConfig.model_validate(CONFIGS[FOUNDATION])
    parser = ConventionalCommitMonorepoParser(
        ConventionalCommitMonorepoParserOptions(**loaded.commit_parser_options)
    )
    [result] = parser.parse(commit)
    return result.bump if isinstance(result, ParsedCommit) else LevelBump.NO_RELEASE


@pytest.mark.parametrize("path", PACK_TREE_KINDS, ids=str)
def test_the_foundation_does_not_count_a_pack_file(
    path: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A ``fix:`` that changes only a file of the pack tree cuts no foundation release.

    The packs ship in legesher-packs. While the legesher-i18n wheel carried a
    copy of them, a pack commit had to bump the foundation; no wheel of the
    foundation carries a pack file now (CORE-3104).
    """
    assert _foundation_bump(tmp_path, [path], monkeypatch) == LevelBump.NO_RELEASE, (
        f"{FOUNDATION}: a fix: that changes only {path} bumps the foundation; "
        f"path_filters are {CONFIGS[FOUNDATION]['commit_parser_options']['path_filters']!r}"
    )


def test_the_foundation_does_not_count_a_commit_of_every_pack_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert (
        _foundation_bump(tmp_path, PACK_TREE_FILES, monkeypatch) == LevelBump.NO_RELEASE
    ), (
        f"{FOUNDATION}: a fix: that changes all {len(PACK_TREE_FILES)} files under "
        f"{PACK_TREE} and nothing else bumps the foundation"
    )


@pytest.mark.parametrize(
    "beside",
    [
        "libs/i18n/legesher_i18n/pack_loader.py",
        "libs/i18n/pyproject.toml",
        f"{PACK_TREE}-notes/probe.txt",
        f"{PACK_TREE}.md",
    ],
    ids=str,
)
def test_the_foundation_still_counts_what_lies_beside_the_pack_tree(
    beside: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Leaving the tree out must not leave out its neighbours, and a commit
    that changes a pack file and an engine file still counts."""
    assert _foundation_bump(tmp_path, [beside], monkeypatch) == LevelBump.PATCH, (
        f"{FOUNDATION}: a fix: that changes {beside} no longer bumps the foundation"
    )
    together = tmp_path / "together"
    assert (
        _foundation_bump(together, [PACK_TREE_KINDS[0], beside], monkeypatch)
        == LevelBump.PATCH
    ), (
        f"{FOUNDATION}: a fix: that changes {beside} and a pack file no longer "
        "bumps the foundation"
    )


def _path_pattern(pattern: str) -> re.Pattern[str]:
    """A workflow ``paths`` pattern as a regular expression.

    Only what the foundation workflow uses: ``**`` matches any characters,
    ``*`` any but ``/``, everything else itself.
    """
    out = []
    for piece in re.split(r"(\*\*|\*)", pattern):
        out.append(
            ".*" if piece == "**" else "[^/]*" if piece == "*" else re.escape(piece)
        )
    return re.compile("".join(out))


def _starts_a_run(paths: list[str], changed: str) -> bool:
    """GitHub's rule for ``paths``: the last pattern that matches a file decides,
    and a pattern that begins with ``!`` takes the file out again."""
    included = False
    for pattern in paths:
        negated = pattern.startswith("!")
        if _path_pattern(pattern[1:] if negated else pattern).fullmatch(changed):
            included = not negated
    return included


def _foundation_push_paths() -> list[str]:
    document = yaml.safe_load(
        (WORKFLOWS / "release-foundation.yml").read_text(encoding="utf-8")
    )
    # PyYAML reads the key `on` as the boolean True (YAML 1.1).
    triggers = document.get("on", document.get(True))
    paths = triggers["push"]["paths"]
    unread = [p for p in paths if not re.fullmatch(r"!?[A-Za-z0-9_./*-]+", p)]
    assert not unread, (
        f"release-foundation.yml uses paths patterns this test cannot read: {unread}"
    )
    return paths


def test_a_push_of_only_pack_files_starts_no_foundation_run() -> None:
    """The foundation workflow waits at the release environment for an approval.

    A pack change used to queue one such run, though the run could release
    nothing of the pack once the wheel stopped carrying the packs.
    """
    paths = _foundation_push_paths()
    started = [p for p in PACK_TREE_FILES if _starts_a_run(paths, p)]
    assert not started, (
        f"release-foundation.yml starts a run for {len(started)} pack files, first "
        f"{started[:3]}; its paths are {paths}"
    )


def test_a_push_to_a_foundation_package_still_starts_a_run() -> None:
    paths = _foundation_push_paths()
    package_files = [
        p
        for directory in _package_dirs(FOUNDATION)
        for p in _tracked(directory)
        if not p.startswith(f"{PACK_TREE}/")
    ]
    assert len(package_files) > 500, len(package_files)
    silent = [p for p in package_files if not _starts_a_run(paths, p)]
    assert not silent, (
        f"release-foundation.yml starts no run for {len(silent)} files of the "
        f"foundation packages, first {silent[:3]}; its paths are {paths}"
    )
    assert _starts_a_run(paths, "pyproject.toml"), (
        "the root config no longer starts a run"
    )
    assert _starts_a_run(paths, f"{PACK_TREE}-notes/probe.txt"), (
        "a directory beside the pack tree no longer starts a run"
    )


def test_the_workflow_and_the_count_leave_out_the_same_directories() -> None:
    """One rule in two places: what starts no run must also count for nothing,
    or a later commit's run would release the earlier pack commit."""
    paths = _foundation_push_paths()
    workflow = sorted(p[1:].removesuffix("/**") for p in paths if p.startswith("!"))
    assert workflow == LEFT_OUT[FOUNDATION], (
        f"release-foundation.yml leaves out {workflow}; the root path_filters "
        f"leave out {LEFT_OUT[FOUNDATION]}"
    )


def test_the_foundation_release_carries_no_root_package() -> None:
    """The root config builds and uploads only the three foundation packages.

    ``build_command = "uv build"`` at the root built the root workspace
    package, and ``dist/*`` uploaded it to every foundation GitHub release.
    The step that writes the sibling floors builds nothing.
    """
    loaded = RawConfig.model_validate(CONFIGS[FOUNDATION])
    packages = _package_dirs(FOUNDATION)
    steps = re.split(r"&&|\|\||[;\n]", loaded.build_command or "")
    for step in filter(None, (s.strip() for s in steps)):
        if step == FLOORS_STEP:
            assert (REPO / step.split()[1]).is_file(), (
                f"{FOUNDATION}: {step!r} runs no file"
            )
            continue
        assert "--package" in step or any(d in step for d in packages), (
            f"{FOUNDATION}: build_command step {step!r} builds the root workspace package"
        )
    # Checked whatever upload_to_vcs_release says: PSR 10.6.1 stores that flag
    # and never reads it, so `semantic-release publish` uploads every glob.
    for pattern in loaded.publish.dist_glob_patterns:
        assert any(_inside(pattern, Path(d)) for d in packages), (
            f"{FOUNDATION}: publish.dist_glob_patterns entry {pattern!r} lies outside "
            f"{packages}, so the GitHub release attaches the root workspace package"
        )


@pytest.mark.parametrize("workflow", RELEASE_WORKFLOWS, ids=str)
def test_train_commits_name_no_ticket(workflow: str) -> None:
    """A train's own commits land on main and in every release; a ticket id there
    names whatever ticket wrote the line, long after it closed."""
    text = (WORKFLOWS / workflow).read_text(encoding="utf-8")
    for message in re.findall(r"git commit\b[^\n]*?-m\s+\"([^\"]+)\"", text):
        assert not TICKET.search(message), f"{workflow}: the train commits {message!r}"


STAMPING_WORKFLOWS = [
    name
    for name in RELEASE_WORKFLOWS
    if "stamp-changelog-release.py" in (WORKFLOWS / name).read_text(encoding="utf-8")
]


def test_the_discovery_found_every_stamping_train() -> None:
    assert len(STAMPING_WORKFLOWS) >= 3, f"only {STAMPING_WORKFLOWS} stamp a changelog"


@pytest.mark.parametrize("workflow", STAMPING_WORKFLOWS, ids=str)
def test_stamp_commits_match_the_skip(workflow: str) -> None:
    text = (WORKFLOWS / workflow).read_text(encoding="utf-8")
    subjects = re.findall(
        r"git commit\b[^\n]*?-m\s+\"(docs\(changelog\)[^\"]*)\"", text
    )
    assert subjects, f"{workflow}: stamps a changelog but commits no {STAMP_SUBJECT!r}"
    assert set(subjects) == {STAMP_SUBJECT}, f"{workflow}: stamp subjects {subjects}"
    assert STAMP_SKIP in text, (
        f"{workflow}: no {STAMP_SKIP!r} skip for its stamp commit"
    )


def test_tag_formats_cannot_collide() -> None:
    formats = {
        config: section.get("tag_format", "") for config, section in CONFIGS.items()
    }
    for config, tag_format in formats.items():
        assert "{version}" in tag_format, (
            f"{config}: tag_format {tag_format!r} has no {{version}}"
        )
    duplicates = {
        tag_format: [c for c, f in formats.items() if f == tag_format]
        for tag_format in set(formats.values())
        if list(formats.values()).count(tag_format) > 1
    }
    assert not duplicates, f"two trains share a tag_format: {duplicates}"


def test_every_release_workflow_but_the_dispatched_packs_run_is_a_train() -> None:
    assert set(RELEASE_WORKFLOWS) - set(TRAIN_WORKFLOWS) == {"release-packs.yml"}
    text = (WORKFLOWS / "release-packs.yml").read_text(encoding="utf-8")
    assert "git commit" not in text, "release-packs.yml commits nothing"


@pytest.mark.parametrize("workflow", TRAIN_WORKFLOWS, ids=str)
def test_release_trains_skip_their_own_release_commit(workflow: str) -> None:
    text = (WORKFLOWS / workflow).read_text(encoding="utf-8")
    assert SKIP_MARKER in text, (
        f"{workflow}: no '{SKIP_MARKER}' skip, so a release commit retriggers the train"
    )


@pytest.mark.parametrize("workflow", RELEASE_WORKFLOWS, ids=str)
def test_per_package_trains_run_from_the_root_without_a_changelog(
    workflow: str,
) -> None:
    """A per-package `version` names its config with -c and passes --no-changelog.

    Changelogs here are hand-written and stamped, never generated, and the
    foundation's root changelog must not be rewritten by another package's
    release.
    """
    text = (WORKFLOWS / workflow).read_text(encoding="utf-8")
    runs_semantic_release = False
    for line in text.splitlines():
        if re.search(r"semantic[-_]release\b.*\bversion\b", line) and " -c " in line:
            assert "--no-changelog" in line, (
                f"{workflow}: {line.strip()!r} lacks --no-changelog"
            )
        if re.search(r"semantic[-_]release\b", line) and not line.lstrip().startswith(
            "#"
        ):
            runs_semantic_release = True
    if runs_semantic_release:
        assert "working-directory:" not in text, (
            f"{workflow}: a step runs from a working-directory; semantic-release "
            "resolves paths against the git root regardless, so every train runs "
            "from the root with an explicit -c (CORE-1852)"
        )


# One atomic push per train (CORE-2933). Every workflow is read, not only the
# release-*.yml files, so a release cut from anywhere is held to the same rule.
# A step's `run` is read close to the way bash reads it: comments dropped,
# continuation lines joined, `&&`, `||`, `;`, `|` and `&` separating commands,
# and shell keywords, `env` and assignments before a command skipped. So neither
# `... # --no-push` nor `if ! git push ...` nor `git commit ... && git push`
# slips past. It is not a shell parser: a construct it cannot read (a quote
# spanning lines, a here-document) is read as plain words.
RELEASE_GATE = "steps.semantic-release.outputs.release_created == 'true'"
GATES = {RELEASE_GATE, f"${{{{ {RELEASE_GATE} }}}}"}
TAG_FROM_VERSION_STEP = "${{ steps.semantic-release.outputs.tag }}"
MAIN_REFSPECS = {
    "main",
    "main:main",
    "HEAD:main",
    "HEAD:refs/heads/main",
    "refs/heads/main",
}
# `version` flags that only print or rehearse: such a call commits, tags and
# pushes nothing.
PRINT_ONLY = {
    "--noop",
    "--print",
    "--print-tag",
    "--print-last-released",
    "--print-last-released-tag",
}
SEPARATORS = {"&&", "||", ";", ";;", "|", "|&", "&", "(", ")"}
ASSIGNMENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=")
# Words that come before the command they run: shell keywords, and commands
# that run the rest of their line.
PREFIXES = {
    "if",
    "then",
    "elif",
    "else",
    "do",
    "while",
    "until",
    "!",
    "{",
    "time",
    "command",
    "exec",
    "nohup",
}
# Bash starts a comment only at a `#` that begins a word; shlex starts one at
# any `#`. A `#` after another character (`${TAG#v}`) is hidden from shlex.
MID_WORD_HASH = re.compile(r"(?<=\S)#")
HIDDEN_HASH = "\x00"
# Options that take a value, so the value is not read as the next word.
GIT_VALUE_OPTIONS = {
    "-C",
    "-c",
    "--git-dir",
    "--work-tree",
    "--namespace",
    "--exec-path",
}
PUSH_VALUE_OPTIONS = {"-o", "--push-option", "--repo", "--receive-pack", "--exec"}
UV_VALUE_OPTIONS = {
    "--with",
    "--python",
    "-p",
    "--group",
    "--extra",
    "--package",
    "--directory",
    "--project",
    "--from",
}
ENV_VALUE_OPTIONS = {"-u", "--unset", "-C", "--chdir", "-S", "--split-string"}
SR_VALUE_OPTIONS = {"-c", "--config"}


def _commands(script: str) -> list[list[str]]:
    """The simple commands of a step's ``run``, each as its words."""
    commands: list[list[str]] = []
    for line in script.replace("\\\n", " ").splitlines():
        hidden = MID_WORD_HASH.sub(HIDDEN_HASH, line)
        lexer = shlex.shlex(hidden, posix=True, punctuation_chars=True)
        lexer.whitespace_split = True
        try:
            words = [word.replace(HIDDEN_HASH, "#") for word in lexer]
        except ValueError:  # an unbalanced quote; no train writes one
            words = line.split()
        command: list[str] = []
        for word in [*words, ";"]:
            if word in SEPARATORS:
                if command:
                    commands.append(command)
                command = []
            else:
                command.append(word)
    return commands


def _skip_options(words: list[str], takes_value: set[str]) -> list[str]:
    """``words`` from its first word that is not an option or an option's value."""
    index = 0
    while index < len(words) and words[index].startswith("-"):
        index += 2 if words[index] in takes_value else 1
    return words[index:]


def _program(words: list[str]) -> list[str]:
    """The command a line of words runs: leading keywords (``if``, ``!``, ...),
    ``env`` with its options, and ``NAME=value`` assignments skipped."""
    index = 0
    while index < len(words):
        word = words[index]
        if word in PREFIXES or ASSIGNMENT.match(word):
            index += 1
        elif word == "env":
            index += 1
            while index < len(words) and words[index].startswith("-"):
                index += 2 if words[index] in ENV_VALUE_OPTIONS else 1
        else:
            break
    return words[index:]


def _name(word: str) -> str:
    """A program word without its directory: ``.venv/bin/semantic-release``."""
    return os.path.basename(word)


def _git(words: list[str]) -> tuple[str, list[str]] | None:
    """(subcommand, its arguments) for a git command, global options skipped."""
    words = _program(words)
    if not words or _name(words[0]) != "git":
        return None
    rest = _skip_options(words[1:], GIT_VALUE_OPTIONS)
    return (rest[0], rest[1:]) if rest else None


def _semantic_release(
    words: list[str],
) -> tuple[str | None, str | None, list[str]] | None:
    """(config, subcommand, every flag) for a semantic-release command, run
    directly or by path, through ``uv run``, ``uv tool run`` or ``uvx``, or as
    ``python -m semantic_release``."""
    words = _program(words)
    if [_name(w) for w in words[:3]] == ["uv", "tool", "run"]:
        words = _skip_options(words[3:], UV_VALUE_OPTIONS)
    elif [_name(w) for w in words[:2]] == ["uv", "run"]:
        words = _skip_options(words[2:], UV_VALUE_OPTIONS)
    elif words and _name(words[0]) == "uvx":
        words = _skip_options(words[1:], UV_VALUE_OPTIONS)
    is_python = len(words) > 2 and re.fullmatch(r"python[\d.]*", _name(words[0]))
    if is_python and words[1:3] == ["-m", "semantic_release"]:
        words = ["semantic-release", *words[3:]]
    if not words or _name(words[0]) not in {"semantic-release", "semantic_release"}:
        return None
    arguments = words[1:]
    config = next(
        (
            arguments[i + 1]
            for i, word in enumerate(arguments[:-1])
            if word in SR_VALUE_OPTIONS
        ),
        None,
    )
    rest = _skip_options(arguments, SR_VALUE_OPTIONS)
    flags = [word for word in arguments if word.startswith("-")]
    return config, (rest[0] if rest else None), flags


def _cuts_a_release(words: list[str]) -> bool:
    call = _semantic_release(words)
    return bool(call) and call[1] == "version" and not PRINT_ONLY.intersection(call[2])


def _jobs(workflow: str) -> dict[str, list[dict[str, Any]]]:
    document = yaml.safe_load((WORKFLOWS / workflow).read_text(encoding="utf-8"))
    return {
        name: job.get("steps") or []
        for name, job in (document.get("jobs") or {}).items()
    }


def _step_commands(steps: list[dict[str, Any]]) -> list[tuple[int, list[str]]]:
    """Every simple command of a job, with the index of the step that runs it."""
    return [
        (index, words)
        for index, step in enumerate(steps)
        for words in _commands(step.get("run") or "")
    ]


def _pushes(steps: list[dict[str, Any]]) -> list[tuple[int, list[str]]]:
    return [
        (index, words)
        for index, words in _step_commands(steps)
        if (_git(words) or ("",))[0] == "push"
    ]


def _shown(words: list[str]) -> str:
    return shlex.join(words)


ALL_WORKFLOWS = sorted(
    p.name for p in [*WORKFLOWS.glob("*.yml"), *WORKFLOWS.glob("*.yaml")]
)
VERSIONING_JOBS = [
    (workflow, job)
    for workflow in ALL_WORKFLOWS
    for job, steps in _jobs(workflow).items()
    if any(_cuts_a_release(words) for _, words in _step_commands(steps))
]
versioning_jobs = pytest.mark.parametrize(
    ("workflow", "job"), VERSIONING_JOBS, ids=[f"{w}:{j}" for w, j in VERSIONING_JOBS]
)


def test_the_discovery_found_every_versioning_job() -> None:
    # Foundation, MCP and language server have one job each. Every train that
    # stamps a changelog cuts its version in one of them.
    assert len(VERSIONING_JOBS) >= 3, f"only {VERSIONING_JOBS} run semantic-release version"
    versioning = {workflow for workflow, _ in VERSIONING_JOBS}
    assert set(STAMPING_WORKFLOWS) <= versioning, (
        f"{sorted(set(STAMPING_WORKFLOWS) - versioning)} stamp a changelog but no job "
        "in them was recognised as running semantic-release version"
    )


@versioning_jobs
def test_trains_version_without_pushing(workflow: str, job: str) -> None:
    """``version`` leaves the commit and the tag in the runner; the job pushes them."""
    for _, words in _step_commands(_jobs(workflow)[job]):
        if not _cuts_a_release(words):
            continue
        flags = _semantic_release(words)[2]
        assert "--no-push" in flags and "--push" not in flags, (
            f"{workflow} job {job!r}: {_shown(words)!r} lets semantic-release push the "
            "release commit and then its tag, so a refused tag leaves a version on main "
            "that no tag matches (CORE-2933); pass --no-push and push once, with --atomic"
        )


@versioning_jobs
def test_trains_run_their_build_command(workflow: str, job: str) -> None:
    """``--skip-build`` drops the config's build command, and with it every
    edit the command makes to the release commit. The foundation's writes its
    sibling floors there (CORE-3121). No train passes the flag, so a build
    command added to any config later is run."""
    for _, words in _step_commands(_jobs(workflow)[job]):
        if not _cuts_a_release(words):
            continue
        flags = _semantic_release(words)[2]
        assert "--skip-build" not in flags, (
            f"{workflow} job {job!r}: {_shown(words)!r} skips the config's build command, "
            "so the release commit goes out without what that command writes"
        )


@versioning_jobs
def test_each_train_pushes_once_atomically(workflow: str, job: str) -> None:
    """One push, after every commit and tag the job makes, carrying main and the tag."""
    steps = _jobs(workflow)[job]
    pushes = _pushes(steps)
    assert len(pushes) == 1, (
        f"{workflow} job {job!r} pushes {len(pushes)} times "
        f"{[_shown(words) for _, words in pushes]}; a train sends its commits and its "
        "tag in one atomic push (CORE-2933)"
    )
    push_index, push = pushes[0]
    arguments = (_git(push) or ("", []))[1]
    assert "--atomic" in arguments, (
        f"{workflow} job {job!r}: {_shown(push)!r} is not atomic, so GitHub can take "
        "main and refuse the tag"
    )
    refspecs = _skip_options(arguments, PUSH_VALUE_OPTIONS)[1:]  # after the remote
    refspecs = [word for word in refspecs if not word.startswith("-")]
    assert MAIN_REFSPECS & set(refspecs), (
        f"{workflow} job {job!r}: {_shown(push)!r} does not push main"
    )
    assert [r for r in refspecs if r.startswith("refs/tags/")] == [
        "refs/tags/${TAG}"
    ], (
        f"{workflow} job {job!r}: {_shown(push)!r} must push exactly the release tag, "
        "refs/tags/${TAG}"
    )
    step = steps[push_index]
    assert (step.get("env") or {}).get("TAG") == TAG_FROM_VERSION_STEP, (
        f"{workflow} job {job!r}: the push step's TAG is not {TAG_FROM_VERSION_STEP}, the "
        "tag the version step made and checked"
    )
    assert str(step.get("if", "")).strip() in GATES, (
        f"{workflow} job {job!r}: the push step's `if:` is not `{RELEASE_GATE}`, so it "
        "runs when no release was made (pushing main and the last tag again, which fails "
        "once main has moved) or after an earlier step failed"
    )
    late = [
        _shown(words)
        for index, words in _step_commands(steps)
        if index >= push_index
        and (index, words) != (push_index, push)
        and ((_git(words) or ("",))[0] in {"commit", "tag"} or _cuts_a_release(words))
    ]
    assert not late, (
        f"{workflow} job {job!r}: {late} run at or after the push, so what they make "
        "never reaches main in it"
    )


@versioning_jobs
def test_each_train_posts_its_release_after_the_push(workflow: str, job: str) -> None:
    """Without its push semantic-release creates no GitHub release, so the job
    posts the release for the tag itself: after the push, from the same config."""
    steps = _jobs(workflow)[job]
    commands = _step_commands(steps)
    pushes = _pushes(steps)
    assert pushes, f"{workflow} job {job!r} never pushes"
    push_index = pushes[0][0]
    configs = {
        _semantic_release(words)[0] for _, words in commands if _cuts_a_release(words)
    }
    posts = []
    for index, words in commands:
        call = _semantic_release(words)
        if call and call[1] == "changelog" and "--post-to-release-tag" in call[2]:
            posts.append((index, words, call))
    assert posts, (
        f"{workflow} job {job!r} never runs `semantic-release changelog "
        "--post-to-release-tag`, so its releases would have no GitHub release"
    )
    for index, words, (config, _, flags) in posts:
        assert index > push_index, (
            f"{workflow} job {job!r}: {_shown(words)!r} runs before the push, for a tag "
            "GitHub does not have yet"
        )
        assert config in configs, (
            f"{workflow} job {job!r}: {_shown(words)!r} posts with another config than "
            f"the version call ({sorted(map(str, configs))})"
        )
        assert words[words.index("--post-to-release-tag") + 1 :][:1] == ["${TAG}"], (
            f"{workflow} job {job!r}: {_shown(words)!r} must post for the pushed tag, ${{TAG}}"
        )
        assert (steps[index].get("env") or {}).get("TAG") == TAG_FROM_VERSION_STEP, (
            f"{workflow} job {job!r}: the release step's TAG is not {TAG_FROM_VERSION_STEP}"
        )
        assert str(steps[index].get("if", "")).strip() in GATES, (
            f"{workflow} job {job!r}: the release step's `if:` is not `{RELEASE_GATE}`, so "
            "it posts the last release again when no release was made"
        )
