"""Build hook for legesher-packs: the pack files, copied byte for byte.

The pack files are generated into ``libs/i18n/language-packs/`` and stay
there. This hook maps them into the artifact under ``legesher_packs/``
without copying anything into the source tree, and writes the manifest.

Two ways in:

* **From the monorepo** (the default, or ``-C packs-source=<dir>``): the
  source is the directory that holds one folder per target language. The
  hook maps every pack file, writes ``legesher_packs/manifest.json`` and
  maps the optional inputs below.
* **From the sdist**: the sdist already carries ``legesher_packs/python/``
  and its manifest. The hook checks every file under ``legesher_packs/``
  against the manifest's checksums and refuses the build on any difference.

Optional inputs, each a ``-C`` (``--config-setting``) value and each an
absolute path (the backend runs in this directory, so a relative path would
not mean what the caller meant):

* ``packs-source``: the pack tree to build from, instead of the monorepo's.
* ``generation-record``: a JSON object with ``database_revision`` and
  ``gates``, written where the packs were generated. Recorded as the
  manifest's ``generation``; ``null`` when none is given.
* ``history-dir``: the word history, one file per pack. Copied to
  ``legesher_packs/history/`` and listed in the manifest.
* ``dataset-revision``: the tag of the Hugging Face dataset revision built
  from the same pack files (``language-packs-v<version>``). Recorded as the
  manifest's ``dataset_revision``; ``null`` when none is given. Not a path.

The manifest's ``source`` names a commit only when every shipped pack file
is tracked at that commit, and says ``clean`` only when every file's bytes
equal the committed blob. A build from a changed or untracked tree is
allowed (the upgrade harness needs one) and says so.

Standard library only: the hook runs in an isolated build environment.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess  # nosec B404 - git is run with a fixed argument list
from pathlib import Path
from typing import Any

PACKAGE_DIR = "legesher_packs"
MANIFEST = f"{PACKAGE_DIR}/manifest.json"
HISTORY_DIR = f"{PACKAGE_DIR}/history"
DATASET = "legesher/language-packs"
MANIFEST_FORMAT = 1

#: The tree, relative to this file, when building inside the monorepo.
_MONOREPO_SOURCE = Path("..") / "i18n" / "language-packs"

#: The same pattern the pack version hook reads (require_pack_version_bump).
_VERSION_IN_INIT = re.compile(r'^__version__\s*=\s*"(?P<version>[^"]+)"', re.M)

#: A release number by the rule the loader reads it with (CORE-1893): three
#: numbers in ASCII digits with no leading zero, so one release has one
#: spelling (``0.0.5``, never ``0.0.05``) and the manifest and the loader can
#: never disagree.
_NUMBER = r"(?:0|[1-9][0-9]*)"
_RELEASE_NUMBER = re.compile(rf"{_NUMBER}\.{_NUMBER}\.{_NUMBER}")

#: Bytes of a pack's ``__init__.py`` read for its number, as the loader caps it.
_MAX_INIT_BYTES = 64 * 1024

#: The dataset revision the release run records: the dataset's release tag.
DATASET_REVISION = re.compile(rf"language-packs-v{_NUMBER}\.{_NUMBER}\.{_NUMBER}")

#: Files directly under a target folder that ship beside the packs.
_TARGET_FILES = ("version-index.yml",)


class PacksBuildError(RuntimeError):
    """The pack tree or the build inputs cannot make a correct package."""


def pdm_build_hook_enabled(context: Any) -> bool:
    # An editable install points at the source package, which holds no pack
    # files; the loader then falls through to its other sources.
    return context.target != "editable"


def pdm_build_update_files(context: Any, files: dict[str, Path]) -> None:
    root = Path(context.root)
    settings = context.config_settings
    source = _source(root, settings)
    if source is None:
        verify_against_manifest(root / PACKAGE_DIR)
        return

    _refuse_build_output_in_source(root)
    packs = collect_pack_files(source)
    history = collect_history_files(_optional_dir(settings, "history-dir"))
    for rel, path in packs.items():
        files[f"{PACKAGE_DIR}/{rel}"] = path
    for rel, path in history.items():
        files[f"{HISTORY_DIR}/{rel}"] = path

    manifest = build_manifest(
        version=context.config.metadata["version"],
        source=source,
        packs=packs,
        history=history,
        generation=_generation_record(settings),
        dataset_revision=_dataset_revision(settings),
    )
    out = context.ensure_build_dir() / MANIFEST
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    files[MANIFEST] = out


def _source(root: Path, settings: dict[str, Any]) -> Path | None:
    """The pack tree to build from, or None when building from an sdist.

    An unpacked sdist has ``PKG-INFO`` at its root. Its files were mapped
    when the sdist was built, so the inputs (which a frontend passes to both
    steps of an sdist-then-wheel build) are not applied a second time.
    """
    if (root / "PKG-INFO").is_file():
        if not (root / MANIFEST).is_file():
            raise PacksBuildError(f"the sdist at {root} carries no {MANIFEST}")
        return None
    given = _optional_dir(settings, "packs-source")
    if given is not None:
        return given
    default = (root / _MONOREPO_SOURCE).resolve()
    if default.is_dir():
        return default
    raise PacksBuildError(
        f"no pack tree at {default}: build from the monorepo, from an sdist, "
        "or pass -C packs-source=<dir>"
    )


def _refuse_build_output_in_source(root: Path) -> None:
    """The source package holds ``__init__.py`` (and its compiled copy) only.

    pdm-backend includes everything under ``legesher_packs/`` except ``.pyc``
    files, so a stale build output or any other file there would ship beside
    (or instead of) the tree's files, unchecked.
    """
    package = root / PACKAGE_DIR
    extra = sorted(
        path.relative_to(root).as_posix()
        for path in package.rglob("*")
        if path.is_file()
        and path.suffix != ".pyc"
        and path.relative_to(package).as_posix() != "__init__.py"
    )
    if extra:
        raise PacksBuildError(
            f"{', '.join(extra)} in the source package would ship unchecked; "
            "the build writes the pack files and the manifest. Remove them."
        )


def collect_pack_files(source: Path) -> dict[str, Path]:
    """Every file that ships, keyed by its path under ``legesher_packs/``.

    For each target folder: its ``version-index.yml``, and for each language
    folder the module's ``__init__.py`` (the language's own release number)
    and every ``packs/*.yml``. Every folder under a target must be a pack.
    """
    files: dict[str, Path] = {}
    targets = sorted(p for p in source.iterdir() if _shipped_dir(p))
    if not targets:
        raise PacksBuildError(f"{source} holds no target folder")
    for target_dir in targets:
        target = target_dir.name
        for path in sorted(target_dir.iterdir()):
            if path.is_dir() or path.name.startswith("."):
                continue
            if path.name not in _TARGET_FILES:
                raise PacksBuildError(
                    f"{path} is not a pack folder or a known file "
                    f"({', '.join(_TARGET_FILES)}); it would not ship"
                )
            files[f"{target}/{path.name}"] = path
        languages = sorted(p for p in target_dir.iterdir() if _shipped_dir(p))
        if not languages:
            raise PacksBuildError(f"{target_dir} holds no language folder")
        for lang_dir in languages:
            module = f"legesher_i18n_{target}_{lang_dir.name}"
            module_dir = lang_dir / module
            init = module_dir / "__init__.py"
            tiers = sorted((module_dir / "packs").glob("*.yml"))
            if not init.is_file() or not tiers:
                raise PacksBuildError(
                    f"{lang_dir} is not a pack: it needs {module}/__init__.py "
                    f"and at least one {module}/packs/*.yml"
                )
            read_release_number(init)
            base = f"{target}/{lang_dir.name}/{module}"
            files[f"{base}/__init__.py"] = init
            for tier in tiers:
                files[f"{base}/packs/{tier.name}"] = tier
    for path in files.values():
        _refuse_symbolic_links(path, source)
    return files


def _refuse_symbolic_links(path: Path, root: Path) -> None:
    """``path`` and every folder between it and ``root`` must be real."""
    current = path
    while current != root and current != current.parent:
        if current.is_symlink():
            raise PacksBuildError(f"{current} is a symbolic link; packs ship files")
        current = current.parent


def _shipped_dir(path: Path) -> bool:
    return (
        path.is_dir() and path.name != "__pycache__" and not path.name.startswith(".")
    )


def read_release_number(init: Path) -> str:
    """A language's own release number, from the ``__init__.py`` beside its packs.

    Refuses what the loader cannot read as a number: a file larger than a
    pack's ``__init__.py`` can be, no ``__version__`` line, more than one, or
    a value that is not three numbers with no leading zero.
    """
    with open(init, "rb") as fh:
        data = fh.read(_MAX_INIT_BYTES + 1)
    if len(data) > _MAX_INIT_BYTES:
        raise PacksBuildError(f"{init} is larger than {_MAX_INIT_BYTES} bytes")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as error:
        raise PacksBuildError(f"{init} is not UTF-8: {error}") from None
    found = _VERSION_IN_INIT.findall(text)
    if len(found) != 1:
        raise PacksBuildError(
            f'{init} must declare __version__ = "X.Y.Z" once (found {len(found)})'
        )
    if not _RELEASE_NUMBER.fullmatch(found[0]):
        raise PacksBuildError(f"{init} declares __version__ {found[0]!r}, not X.Y.Z")
    return found[0]


def collect_history_files(history_dir: Path | None) -> dict[str, Path]:
    """The word history files, keyed by their path under ``history/``."""
    if history_dir is None:
        return {}
    files: dict[str, Path] = {}
    for path in sorted(history_dir.rglob("*")):
        _refuse_symbolic_links(path, history_dir)
        if path.is_file():
            files[path.relative_to(history_dir).as_posix()] = path
    return files


def _absolute(settings: dict[str, Any], key: str) -> Path | None:
    given = settings.get(key)
    if not given:
        return None
    path = Path(given)
    if not path.is_absolute():
        raise PacksBuildError(
            f"{key} {given!r} is relative; pass an absolute path (the build "
            "runs in the package directory, not where it was started)"
        )
    return path


def _optional_dir(settings: dict[str, Any], key: str) -> Path | None:
    path = _absolute(settings, key)
    if path is None:
        return None
    if not path.is_dir():
        raise PacksBuildError(f"{key} {path} is not a directory")
    return path


def _generation_record(settings: dict[str, Any]) -> dict[str, Any] | None:
    given = _absolute(settings, "generation-record")
    if given is None:
        return None
    record = json.loads(given.read_text(encoding="utf-8"))
    if (
        not isinstance(record, dict)
        or not {"database_revision", "gates"} <= record.keys()
    ):
        raise PacksBuildError(
            f"generation-record {given} must be a JSON object with "
            "database_revision and gates"
        )
    return record


def _dataset_revision(settings: dict[str, Any]) -> str | None:
    given = settings.get("dataset-revision")
    if not given:
        return None
    if not isinstance(given, str) or not DATASET_REVISION.fullmatch(given):
        raise PacksBuildError(
            f"dataset-revision {given!r} is not a dataset release tag "
            "(language-packs-v<X.Y.Z>)"
        )
    return given


def sha256(path: Path) -> str:
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def fingerprint(checksums: dict[str, str]) -> str:
    """One checksum over every listed file: its path and its own checksum."""
    lines = "".join(f"{rel}\t{checksums[rel]}\n" for rel in sorted(checksums))
    return "sha256:" + hashlib.sha256(lines.encode("utf-8")).hexdigest()


def build_manifest(
    *,
    version: str,
    source: Path,
    packs: dict[str, Path],
    history: dict[str, Path],
    generation: dict[str, Any] | None,
    dataset_revision: str | None = None,
) -> dict[str, Any]:
    checksums = {rel: sha256(path) for rel, path in packs.items()}
    checksums.update({f"history/{rel}": sha256(path) for rel, path in history.items()})
    languages: dict[str, dict[str, str]] = {}
    for rel, path in packs.items():
        parts = rel.split("/")
        if len(parts) == 4 and parts[3] == "__init__.py":
            languages.setdefault(parts[0], {})[parts[1]] = read_release_number(path)
    return {
        "format": MANIFEST_FORMAT,
        "package": "legesher-packs",
        "version": version,
        "dataset": DATASET,
        # The dataset revision published from the same files, as its release
        # tag on the Hub. The release run records it; a local build has none.
        "dataset_revision": dataset_revision,
        "source": _git_source(source, packs),
        "generation": generation,
        "languages": languages,
        "files": dict(sorted(checksums.items())),
        "fingerprint": fingerprint(checksums),
    }


def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(  # nosec B603 B607 - fixed arguments, no shell
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    ).stdout


def git_blob_id(data: bytes, length: int) -> str:
    """The id git gives a blob with these bytes (SHA-1 or SHA-256 repositories)."""
    header = b"blob %d\0" % len(data)
    digest = hashlib.sha256 if length == 64 else hashlib.sha1
    return digest(header + data).hexdigest()  # nosec B324 - git's object id, not security


def _git_source(source: Path, packs: dict[str, Path]) -> dict[str, str | None]:
    """The commit the shipped pack files come from, and whether they equal it.

    Compares raw bytes with the committed blobs, so a checkout whose line
    endings git converted, or a copy git ignores, does not read as clean.
    """
    unknown: dict[str, str | None] = {"commit": None, "tree": None}
    try:
        top = Path(_git(source, "rev-parse", "--show-toplevel").strip()).resolve()
        commit = _git(source, "rev-parse", "HEAD").strip()
        under = source.resolve().relative_to(top).as_posix()
        listing = _git(top, "ls-tree", "-r", "-z", "HEAD", "--", under)
    except (OSError, ValueError, subprocess.CalledProcessError):
        return unknown
    blobs: dict[str, str] = {}
    for entry in listing.split("\0"):
        if entry:
            meta, path = entry.split("\t", 1)
            blobs[path] = meta.split()[2]
    clean = True
    for path in packs.values():
        try:
            repo_path = path.resolve().relative_to(top).as_posix()
        except ValueError:
            return unknown
        committed = blobs.get(repo_path)
        if committed is None:
            return unknown
        if git_blob_id(path.read_bytes(), len(committed)) != committed:
            clean = False
    return {"commit": commit, "tree": "clean" if clean else "dirty"}


def verify_against_manifest(package_dir: Path) -> None:
    """Building from an sdist: every file that would ship must match the manifest.

    Only compiled ``.pyc`` files are passed over: the backend never ships them.
    Anything else, in a ``__pycache__`` folder or not, ships and is checked.
    """
    manifest = json.loads((package_dir / "manifest.json").read_text(encoding="utf-8"))
    listed: dict[str, str] = manifest["files"]
    present = {
        p.relative_to(package_dir).as_posix()
        for p in package_dir.rglob("*")
        if p.is_file()
        and p.suffix != ".pyc"
        and p.relative_to(package_dir).as_posix()
        not in ("__init__.py", "manifest.json")
    }
    problems = sorted(
        [f"{rel}: not in the manifest" for rel in present - listed.keys()]
        + [f"{rel}: listed but missing" for rel in listed.keys() - present]
        + [
            f"{rel}: checksum differs"
            for rel in present & listed.keys()
            if sha256(package_dir / rel) != listed[rel]
        ]
    )
    if fingerprint(listed) != manifest["fingerprint"]:
        problems.append("fingerprint: does not match the listed checksums")
    if problems:
        raise PacksBuildError(
            "the sdist's files do not match its manifest:\n  " + "\n  ".join(problems)
        )
