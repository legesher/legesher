"""The messages review check reads the template the generator writes (CORE-3232).

The generator (``scripts/generate_messages_review_docs.py``) writes each
pack's ``MESSAGES.md`` from the pack's ``pyproject.toml`` and version files.
The check (``legesher_i18n.intake.messages_gate``) runs where there is no
``pyproject.toml`` to read, from an installed pack, and renders the template
again to compare a review with it. Nothing copies the template between the
two, so this module holds them together: for every pack in the registry the
two build the same view from the same files, and what the check takes from
the installed module is what the generator takes from the project file.
"""

from __future__ import annotations

import importlib.util
import shutil
import sys
from pathlib import Path

import pytest

try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover - Python 3.10
    import tomli as tomllib  # type: ignore[import-not-found, no-redef]

from legesher_i18n.intake import messages_gate
from legesher_i18n.intake.messages_template import (
    parse_metadata_line,
    render_messages_template,
)
from legesher_i18n.intake.review_template import ReviewTemplateError
from legesher_i18n.language_registry import get_active_language_codes
from legesher_i18n.pack_loader import LanguagePackLoader, read_pack_version

ROOT = Path(__file__).resolve().parents[2]
PACKS_DIR = ROOT / "libs" / "i18n" / "language-packs" / "python"
CODES = sorted(get_active_language_codes())


def _load_generator():
    name = "generate_messages_review_docs"
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


GENERATOR = _load_generator()
WITH_MESSAGES = [
    code for code in CODES if (PACKS_DIR / code / GENERATOR.FILE_NAME).is_file()
]
WITHOUT_MESSAGES = [code for code in CODES if code not in WITH_MESSAGES]


def _project(code: str) -> dict:
    return tomllib.loads(
        (PACKS_DIR / code / "pyproject.toml").read_text(encoding="utf-8")
    )["project"]


def _module_dir(code: str) -> Path:
    (packs,) = (PACKS_DIR / code).glob("legesher_i18n_python_*/packs")
    return packs.parent


def test_the_registry_drives_the_test():
    assert len(WITH_MESSAGES) > 40 and "ar" in WITH_MESSAGES and "fr" in WITH_MESSAGES
    assert WITHOUT_MESSAGES, "some pack is expected to carry no messages"


@pytest.mark.parametrize("code", CODES)
def test_the_installed_module_states_what_the_project_file_states(code):
    """The check reads the name and version from the module; the generator, from the project."""
    project = _project(code)
    module = _module_dir(code)
    assert module.name.replace("_", "-") == project["name"]
    assert read_pack_version(module) == project["version"]


@pytest.mark.parametrize("code", CODES)
def test_the_pack_this_install_serves_is_the_one_in_the_tree(code):
    """Discovery finds the pack the tree holds, so both ways in read the same files."""
    found = LanguagePackLoader()._discover_packs().get(f"python-{code}")
    assert found is not None, f"no installed pack for {code}"
    assert Path(found).resolve() == _module_dir(code).resolve()


@pytest.mark.parametrize("code", WITH_MESSAGES)
def test_the_check_builds_the_view_the_generator_builds(code):
    written = GENERATOR.load_messages_view(code)
    for packs_root in (PACKS_DIR, None):
        read = messages_gate.load_messages_view(code, packs_root=packs_root)
        assert read == written, f"{code}: the check and the generator disagree"
    committed = (PACKS_DIR / code / GENERATOR.FILE_NAME).read_text(encoding="utf-8")
    text, versions, pythons = messages_gate.pack_messages_template(
        code, packs_root=PACKS_DIR
    )
    assert text == render_messages_template(written) == committed
    meta = parse_metadata_line(committed)
    assert meta.pack_version in versions and meta.python in pythons
    assert versions == set(messages_gate.known_pack_versions(PACKS_DIR / code)) | {
        meta.pack_version
    }


@pytest.mark.parametrize("code", WITHOUT_MESSAGES)
def test_a_pack_with_no_messages_has_no_template_on_either_side(code):
    assert not GENERATOR.load_messages_view(code).rows
    with pytest.raises(ReviewTemplateError, match="carries no error messages"):
        messages_gate.pack_messages_template(code, packs_root=PACKS_DIR)


@pytest.mark.parametrize("code", WITH_MESSAGES)
def test_a_changed_pack_changes_both_the_same_way(tmp_path, code):
    """A reworded sentence reaches the check and the generator alike."""
    root = tmp_path / "packs"
    shutil.copytree(PACKS_DIR / code, root / code)
    before = GENERATOR.load_messages_view(code)
    old = next(row.text for row in before.rows if "{" not in row.english)
    changed = 0
    for path in sorted((root / code).rglob("3.*.yml")):
        text = path.read_text(encoding="utf-8")
        if old in text:
            path.write_text(text.replace(old, f"{old} {old}"), encoding="utf-8")
            changed += 1
    assert changed, f"no {code} version file holds {old!r}"
    written = GENERATOR.load_messages_view(code, packs_root=root)
    read = messages_gate.load_messages_view(code, packs_root=root)
    assert read == written and written != before
    assert parse_metadata_line(render_messages_template(read)).digest != (
        parse_metadata_line(render_messages_template(before)).digest
    )


@pytest.mark.parametrize("code", WITH_MESSAGES)
def test_a_pack_without_its_newest_version_file_is_read_alike(tmp_path, code):
    """The Python on the first line is chosen the same way on both sides."""
    root = tmp_path / "packs"
    shutil.copytree(PACKS_DIR / code, root / code)
    files = sorted(
        (root / code).rglob("3.*.yml"),
        key=lambda path: tuple(map(int, path.stem.split("."))),
    )
    assert len(files) > 1
    files[-1].unlink()
    written = GENERATOR.load_messages_view(code, packs_root=root)
    read = messages_gate.load_messages_view(code, packs_root=root)
    assert read == written
    assert read.python == GENERATOR.load_messages_view(code).python
    assert tuple(map(int, read.python.split("."))) > tuple(
        map(int, files[-2].stem.split("."))
    )
