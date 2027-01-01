#!/usr/bin/env python3
"""The checks of the legesher-packs release run (CORE-3102).

``.github/workflows/release-packs.yml`` calls this script at each step. What
the run publishes, and every refusal, is decided here, so the tests can drive
each decision without a runner. Subcommands, in the order the run calls them:

* ``plan``: what this run publishes, read from the tree, the tags, the
  package index and the Hub. Refuses a run with nothing to publish, a tag on
  another commit, a version that does not move forward, or a branch the index
  does not take. Downloads what the word comparison starts from, and for the
  first release the packs every ``legesher-i18n`` bundled since projects
  record a pack's release.
* ``words``: writes the word history and compares each pack's words with the
  release before. The first release's history starts from those bundled
  packs (CORE-3152). Refuses a patch release in which a word differs, and any
  release in which a word differs while the upgrade harness's migration
  checks are expected failures.
* ``generation``: the generation record the package's manifest carries.
* ``check-build``: the built package against the plan and the tree.
* ``same-export``: the dataset export the release job pushed against the one
  the plan built.
* ``verify``: the package installed from the index against the build, the
  tree and the Hub.
* ``notes``: the release note, which states both numbers.

A release publishes two artifacts from one commit: ``legesher-packs`` on the
package index, and a revision of the Hugging Face dataset
``legesher/language-packs``. Each keeps its own version line and its own tag
(``legesher-packs-v<version>``, ``language-packs-v<version>``). A run
publishes the package when its version is not on the index yet, and pushes the
dataset when ``DATASET_VERSION`` differs from the version on the Hub.

Standard library only, apart from the package's build hook, which it loads
from its file so that the checksums here are the ones the manifest was written
with.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess  # nosec B404 - git and the history writer, fixed arguments
import sys
import tarfile
import time
import tomllib
import urllib.error
import urllib.request
import zipfile
from dataclasses import asdict, dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any

REPO = Path(__file__).resolve().parents[1]
PACKS_PYPROJECT = REPO / "libs" / "packs" / "pyproject.toml"
BUILD_HOOK = REPO / "libs" / "packs" / "pdm_build.py"
EXPORT_SCRIPT = REPO / "libs" / "i18n" / "scripts" / "export_packs.py"
PACK_TREE = REPO / "libs" / "i18n" / "language-packs"
HISTORY_WRITER = REPO / "libs" / "i18n" / "scripts" / "build_word_history.py"

#: The state of the upgrade harness's migration checks (CORE-3103). The
#: harness keeps it true: while it says ``expected_failure`` each listed check
#: is a strict expected failure naming CORE-1893, and a strict pass forces the
#: switch to ``pass`` in the change that lands ``legesher migrate``.
MIGRATION_CHECKS = REPO / "libs" / "packs" / "tests" / "migration_checks.json"
MIGRATION_STATES = ("expected_failure", "pass")

PACKAGE = "legesher-packs"
PACKAGE_DIR = "legesher_packs"
TAG_PREFIX = "legesher-packs-v"
TARGET = "python"
DATASET_REPO = "legesher/language-packs"
HUB = "https://huggingface.co"

#: The bundled copy of the packs inside ``legesher-i18n``. The first release
#: of ``legesher-packs`` has no release before it, so its words are compared
#: with the ones the latest ``legesher-i18n`` on the index ships.
I18N_PACKAGE = "legesher-i18n"
I18N_BUNDLED = "legesher_i18n/bundled_packs/"

#: ``legesher init`` and ``legesher git setup`` record each pack's release in
#: a project's ``pack_versions`` since this version of the engine packages
#: (CORE-1893). Without ``legesher-packs`` installed, the release recorded is
#: the one ``legesher-i18n`` bundles. So the first release of
#: ``legesher-packs`` starts its word history from the packs inside every
#: ``legesher-i18n`` release from this one on: final releases and
#: post-releases, yanked ones included, since they may
#: have been installed before the yank. Pre-releases and development releases
#: are left out. A project set up under any of them names a release the
#: history holds, and ``legesher migrate`` can move it (CORE-3152). A release
#: after the first starts from the history of the release before and adds no
#: ``legesher-i18n`` published since (CORE-3201).
PACK_VERSIONS_SINCE = "0.30.0"

#: The wheels of those releases that were on PyPI when this was written, each
#: by its own SHA-256. A release named here is checked against this line and
#: not against the checksum the index states, and PyPI must still list it. A
#: release published later is taken by the index's checksum, as the baseline
#: always was.
I18N_WHEELS = {
    "0.30.0": "0381d87492a4b718f2ae557369e70657b6bd79a207ccb0e50ff99f0c193332f3",
    "0.30.1": "ae4eac0979afe2544a4228ff1d909c3106a4b42b0df73dae067e096dc8b0614b",
    "0.31.0": "48b7fe24820a9e8cab9043c13872ab3a5df65e3584d7771663329b1090377743",
    "0.31.1": "1766254dc7a7c18818e6c34e19bafd879a3e23b272e49c0f66be79a8ee07537e",
}


@dataclass(frozen=True)
class Index:
    """A package index, and the branches a release to it is dispatched from."""

    name: str
    base: str
    branch: str  # exact branch name, or a prefix ending in "/"

    def takes(self, ref: str) -> bool:
        if self.branch.endswith("/"):
            return ref.startswith(self.branch) and len(ref) > len(self.branch)
        return ref == self.branch


#: The release environments' branch rules, stated where a dispatch from the
#: wrong branch is refused with a reason rather than by the environment.
INDEXES = {
    "pypi": Index("pypi", "https://pypi.org", "main"),
    "testpypi": Index("testpypi", "https://test.pypi.org", "rehearsal/"),
}

_NUMBER = r"(?:0|[1-9][0-9]*)"
RELEASE = re.compile(rf"(?P<x>{_NUMBER})\.(?P<y>{_NUMBER})\.(?P<z>{_NUMBER})")
#: A rehearsal on TestPyPI may use a development release, so that the real
#: version stays unused there until the release itself.
REHEARSAL = re.compile(rf"{RELEASE.pattern}(?:\.dev(?P<dev>{_NUMBER}))?")
#: What pip installs by default: a final release, or a post-release of one.
INSTALLABLE = re.compile(rf"{RELEASE.pattern}(?:\.post(?P<post>{_NUMBER}))?")


class ReleaseRefused(SystemExit):
    """A check refused the release. Named so a caller can tell it from a crash."""

    def __init__(self, message: str) -> None:
        super().__init__(f"RELEASE REFUSED: {message}")


# -- versions ----------------------------------------------------------------


@dataclass(frozen=True, order=True)
class Version:
    x: int
    y: int
    z: int
    final: int  # 1 for a release, 0 for a development release before it
    dev: int

    @classmethod
    def parse(cls, text: str, *, rehearsal: bool = False) -> Version:
        match = (REHEARSAL if rehearsal else RELEASE).fullmatch(text)
        if not match:
            shape = "X.Y.Z or X.Y.Z.devN" if rehearsal else "X.Y.Z"
            raise ReleaseRefused(f"{text!r} is not a release number ({shape})")
        dev = match.groupdict().get("dev")
        return cls(
            int(match["x"]),
            int(match["y"]),
            int(match["z"]),
            0 if dev is not None else 1,
            int(dev or 0),
        )

    def same_minor(self, other: Version) -> bool:
        return (self.x, self.y) == (other.x, other.y)


def release_order(version: str) -> tuple[int, int, int, int]:
    """Sort key for the ``legesher-i18n`` releases a word history starts from.

    Final releases and post-releases in the order PEP 440 gives them; any
    other version after them all, so nothing is lost by sorting.
    """
    match = INSTALLABLE.fullmatch(version)
    if not match:
        return (sys.maxsize, sys.maxsize, sys.maxsize, sys.maxsize)
    post = match["post"]
    return (
        int(match["x"]),
        int(match["y"]),
        int(match["z"]),
        -1 if post is None else int(post),
    )


def package_version(pyproject: Path = PACKS_PYPROJECT) -> str:
    data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    return str(data["project"]["version"])


def module_constant(path: Path, name: str) -> str:
    """A string constant assigned at the top level of ``path``, read unrun."""
    for node in ast.parse(path.read_text(encoding="utf-8")).body:
        if (
            isinstance(node, ast.Assign)
            and len(node.targets) == 1
            and isinstance(node.targets[0], ast.Name)
            and node.targets[0].id == name
            and isinstance(node.value, ast.Constant)
            and isinstance(node.value.value, str)
        ):
            return node.value.value
    raise ReleaseRefused(f"{path} assigns no string {name}")


def dataset_version() -> str:
    return module_constant(EXPORT_SCRIPT, "DATASET_VERSION")


def dataset_tag(version: str) -> str:
    return f"{module_constant(EXPORT_SCRIPT, 'TAG_PREFIX')}{version}"


# -- the build hook ----------------------------------------------------------


def build_hook() -> Any:
    spec = importlib.util.spec_from_file_location(
        "legesher_packs_build_hook", BUILD_HOOK
    )
    if spec is None or spec.loader is None:  # pragma: no cover - tracked file
        raise ReleaseRefused(f"cannot load {BUILD_HOOK}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def release_numbers(packs_root: Path, target: str = TARGET) -> dict[str, str]:
    """Each language's own release number under ``packs_root/<target>/``."""
    hook = build_hook()
    numbers: dict[str, str] = {}
    target_dir = packs_root / target
    for lang_dir in sorted(p for p in target_dir.iterdir() if hook._shipped_dir(p)):
        init = lang_dir / f"legesher_i18n_{target}_{lang_dir.name}" / "__init__.py"
        if init.is_file():
            numbers[lang_dir.name] = hook.read_release_number(init)
    if not numbers:
        raise ReleaseRefused(f"{target_dir} holds no pack")
    return numbers


def pack_label(target: str, language: str) -> str:
    """How a pack is named in the report, the refusals and the release note.

    A Python pack by its language alone (``es``), any other with its
    programming language in front (``lambda-calculus/es``).
    """
    return language if target == TARGET else f"{target}/{language}"


def label_target(label: str) -> str:
    """The programming language of the pack a :func:`pack_label` names."""
    return label.split("/")[0] if "/" in label else TARGET


def all_release_numbers(packs_root: Path) -> dict[str, dict[str, str]]:
    """:func:`release_numbers` of every programming language under ``packs_root``."""
    hook = build_hook()
    targets = sorted(p.name for p in packs_root.iterdir() if hook._shipped_dir(p))
    if not targets:
        raise ReleaseRefused(f"{packs_root} holds no pack")
    return {target: release_numbers(packs_root, target) for target in targets}


def labelled_numbers(packs_root: Path) -> dict[str, str]:
    """Every pack's release number under ``packs_root``, by :func:`pack_label`."""
    return {
        pack_label(target, code): number
        for target, numbers in all_release_numbers(packs_root).items()
        for code, number in numbers.items()
    }


# -- git ---------------------------------------------------------------------


def git(*args: str, cwd: Path | None = None) -> str:
    return subprocess.run(  # nosec B603 B607 - fixed arguments, no shell
        ["git", *args],
        cwd=cwd or REPO,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    ).stdout.strip()


def tag_commit(tag: str) -> str | None:
    """The commit a tag points at, or None when the tag does not exist."""
    try:
        return git("rev-parse", "--verify", "--quiet", f"refs/tags/{tag}^{{commit}}")
    except subprocess.CalledProcessError:
        return None


def released_versions(sha: str) -> list[str]:
    """Versions of the package tagged on commits reachable from ``sha``."""
    names = git("tag", "--merged", sha, "--list", f"{TAG_PREFIX}*").splitlines()
    return [
        name[len(TAG_PREFIX) :]
        for name in names
        if RELEASE.fullmatch(name[len(TAG_PREFIX) :])
    ]


#: A path under the pack tree that ships: a language's release number, one of
#: its tables, or a target's version index. The dataset names the package it
#: pairs with by its files, so it moves with a pack of any target.
SHIPPED = re.compile(
    r"(?P<target>[^/]+)/(?:version-index\.yml|"
    r"(?P<code>[^/]+)/legesher_i18n_(?P=target)_(?P=code)/"
    r"(?:__init__\.py|packs/[^/]+\.yml))"
)


def pack_files_changed_since(tag: str, sha: str) -> list[str]:
    """Shipped pack files that differ between ``tag`` and ``sha``.

    Only files that ship count: a pack's README or changelog is in neither
    artifact.
    """
    rel = PACK_TREE.relative_to(REPO).as_posix()
    names = git(
        "diff", "--name-only", "--no-renames", f"{tag}^{{commit}}", sha, "--", rel
    )
    return sorted(
        name[len(rel) + 1 :]
        for name in names.splitlines()
        if SHIPPED.fullmatch(name[len(rel) + 1 :])
    )


# -- the network -------------------------------------------------------------


def published_versions(net: Net) -> list[str]:
    """Final versions of the package on PyPI, tagged here or not."""
    project = net.release(INDEXES["pypi"], PACKAGE) or {}
    return [v for v in (project.get("releases") or {}) if RELEASE.fullmatch(v)]


class Net:
    """Reads from the package indexes and the Hub. Tests replace it."""

    def get(self, url: str) -> bytes | None:
        """The body at ``url``, or None when it is not there (404)."""
        request = urllib.request.Request(
            url, headers={"User-Agent": "legesher-release"}
        )
        for attempt in range(3):
            try:
                with urllib.request.urlopen(request, timeout=60) as response:  # nosec B310 - https only
                    return response.read()
            except urllib.error.HTTPError as error:
                if error.code == 404:
                    return None
                if attempt == 2 or error.code < 500:
                    raise ReleaseRefused(f"{url} answered {error.code}") from None
            except urllib.error.URLError as error:
                if attempt == 2:
                    raise ReleaseRefused(
                        f"cannot reach {url}: {error.reason}"
                    ) from None
            time.sleep(5 * (attempt + 1))
        raise AssertionError("unreachable")  # pragma: no cover

    def json(self, url: str) -> Any | None:
        body = self.get(url)
        return None if body is None else json.loads(body)

    def release(
        self, index: Index, name: str, version: str | None = None
    ) -> dict | None:
        path = f"{name}/{version}" if version else name
        return self.json(f"{index.base}/pypi/{path}/json")

    def hub_manifest(self, revision: str) -> dict | None:
        return self.json(
            f"{HUB}/datasets/{DATASET_REPO}/resolve/{revision}/manifest.json"
        )

    def hub_tags(self) -> dict[str, str]:
        refs = self.json(f"{HUB}/api/datasets/{DATASET_REPO}/refs") or {}
        return {tag["name"]: tag["targetCommit"] for tag in refs.get("tags") or []}


def wheel_of(release: dict) -> tuple[str, str, str]:
    """``(file name, url, sha256)`` of the one universal wheel of a release."""
    wheels = [
        entry
        for entry in release.get("urls") or []
        if entry.get("packagetype") == "bdist_wheel"
        and entry["filename"].endswith("-py3-none-any.whl")
    ]
    if len(wheels) != 1:
        raise ReleaseRefused(
            f"expected one universal wheel, found {[w['filename'] for w in wheels]}"
        )
    wheel = wheels[0]
    return wheel["filename"], wheel["url"], wheel["digests"]["sha256"]


def download(net: Net, url: str, sha256: str) -> bytes:
    body = net.get(url)
    if body is None:
        raise ReleaseRefused(f"{url} is gone")
    if hashlib.sha256(body).hexdigest() != sha256:
        raise ReleaseRefused(f"{url} does not match the index's checksum")
    return body


def extract(archive: bytes, prefix: str, destination: Path) -> list[str]:
    """Write the wheel's files under ``prefix`` into ``destination``.

    Refuses a member whose path would leave ``destination``.
    """
    written: list[str] = []
    with zipfile.ZipFile(io.BytesIO(archive)) as wheel:
        for name in wheel.namelist():
            if not name.startswith(prefix) or name.endswith("/"):
                continue
            rel = PurePosixPath(name[len(prefix) :])
            if rel.is_absolute() or ".." in rel.parts or not rel.parts:
                raise ReleaseRefused(f"the wheel holds an unsafe path: {name}")
            out = destination.joinpath(*rel.parts)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(wheel.read(name))
            written.append(rel.as_posix())
    return written


# -- plan --------------------------------------------------------------------


@dataclass
class Plan:
    index: str
    ref: str
    sha: str
    version: str
    tag: str
    tag_package: bool
    previous: str | None
    publish_package: bool
    dataset_version: str
    dataset_tag: str
    dataset_on_hub: str | None
    push_dataset: bool
    tag_dataset: bool
    baseline: dict[str, str]
    migration_checks: str
    notes: list[str] = field(default_factory=list)
    #: For the first release: the ``legesher-i18n`` releases before the
    #: baseline whose bundled packs its word history starts from, oldest
    #: first, each ``{"version", "dir"}``.
    history_seeds: list[dict[str, str]] = field(default_factory=list)

    def write(self, work: Path) -> None:
        (work / "plan.json").write_text(
            json.dumps(asdict(self), indent=2) + "\n", encoding="utf-8"
        )

    @classmethod
    def read(cls, work: Path) -> Plan:
        return cls(**json.loads((work / "plan.json").read_text(encoding="utf-8")))


def migration_state(path: Path = MIGRATION_CHECKS) -> str:
    """``pass``, ``expected_failure``, or why the state cannot be read."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return f"missing ({path.relative_to(REPO).as_posix()} is not on this commit)"
    except (OSError, ValueError) as error:
        return f"unreadable ({error})"
    state = data.get("state") if isinstance(data, dict) else None
    return state if state in MIGRATION_STATES else f"not a known state ({state!r})"


def plan(index_name: str, ref: str, sha: str, work: Path, net: Net) -> Plan:
    index = INDEXES[index_name]
    if not index.takes(ref):
        raise ReleaseRefused(
            f"a release to {index.name} is dispatched from {index.branch!r}"
            f"{'*' if index.branch.endswith('/') else ''}, not from {ref!r}"
        )
    head = git("rev-parse", "HEAD")
    if head != sha:
        raise ReleaseRefused(
            f"the checkout is at {head}, not at the dispatched commit {sha}"
        )

    version = package_version()
    current = Version.parse(version, rehearsal=index.name == "testpypi")
    if index.name == "testpypi" and current.final:
        # As for every package (RELEASE_CHECKLIST.md, "TestPyPI first"): a
        # file is taken once per index, so a rehearsal never uses up a real
        # version number.
        raise ReleaseRefused(
            f"a rehearsal publishes a development release (X.Y.Z.devN), not {version}"
        )
    tag = f"{TAG_PREFIX}{version}"
    at = tag_commit(tag)
    on_index = net.release(index, PACKAGE, version) is not None
    if on_index and index.name == "testpypi":
        raise ReleaseRefused(
            f"{PACKAGE} {version} is already on TestPyPI, which takes a file once; "
            "rehearse again with a development release (X.Y.Z.devN) on the "
            "rehearsal branch"
        )
    publish_package = not on_index
    # Tagged here or on PyPI: a version that reached PyPI untagged is still a
    # release before this one.
    released = sorted(
        set(released_versions(sha)) | set(published_versions(net)), key=Version.parse
    )
    if publish_package:
        if at is not None and at != sha:
            raise ReleaseRefused(
                f"{tag} already names commit {at}; raise the version in "
                f"{PACKS_PYPROJECT.relative_to(REPO).as_posix()}"
            )
        later = sorted(
            (v for v in released if Version.parse(v) > current), key=Version.parse
        )
        if later:
            raise ReleaseRefused(
                f"{version} is not after the released {', '.join(later)}"
            )
        earlier = sorted(
            (v for v in released if Version.parse(v) < current), key=Version.parse
        )
        previous = earlier[-1] if earlier else None
        compare_with = previous
    else:
        # The package is on PyPI already: this run pushes the dataset, or
        # finishes a run that published and stopped before tagging. Either
        # way the tree's words are compared with the published package's,
        # and no new package version is judged.
        previous = None
        compare_with = version
    # Tag the package when no tag names it yet. When the package is already on
    # PyPI, check-build requires the published release to be this build.
    tag_package = index.name == "pypi" and at is None

    d_version = dataset_version()
    d_tag = dataset_tag(d_version)
    hub = net.hub_manifest("main")
    on_hub = str(hub["version"]) if hub else None
    if on_hub is not None and Version.parse(d_version) < Version.parse(on_hub):
        raise ReleaseRefused(
            f"DATASET_VERSION {d_version} is behind the Hub's {on_hub}"
        )
    # A dataset version is published once its revision carries the release
    # tag on the Hub, which the push writes last. An upload that landed
    # without its tag is pushed again, and the push then tags it.
    moved = d_tag not in net.hub_tags()
    notes: list[str] = []
    push_dataset = moved and index.name == "pypi"
    tag_dataset = False
    if moved:
        d_at = tag_commit(d_tag)
        tag_dataset = push_dataset and d_at is None
        if d_at is not None and d_at != sha:
            raise ReleaseRefused(
                f"{d_tag} already names commit {d_at}; raise DATASET_VERSION"
            )
        if index.name == "testpypi":
            notes.append(
                f"the dataset would move from {on_hub} to {d_version}; a rehearsal pushes nothing to the Hub"
            )
    else:
        if tag_commit(d_tag) is None:
            raise ReleaseRefused(
                f"the Hub holds {d_tag}, but no {d_tag} tag is in this repository"
            )
        changed = pack_files_changed_since(d_tag, sha)
        if changed:
            raise ReleaseRefused(
                f"{len(changed)} pack file(s) changed since {d_tag}, which the Hub "
                f"holds ({', '.join(changed[:5])}); raise DATASET_VERSION: "
                "a dataset version pairs with one set of package files"
            )

    if index.name == "pypi" and not (publish_package or push_dataset):
        raise ReleaseRefused(
            f"nothing to release: {PACKAGE} {version} is on PyPI and the Hub is at {d_version}"
        )

    baseline = fetch_baseline(compare_with, work, net)
    seeds = (
        fetch_history_seeds(baseline["version"], work, net)
        if baseline["kind"] == I18N_PACKAGE
        else []
    )
    result = Plan(
        index=index.name,
        ref=ref,
        sha=sha,
        version=version,
        tag=tag,
        tag_package=tag_package,
        previous=previous,
        publish_package=publish_package,
        dataset_version=d_version,
        dataset_tag=d_tag,
        dataset_on_hub=on_hub,
        push_dataset=push_dataset,
        tag_dataset=tag_dataset,
        baseline=baseline,
        migration_checks=migration_state(),
        notes=notes,
        history_seeds=seeds,
    )
    result.write(work)
    return result


def fetch_baseline(previous: str | None, work: Path, net: Net) -> dict[str, str]:
    """Download what this release's words are compared with.

    A ``legesher-packs`` release (the one before, or this version when it is
    already published). With none, which was the first release only, the
    packs inside the latest ``legesher-i18n`` on PyPI: what people had
    installed then, and a ``legesher-i18n`` that carries no packs is refused.
    Always from PyPI, the index people install from, also for a rehearsal.
    """
    pypi = INDEXES["pypi"]
    if previous is not None:
        release = net.release(pypi, PACKAGE, previous)
        if release is None:
            raise ReleaseRefused(
                f"{TAG_PREFIX}{previous} is tagged, but {PACKAGE} {previous} is not on PyPI"
            )
        _, url, digest = wheel_of(release)
        root = work / "previous"
        extract(download(net, url, digest), f"{PACKAGE_DIR}/", root)
        if not (root / "manifest.json").is_file():
            raise ReleaseRefused(f"{PACKAGE} {previous} carries no manifest")
        return {"kind": PACKAGE, "version": previous, "dir": str(root)}
    release = net.release(pypi, I18N_PACKAGE)
    if release is None:
        raise ReleaseRefused(f"{I18N_PACKAGE} is not on PyPI")
    version = str(release["info"]["version"])
    root = work / "baseline-packs"
    bundled_packs(version, release, root, net)
    return {"kind": I18N_PACKAGE, "version": version, "dir": str(root)}


def bundled_packs(version: str, release: dict, root: Path, net: Net) -> None:
    """Write the packs inside one ``legesher-i18n`` release under ``root``.

    A release ``I18N_WHEELS`` names must be that wheel, whatever checksum the
    index states for the file it serves.
    """
    _, url, digest = wheel_of(release)
    named = I18N_WHEELS.get(version)
    if named is None:
        wheel = download(net, url, digest)
    else:
        body = net.get(url)
        if body is None:
            raise ReleaseRefused(f"{url} is gone")
        if hashlib.sha256(body).hexdigest() != named:
            raise ReleaseRefused(
                f"{I18N_PACKAGE} {version} on PyPI is not the wheel "
                f"{Path(__file__).name} names (sha256 {named})"
            )
        wheel = body
    if not extract(wheel, I18N_BUNDLED, root):
        raise ReleaseRefused(f"{I18N_PACKAGE} {version} carries no bundled packs")


def fetch_history_seeds(baseline: str, work: Path, net: Net) -> list[dict[str, str]]:
    """Download the packs of every ``legesher-i18n`` release a project may name.

    For the first release only. Every final release or post-release on PyPI
    from ``PACK_VERSIONS_SINCE`` on, yanked ones included, oldest first, but
    for ``baseline``, PyPI's latest, which ``fetch_baseline`` has downloaded.

    The releases come from PyPI's listing, and the ones ``I18N_WHEELS`` names
    must be in it (or be the baseline): a listing that lacks them, or a
    project page without one, would otherwise start the history from nothing
    and ship the gap this closes.
    """
    pypi = INDEXES["pypi"]
    project = net.release(pypi, I18N_PACKAGE) or {}
    listed = list(project.get("releases") or {})
    unlisted = sorted(
        (v for v in I18N_WHEELS if v not in listed and v != baseline),
        key=release_order,
    )
    if unlisted:
        raise ReleaseRefused(
            f"PyPI does not list {I18N_PACKAGE} {', '.join(unlisted)}, which "
            f"{Path(__file__).name} names as releases a project may have recorded. "
            "Without them the word history would miss their packs."
        )
    since = release_order(PACK_VERSIONS_SINCE)
    versions = sorted(
        (
            v
            for v in listed
            if INSTALLABLE.fullmatch(v) and v != baseline and release_order(v) >= since
        ),
        key=release_order,
    )
    seeds: list[dict[str, str]] = []
    for version in versions:
        release = net.release(pypi, I18N_PACKAGE, version)
        if release is None:
            raise ReleaseRefused(
                f"PyPI lists {I18N_PACKAGE} {version} and does not serve it"
            )
        root = work / "seed-packs" / version
        bundled_packs(version, release, root, net)
        seeds.append({"version": version, "dir": str(root)})
    return seeds


def history_sources(seeds: list[dict[str, str]], baseline: str) -> list[str]:
    """The ``legesher-i18n`` releases a first history starts from, oldest first.

    The baseline is PyPI's latest, which is not the newest when the newest
    was yanked, so it takes its place among the others.
    """
    return sorted([seed["version"] for seed in seeds] + [baseline], key=release_order)


# -- words -------------------------------------------------------------------


#: The history writer's refusal of a release number that comes again with
#: other words (``legesher_i18n.word_history.add_release``).
OTHER_WORDS = re.compile(
    r"(?P<language>\S+) (?P<release>\S+) is already in the history with other words"
)


def write_history(
    packs_root: Path,
    history_dir: Path,
    previous: Path | None,
    *,
    release: str | None = None,
    earlier: list[tuple[str, Path]] | None = None,
) -> None:
    """Add the packs under ``packs_root`` to the history ``previous`` holds.

    The packs are the tree's, or with ``release`` the packs inside that
    published release, which a refusal names. When the tree's packs reuse a
    release number with other words, the refusal says to raise it. When a
    published release does, it also names the ``earlier`` ones, each
    ``(release, packs root)``, that carry the same number: none of them can
    change now, and the run cannot tell which one a project recorded.
    """
    if not HISTORY_WRITER.is_file():
        raise ReleaseRefused(
            f"{HISTORY_WRITER.relative_to(REPO).as_posix()} is not on this commit, and a "
            "release carries the word history of every pack (CORE-1893)"
        )
    history_dir.mkdir(parents=True, exist_ok=True)
    command = [
        sys.executable,
        str(HISTORY_WRITER),
        "--packs-root",
        str(packs_root),
        "--history-dir",
        str(history_dir),
    ]
    if previous is not None:
        command += ["--previous", str(previous)]
    result = subprocess.run(
        command, cwd=REPO, capture_output=True, text=True, check=False
    )  # nosec B603
    if result.returncode == 0:
        return
    detail = result.stderr.strip()
    adding = "the tree's packs" if release is None else f"the packs inside {release}"
    message = (
        f"the word history writer stopped (exit {result.returncode}) while adding "
        f"{adding}: {detail}"
    )
    clash = OTHER_WORDS.search(detail)
    if clash and release is None:
        message += (
            f". Raise the {clash['language']} pack's release number in the tree: "
            f"{clash['release']} already stands for other words in a published release."
        )
    elif clash:
        named = [
            name
            for name, root in earlier or []
            if labelled_numbers(root).get(clash["language"]) == clash["release"]
        ] or ["an earlier release"]
        message += (
            f". {', '.join(named)} and {release} carry {clash['language']} "
            f"{clash['release']} with different words, so the run cannot tell which "
            "one a project recorded. None of them can change now; deciding what the "
            "history holds is the maintainers' call."
        )
    raise ReleaseRefused(message)


def carry_forward(previous: Path | None, written: Path) -> None:
    """Copy each history file of ``previous`` that ``written`` lacks.

    The writer writes a file only for a pack the tree it reads holds, so a
    language that one ``legesher-i18n`` lacked would lose what the releases
    before it carried.
    """
    if previous is None:
        return
    for source in sorted(previous.rglob("*.json")):
        destination = written / source.relative_to(previous)
        if not destination.exists():
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, destination)


def history_digest(
    history_dir: Path, language: str, release: str, target: str = TARGET
) -> str:
    """The digest a history file records for one release of one pack."""
    path = history_dir / target / f"{language}.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        digest = data["releases"][release]
    except (OSError, ValueError, KeyError, TypeError):
        raise ReleaseRefused(
            f"{path} holds no words for {language} {release}"
        ) from None
    if data.get("format") != 1 or data.get("language") != language:
        raise ReleaseRefused(f"{path} is not a format 1 history of {language}")
    return str(digest)


def words_of(
    history_dir: Path, numbers: dict[str, dict[str, str]]
) -> dict[str, tuple[str, str]]:
    """Each pack's ``(release number, words digest)``, by :func:`pack_label`."""
    return {
        pack_label(target, code): (n, history_digest(history_dir, code, n, target))
        for target, languages in numbers.items()
        for code, n in languages.items()
    }


def compare_words(
    current: dict[str, tuple[str, str]], before: dict[str, tuple[str, str]]
) -> dict[str, str]:
    """Each language's state: ``same``, ``changed``, ``added`` or ``removed``.

    Both sides map a language to ``(release number, words digest)``. Two
    releases with the same words have the same digest, so a changed number
    with unchanged words is ``same``.
    """
    states: dict[str, str] = {}
    for code in sorted(set(current) | set(before)):
        if code not in before:
            states[code] = "added"
        elif code not in current:
            states[code] = "removed"
        else:
            states[code] = "same" if current[code][1] == before[code][1] else "changed"
    return states


def refusals(
    states: dict[str, str],
    *,
    version: str,
    previous: str | None,
    baseline: str,
    migration: str,
    format_changed: bool,
) -> list[str]:
    """Why this release may not go out, or nothing.

    Two rules. A patch release changes no word, adds or removes no language
    and keeps the file format. And no release changes or removes a word while
    the upgrade harness's migration checks are not passing: code written
    under the old words could not be moved to the new ones.
    """
    differing = sorted(
        code for code, state in states.items() if state in ("changed", "removed")
    )
    added = sorted(code for code, state in states.items() if state == "added")
    found: list[str] = []
    if differing and migration != "pass":
        found.append(
            f"words differ from {baseline} in {', '.join(differing)}, and the upgrade "
            f"harness's migration checks are {migration}. No release changes a word "
            "until `legesher migrate` exists and those checks pass (CORE-1893)."
        )
    if previous is not None and Version.parse(version.split(".dev")[0]).same_minor(
        Version.parse(previous)
    ):
        what = []
        if differing:
            what.append(f"words differ in {', '.join(differing)}")
        if added:
            what.append(f"{', '.join(added)} {'is' if len(added) == 1 else 'are'} new")
        if format_changed:
            what.append("the file format changed")
        if what:
            found.append(
                f"{version} is a patch release after {previous}, but {'; '.join(what)}. "
                "A patch release changes no word, adds no language and keeps the "
                "file format; raise the minor number."
            )
    return found


def words(work: Path) -> dict[str, Any]:
    the_plan = Plan.read(work)
    baseline = the_plan.baseline
    base_dir = Path(baseline["dir"])
    history = work / "history"
    numbers = all_release_numbers(PACK_TREE)
    format_changed = False
    if baseline["kind"] == PACKAGE:
        previous_history = base_dir / "history"
        if not previous_history.is_dir():
            raise ReleaseRefused(
                f"{PACKAGE} {baseline['version']} carries no word history"
            )
        write_history(PACK_TREE, history, previous_history)
        manifest = json.loads((base_dir / "manifest.json").read_text(encoding="utf-8"))
        before = words_of(previous_history, manifest.get("languages") or {})
        format_changed = manifest.get("format") != build_hook().MANIFEST_FORMAT
    else:
        # The first release. Its history starts from the packs each
        # legesher-i18n bundled, oldest first, the baseline among them: each
        # is written on top of the ones before and keeps the languages it
        # lacked. The tree's releases go on top of them all. The writer
        # refuses a release number that comes again with other words.
        bundled = sorted(
            [
                (
                    seed["version"],
                    Path(seed["dir"]),
                    work / "seed-history" / seed["version"],
                )
                for seed in the_plan.history_seeds
            ]
            + [(baseline["version"], base_dir, work / "baseline-history")],
            key=lambda stage: release_order(stage[0]),
        )
        carried: Path | None = None
        added: list[tuple[str, Path]] = []
        for version, packs, written in bundled:
            name = f"{I18N_PACKAGE} {version}"
            write_history(packs, written, carried, release=name, earlier=added)
            carry_forward(carried, written)
            added.append((name, packs))
            carried = written
        write_history(PACK_TREE, history, carried)
        base_history = work / "baseline-history"
        before = words_of(base_history, all_release_numbers(base_dir))
        # What a project may have recorded is in the history this release
        # ships, whatever the writer did. A language no longer in the tree
        # has no history file to be in.
        for _, packs, _ in bundled:
            for target, languages in all_release_numbers(packs).items():
                for code, number in languages.items():
                    if code in numbers.get(target, {}):
                        history_digest(history, code, number, target)
    current = words_of(history, numbers)

    states = compare_words(current, before)
    label = f"{baseline['kind']} {baseline['version']}"
    found = refusals(
        states,
        version=the_plan.version,
        previous=the_plan.previous,
        baseline=label,
        migration=the_plan.migration_checks,
        format_changed=format_changed,
    )
    report = {
        "baseline": label,
        "languages": {
            code: {
                "release": current.get(code, ("", ""))[0] or None,
                "before": before.get(code, ("", ""))[0] or None,
                "words": state,
            }
            for code, state in states.items()
        },
    }
    (work / "words.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    if found:
        raise ReleaseRefused("\n  " + "\n  ".join(found))
    return report


# -- the build ---------------------------------------------------------------


def generation_record(gates: list[str], run_url: str | None) -> dict[str, Any]:
    """What the package's manifest records about how its files were checked.

    ``database_revision`` stays null: the pack files are generated from the
    translations database before they are committed, and nothing in the tree
    records which revision of it they came from.
    """
    record: dict[str, Any] = {
        "database_revision": None,
        "gates": dict.fromkeys(gates, "pass"),
    }
    if run_url:
        record["run"] = run_url
    return record


#: What names one release of the package: every manifest field but the
#: generation record, which names the run that built it.
RELEASE_FIELDS = (
    "format",
    "package",
    "version",
    "dataset",
    "dataset_revision",
    "source",
    "languages",
    "files",
    "fingerprint",
)

#: What two builds of the same files at different commits share: a dataset-
#: only release pairs the dataset with a package released earlier.
SAME_FILES = ("package", "version", "languages", "files", "fingerprint")


def differing(
    a: dict[str, Any], b: dict[str, Any], fields: tuple[str, ...]
) -> list[str]:
    return [key for key in fields if a.get(key) != b.get(key)]


def _one(paths: list[Path], what: str) -> Path:
    if len(paths) != 1:
        raise ReleaseRefused(f"expected one {what}, found {[p.name for p in paths]}")
    return paths[0]


def check_build(work: Path, dist: Path, net: Net) -> dict[str, Any]:
    the_plan = Plan.read(work)
    hook = build_hook()
    version = the_plan.version
    stem = f"{PACKAGE_DIR}-{version}"
    wheel = _one(sorted(dist.glob("*.whl")), "wheel")
    sdist = _one(sorted(dist.glob("*.tar.gz")), "sdist")
    if wheel.name != f"{stem}-py3-none-any.whl" or sdist.name != f"{stem}.tar.gz":
        raise ReleaseRefused(
            f"{wheel.name} and {sdist.name} are not {PACKAGE} {version}"
        )

    with zipfile.ZipFile(wheel) as archive:
        names = set(archive.namelist())
        manifest = json.loads(archive.read(f"{PACKAGE_DIR}/manifest.json"))
        metadata = archive.read(f"{stem}.dist-info/METADATA").decode("utf-8")
        shipped = {
            name[len(PACKAGE_DIR) + 1 :]: archive.read(name)
            for name in names
            if name.startswith(f"{PACKAGE_DIR}/") and not name.endswith("/")
        }

    problems: list[str] = [
        f"{name}: the wheel holds it outside the package and its metadata"
        for name in sorted(names)
        if not name.startswith((f"{PACKAGE_DIR}/", f"{stem}.dist-info/"))
    ]
    expect = {
        "package": PACKAGE,
        "version": version,
        "dataset_revision": the_plan.dataset_tag,
        "source": {"commit": the_plan.sha, "tree": "clean"},
    }
    for key, value in expect.items():
        if manifest.get(key) != value:
            problems.append(f"manifest {key} is {manifest.get(key)!r}, not {value!r}")
    if not manifest.get("generation"):
        problems.append("the manifest carries no generation record")
    numbers = all_release_numbers(PACK_TREE)
    if manifest.get("languages") != numbers:
        problems.append("the manifest's release numbers are not the tree's")
    for target, languages in numbers.items():
        for code in languages:
            if f"history/{target}/{code}.json" not in manifest.get("files", {}):
                problems.append(f"no word history for {pack_label(target, code)}")
    in_tree = hook.collect_pack_files(PACK_TREE)
    for rel, path in sorted(in_tree.items()):
        if shipped.get(rel) != path.read_bytes():
            problems.append(f"{rel}: the wheel's copy is not the tree's")
    for rel, checksum in sorted((manifest.get("files") or {}).items()):
        data = shipped.get(rel)
        if data is None or "sha256:" + hashlib.sha256(data).hexdigest() != checksum:
            problems.append(f"{rel}: does not match the manifest")
    extra = (
        set(shipped)
        - set(manifest.get("files") or {})
        - {"__init__.py", "manifest.json"}
    )
    problems += [
        f"{rel}: ships, but the manifest does not list it" for rel in sorted(extra)
    ]
    if hook.fingerprint(manifest.get("files") or {}) != manifest.get("fingerprint"):
        problems.append("the fingerprint does not match the listed checksums")
    if "License-Expression: Apache-2.0" not in metadata.splitlines():
        problems.append("the metadata does not declare Apache-2.0")
    if not any(name.startswith(f"{stem}.dist-info/licenses/") for name in names):
        problems.append("the wheel ships no licence file")
    with tarfile.open(sdist) as archive:
        listed = {m.name.split("/", 1)[-1] for m in archive.getmembers() if m.isfile()}
    if f"{PACKAGE_DIR}/manifest.json" not in listed:
        problems.append("the sdist carries no manifest")

    fingerprint = manifest.get("fingerprint")
    if the_plan.index == "pypi" and not the_plan.publish_package:
        published = net.release(INDEXES["pypi"], PACKAGE, version)
        if published is None:  # pragma: no cover - the plan saw it a moment ago
            raise ReleaseRefused(f"{PACKAGE} {version} left PyPI")
        _, url, digest = wheel_of(published)
        with zipfile.ZipFile(io.BytesIO(download(net, url, digest))) as archive:
            on_index = json.loads(archive.read(f"{PACKAGE_DIR}/manifest.json"))
        # Finishing a run that published and stopped before tagging: the
        # tag goes on this commit, so the published release must be this
        # build in every field. Pairing the dataset with a package released
        # earlier: the same files are enough.
        fields = RELEASE_FIELDS if the_plan.tag_package else SAME_FILES
        for key in differing(on_index, manifest, fields):
            problems.append(
                f"{PACKAGE} {version} on PyPI states another {key} than this build: "
                f"{on_index.get(key)!r} against {manifest.get(key)!r}"
            )
    if the_plan.index == "pypi" and not the_plan.push_dataset:
        hub = net.hub_manifest(the_plan.dataset_tag) or {}
        paired = (hub.get("legesher_packs") or {}).get("fingerprint")
        if paired != fingerprint:
            problems.append(
                f"the Hub's {the_plan.dataset_tag} pairs with {paired}, not with this "
                f"build's {fingerprint}; raise DATASET_VERSION"
            )
    if problems:
        raise ReleaseRefused(
            f"the build of {PACKAGE} {version} is not the release:\n  "
            + "\n  ".join(problems)
        )

    (work / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    package = {
        "version": version,
        "fingerprint": fingerprint,
        "files": {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (wheel, sdist)
        },
    }
    (work / "package.json").write_text(
        json.dumps(package, indent=2) + "\n", encoding="utf-8"
    )
    return package


def same_export(planned: Path, pushed: Path) -> None:
    """The pushed dataset files are the ones the plan built and showed."""
    a = json.loads(planned.read_text(encoding="utf-8"))
    b = json.loads(pushed.read_text(encoding="utf-8"))
    differ = sorted(
        rel
        for rel in set(a["files"]) | set(b["files"])
        if a["files"].get(rel) != b["files"].get(rel)
    )
    if differ or a.get("legesher_packs") != b.get("legesher_packs"):
        raise ReleaseRefused(
            "the pushed export differs from the planned one: "
            + ", ".join(differ or ["legesher_packs"])
        )


# -- after the publish -------------------------------------------------------


def verify(work: Path, installed: Path, net: Net) -> dict[str, Any]:
    """The package as installed from the index, against the build, the tree and the Hub."""
    the_plan = Plan.read(work)
    built = json.loads((work / "manifest.json").read_text(encoding="utf-8"))
    manifest = json.loads((installed / "manifest.json").read_text(encoding="utf-8"))
    problems: list[str] = []
    if the_plan.publish_package:
        # This run uploaded it: the very manifest the build wrote.
        if manifest != built:
            problems += [
                f"the installed manifest states another {key} than the build"
                for key in sorted(set(manifest) | set(built))
                if manifest.get(key) != built.get(key)
            ]
    else:
        fields = RELEASE_FIELDS if the_plan.tag_package else SAME_FILES
        problems += [
            f"the installed manifest states another {key} than the build"
            for key in differing(manifest, built, fields)
        ]
    for rel, checksum in sorted((manifest.get("files") or {}).items()):
        path = installed / rel
        if not path.is_file() or build_hook().sha256(path) != checksum:
            problems.append(f"{rel}: the installed file does not match the manifest")
    for rel, path in sorted(build_hook().collect_pack_files(PACK_TREE).items()):
        copy = installed / rel
        if not copy.is_file() or copy.read_bytes() != path.read_bytes():
            problems.append(
                f"{rel}: the installed file is not the tree's at {the_plan.sha[:12]}"
            )
    hub_commit = None
    if the_plan.index == "pypi":
        hub = net.hub_manifest(the_plan.dataset_tag)
        paired = (hub or {}).get("legesher_packs") or {}
        if paired.get("fingerprint") != manifest.get("fingerprint"):
            problems.append(
                f"the Hub's {the_plan.dataset_tag} does not pair with this package"
            )
        if the_plan.push_dataset and (
            paired.get("version") != the_plan.version
            or (hub or {}).get("version") != the_plan.dataset_version
        ):
            problems.append(
                f"the Hub's {the_plan.dataset_tag} does not state {PACKAGE} {the_plan.version}"
            )
        hub_commit = net.hub_tags().get(the_plan.dataset_tag)
        if hub_commit is None:
            problems.append(f"the Hub has no tag {the_plan.dataset_tag}")
    if problems:
        raise ReleaseRefused(
            "the published release does not check out:\n  " + "\n  ".join(problems)
        )
    return {"hub_commit": hub_commit}


def notes(work: Path, hub_commit: str | None) -> str:
    """The release note. States both numbers, and each language's own."""
    the_plan = Plan.read(work)
    package = json.loads((work / "package.json").read_text(encoding="utf-8"))
    report = json.loads((work / "words.json").read_text(encoding="utf-8"))
    dataset = f"https://huggingface.co/datasets/{DATASET_REPO}"
    revision = f"`{the_plan.dataset_tag}`"
    if hub_commit:
        revision += f" (commit `{hub_commit[:12]}`)"
    lines = [
        f"# {PACKAGE} {the_plan.version}",
        "",
        f"Paired with the dataset [`{DATASET_REPO}`]({dataset}) {the_plan.dataset_version}, "
        f"revision {revision}. The pack files in both are the ones at commit "
        f"`{the_plan.sha[:12]}`, and the package's manifest fingerprint is "
        f"`{package['fingerprint']}`.",
        "",
    ]
    if the_plan.baseline["kind"] == I18N_PACKAGE:
        lines.append(
            f"The first release of {PACKAGE}. Its words are compared with the packs "
            f"inside {report['baseline']}."
        )
        versions = history_sources(the_plan.history_seeds, the_plan.baseline["version"])
        listed = (
            f"{', '.join(versions[:-1])} and {versions[-1]}"
            if len(versions) > 1
            else versions[0]
        )
        lines += [
            "",
            f"Its word history also holds each pack's release inside {I18N_PACKAGE} "
            f"{listed}. A project that recorded one of them in `pack_versions` can "
            "move to this release's words with `legesher migrate`.",
        ]
    elif not the_plan.publish_package:
        lines.append(
            f"{PACKAGE} {the_plan.version} was already published; this release "
            f"pairs the dataset with it."
        )
    else:
        lines.append(f"Words are compared with {report['baseline']}.")
    others = sorted(
        {
            label_target(code)
            for code, entry in report["languages"].items()
            if entry["words"] != "removed"
        }
        - {TARGET}
    )
    if others:
        lines += [
            "",
            f"The dataset holds the Python packs. The packs for {', '.join(others)} "
            f"are in {PACKAGE} only.",
        ]
    lines += ["", "| Language | Release | Words |", "| --- | --- | --- |"]
    wording = {
        "same": "unchanged",
        "changed": "changed",
        "added": "new language",
        "removed": "removed",
    }
    for code, entry in report["languages"].items():
        lines.append(
            f"| `{code}` | `{entry['release'] or entry['before']}` | {wording[entry['words']]} |"
        )
    return "\n".join(lines) + "\n"


# -- before the dataset push -------------------------------------------------

#: The organization that owns the dataset; a token scoped to it can write there.
DATASET_OWNER = DATASET_REPO.split("/")[0]


def hub_token_problem(whoami: dict[str, Any]) -> str | None:
    """Why the token cannot push the dataset, read from the Hub's ``whoami-v2``.

    A read token is refused, as is a fine-grained token whose scopes give no
    write on the dataset or its organization. A token the answer does not
    describe passes here; the push itself is the last word.
    """
    token = (whoami.get("auth") or {}).get("accessToken") or {}
    role = token.get("role")
    if role == "read":
        return f"the token is read-only; the push writes to {DATASET_REPO}"
    if role == "fineGrained":
        scoped = (token.get("fineGrained") or {}).get("scoped")
        if scoped is None:
            return None
        for entry in scoped:
            name = (entry.get("entity") or {}).get("name")
            writes = "repo.write" in (entry.get("permissions") or [])
            if writes and name in (DATASET_REPO, DATASET_OWNER):
                return None
        return f"the token's scopes give no write on {DATASET_REPO}"
    return None


def check_hub_token(environ: dict[str, str], fetch: Any = None) -> None:
    """The release environment holds both keys, and the token can push.

    Run before anything is tagged. The token is read from the environment and
    sent in a header, never on a command line.
    """
    token = environ.get("HF_TOKEN", "")
    if environ.get("LEGESHER_HF_PUSH_APPROVED") != "1" or not token:
        raise ReleaseRefused(
            "the release environment holds no dataset token or no approval key; "
            "nothing was tagged"
        )

    def whoami() -> dict[str, Any]:
        request = urllib.request.Request(
            f"{HUB}/api/whoami-v2",
            headers={
                "Authorization": f"Bearer {token}",
                "User-Agent": "legesher-release",
            },
        )
        with urllib.request.urlopen(request, timeout=60) as response:  # nosec B310 - https only
            return json.loads(response.read())

    try:
        answer = (fetch or whoami)()
    except urllib.error.HTTPError as error:
        raise ReleaseRefused(f"the Hub refused the token ({error.code})") from None
    except urllib.error.URLError as error:
        raise ReleaseRefused(f"cannot reach the Hub: {error.reason}") from None
    problem = hub_token_problem(answer)
    if problem:
        raise ReleaseRefused(f"{problem}; nothing was tagged")


def dataset_pushed(work: Path, net: Net) -> bool:
    """Whether the Hub already holds this release's dataset revision.

    True when the release tag is on the Hub and that revision is the one the
    plan exported: the same dataset version, the same pairing with this
    build, and the same files. A re-run of a job that pushed and then stopped
    goes on to the checks after it. Any other revision under the tag is
    refused: a version is published once.
    """
    the_plan = Plan.read(work)
    if the_plan.dataset_tag not in net.hub_tags():
        return False
    built = json.loads((work / "manifest.json").read_text(encoding="utf-8"))
    try:
        planned = json.loads(
            (work / "export" / "manifest.json").read_text(encoding="utf-8")
        )
    except (OSError, ValueError) as error:
        raise ReleaseRefused(
            f"the release record holds no planned export manifest ({error}), so the "
            f"Hub's {the_plan.dataset_tag} cannot be compared with it"
        ) from None
    hub = net.hub_manifest(the_plan.dataset_tag) or {}
    expected = {
        "version": built.get("version"),
        "fingerprint": built.get("fingerprint"),
    }
    tag = the_plan.dataset_tag
    if hub.get("version") != the_plan.dataset_version:
        raise ReleaseRefused(
            f"the Hub's {tag} states version {hub.get('version')}, not "
            f"DATASET_VERSION {the_plan.dataset_version}"
        )
    if hub.get("legesher_packs") != expected:
        raise ReleaseRefused(
            f"the Hub's {tag} pairs with {hub.get('legesher_packs')}, not with this "
            f"build {expected}; a version is published once"
        )
    differ = sorted(
        rel
        for rel in set(planned.get("files") or {}) | set(hub.get("files") or {})
        if (planned.get("files") or {}).get(rel) != (hub.get("files") or {}).get(rel)
    )
    if differ:
        raise ReleaseRefused(
            f"the Hub's {tag} holds other files than the planned export: "
            f"{', '.join(differ[:5])}; a version is published once"
        )
    return True


# -- the command line --------------------------------------------------------


def _outputs(values: dict[str, Any]) -> None:
    """Hand values to later steps and jobs, when running in a workflow."""
    path = os.environ.get("GITHUB_OUTPUT")
    lines = [
        f"{k}={str(v).lower() if isinstance(v, bool) else v}" for k, v in values.items()
    ]
    if path:
        with open(path, "a", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
    print("\n".join(lines))


def _summary(text: str) -> None:
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(text + "\n")


def main(argv: list[str] | None = None, net: Net | None = None) -> int:
    net = net or Net()
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("plan")
    p.add_argument("--index", choices=sorted(INDEXES), required=True)
    p.add_argument("--ref", required=True)
    p.add_argument("--sha", required=True)
    p.add_argument("--work", type=Path, required=True)
    for name in ("words", "notes"):
        sub.add_parser(name).add_argument("--work", type=Path, required=True)
    sub.choices["notes"].add_argument("--hub-commit")
    sub.choices["notes"].add_argument("--out", type=Path, required=True)
    g = sub.add_parser("generation")
    g.add_argument("--gate", action="append", default=[], required=True)
    g.add_argument("--run-url")
    g.add_argument("--out", type=Path, required=True)
    c = sub.add_parser("check-build")
    c.add_argument("--work", type=Path, required=True)
    c.add_argument("--dist", type=Path, required=True)
    s = sub.add_parser("same-export")
    s.add_argument("--planned", type=Path, required=True)
    s.add_argument("--pushed", type=Path, required=True)
    sub.add_parser("check-hub-token")
    sub.add_parser("dataset-pushed").add_argument("--work", type=Path, required=True)
    v = sub.add_parser("verify")
    v.add_argument("--work", type=Path, required=True)
    v.add_argument("--installed", type=Path, required=True)
    args = parser.parse_args(argv)

    if args.command == "plan":
        args.work.mkdir(parents=True, exist_ok=True)
        result = plan(args.index, args.ref, args.sha, args.work, net)
        _outputs(
            {
                "version": result.version,
                "tag": result.tag,
                "tag_package": result.tag_package,
                "publish_package": result.publish_package,
                "dataset_version": result.dataset_version,
                "dataset_tag": result.dataset_tag,
                "push_dataset": result.push_dataset,
                "tag_dataset": result.tag_dataset,
            }
        )
        _summary(
            f"### {PACKAGE} {result.version} to {result.index}\n\n"
            f"- Commit `{result.sha}`\n"
            f"- Package: {'publish' if result.publish_package else 'already on the index'}"
            f" (previous release: {result.previous or 'none'})\n"
            f"- Dataset: {result.dataset_on_hub} on the Hub, {result.dataset_version} in the tree; "
            f"{'push' if result.push_dataset else 'no push'}\n"
            f"- Migration checks: {result.migration_checks}\n"
            + (
                f"- Word history: starts from the packs inside {I18N_PACKAGE} "
                + ", ".join(
                    history_sources(result.history_seeds, result.baseline["version"])
                )
                + "\n"
                if result.baseline["kind"] == I18N_PACKAGE
                else ""
            )
            + "".join(f"- {n}\n" for n in result.notes)
        )
    elif args.command == "words":
        report = words(args.work)
        changed = {c: e for c, e in report["languages"].items() if e["words"] != "same"}
        print(
            f"words compared with {report['baseline']}: {len(report['languages']) - len(changed)} unchanged"
        )
        for code, entry in changed.items():
            print(f"  {code}: {entry['words']}")
    elif args.command == "generation":
        args.out.write_text(
            json.dumps(generation_record(args.gate, args.run_url), indent=2) + "\n",
            encoding="utf-8",
        )
    elif args.command == "check-build":
        package = check_build(args.work, args.dist, net)
        _outputs({"fingerprint": package["fingerprint"]})
    elif args.command == "dataset-pushed":
        _outputs({"pushed": dataset_pushed(args.work, net)})
    elif args.command == "check-hub-token":
        check_hub_token(dict(os.environ))
        print("the dataset token can push")
    elif args.command == "same-export":
        same_export(args.planned, args.pushed)
    elif args.command == "verify":
        result = verify(args.work, args.installed, net)
        _outputs({"hub_commit": result["hub_commit"] or ""})
    elif args.command == "notes":
        args.out.write_text(notes(args.work, args.hub_commit), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
