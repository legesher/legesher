"""Target-gating of the audit gates (CORE-1372).

Two checks in ``validate_pack_strict`` are Python-specific and must not run
against a non-Python target:

* the CPython-XID min-interpreter check (a CPython Unicode-version trap), and
* the cross-partition collision pass (CPython ``tokenize`` dispatches flat;
  JavaScript's acorn AST is category-aware, so cross-partition homonyms are
  legal — D4).

These tests assert both the engine toggles (``validate_pack_strict`` /
``_strict_duplicate_findings``) and the audit script's target plumbing
(``audit_packs``' packs root, discovery glob, and per-file gating). Fixtures are
synthetic — they assert gate *behaviour*, not the state of any shipped pack.
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

from legesher_i18n import pack_loader
from legesher_i18n.schema_validator import LanguagePackSchema, SchemaValidator
from legesher_i18n.scripts import audit_packs, enforce_data_contract
from legesher_i18n.word_history import WORD_SECTIONS

# A character that only became a valid identifier char in CPython 3.13
# (Unicode 15.1 XID). Pulled from the validator's own set so the test tracks it,
# and taken as ``min`` rather than ``next(iter(...))``: the set now holds 5,674
# characters, and frozenset iteration order over strings varies with the hash
# seed, so an arbitrary member would make the fixture differ run to run.
_XID_313_ONLY = min(SchemaValidator._XID_ONLY_FROM_CPYTHON_313)


def _schema(**sections: object) -> LanguagePackSchema:
    return LanguagePackSchema.model_construct(
        language=sections.get("language", "en"),
        target=sections.get("target", "python"),
        version=sections.get("version", "3.10"),
        extends=None,
        keywords=sections.get("keywords", {}),
        builtins=sections.get("builtins", {}),
        exceptions=sections.get("exceptions", {}),
        implicit_params=sections.get("implicit_params", {}),
        operators={},
        standard_library={},
        cultural_notes=[],
        metadata=None,
    )


def _codes(findings) -> list[str]:
    return [f.code for f in findings]


class TestCrossSectionToggle:
    """``run_cross_section`` gates only the cross-partition pass."""

    def test_cross_section_runs_by_default(self) -> None:
        schema = _schema(
            builtins={"len": "shared"},
            implicit_params={"self": "shared"},
        )
        findings = SchemaValidator._strict_duplicate_findings(schema)
        assert any(
            f.code == "duplicate-target" and "multiple sections" in f.message
            for f in findings
        )

    def test_cross_section_suppressed_when_off(self) -> None:
        schema = _schema(
            builtins={"len": "shared"},
            implicit_params={"self": "shared"},
        )
        findings = SchemaValidator._strict_duplicate_findings(
            schema, include_cross_section=False
        )
        assert not any("multiple sections" in f.message for f in findings)

    def test_intra_section_duplicates_still_run_when_cross_off(self) -> None:
        # In-partition reversibility (Rule 2) applies to every target, so a
        # duplicate *within* a partition is still an error even for JS.
        schema = _schema(keywords={"if": "same", "while": "same"})
        findings = SchemaValidator._strict_duplicate_findings(
            schema, include_cross_section=False
        )
        assert any(
            f.code == "duplicate-target" and "is reused" in f.message for f in findings
        )


class TestMinInterpreterToggle:
    """``run_min_interpreter`` gates the CPython-XID check."""

    def test_min_interpreter_runs_by_default(self) -> None:
        schema = _schema(version="3.10", builtins={"len": f"x{_XID_313_ONLY}"})
        findings = SchemaValidator.validate_pack_strict(schema, "en")
        assert "min-interpreter-xid" in _codes(findings)

    def test_min_interpreter_suppressed_when_off(self) -> None:
        schema = _schema(version="3.10", builtins={"len": f"x{_XID_313_ONLY}"})
        findings = SchemaValidator.validate_pack_strict(
            schema, "en", run_min_interpreter=False
        )
        assert "min-interpreter-xid" not in _codes(findings)


class TestAuditPackFileTargetGating:
    """``_audit_pack_file`` runs the Python-only gates only for python."""

    def _pack(self) -> SimpleNamespace:
        # Both a cross-partition homonym and a 3.13-only XID char.
        return SimpleNamespace(
            language="en",
            target="python",
            version="3.10",
            keywords={},
            builtins={"len": "shared"},
            exceptions={},
            implicit_params={"self": "shared", "cls": f"y{_XID_313_ONLY}"},
            metadata=None,
        )

    def test_python_target_flags_both(self) -> None:
        loader = SimpleNamespace(load=lambda *a, **k: self._pack())
        pack_path = audit_packs._language_packs_root("python") / "en/x/packs/3.10.yml"
        _lang, _version, findings = audit_packs._audit_pack_file(
            loader, pack_path, "python"
        )
        codes = _codes(findings)
        assert "min-interpreter-xid" in codes
        assert any(
            f.code == "duplicate-target" and "multiple sections" in f.message
            for f in findings
        )

    def test_javascript_target_skips_both(self) -> None:
        loader = SimpleNamespace(load=lambda *a, **k: self._pack())
        pack_path = (
            audit_packs._language_packs_root("javascript") / "en/x/packs/3.10.yml"
        )
        _lang, _version, findings = audit_packs._audit_pack_file(
            loader, pack_path, "javascript"
        )
        codes = _codes(findings)
        assert "min-interpreter-xid" not in codes
        assert not any("multiple sections" in f.message for f in findings)


class TestPacksRootAndDiscovery:
    """The packs root and discovery glob follow ``--target``."""

    def test_root_is_target_scoped(self) -> None:
        assert audit_packs._language_packs_root("python").name == "python"
        assert audit_packs._language_packs_root("javascript").name == "javascript"
        # Default preserves python.
        assert audit_packs._language_packs_root().name == "python"

    def test_discovery_glob_matches_target_package_dir(self, tmp_path) -> None:
        # A JS-named package dir is discovered for the javascript target...
        js = tmp_path / "es" / "legesher_i18n_javascript_es" / "packs"
        js.mkdir(parents=True)
        (js / "es2022.yml").write_text("", encoding="utf-8")
        # ...and a python-named one under the same root is not.
        py = tmp_path / "fr" / "legesher_i18n_python_fr" / "packs"
        py.mkdir(parents=True)
        (py / "3.10.yml").write_text("", encoding="utf-8")

        found = audit_packs._discover_pack_files(tmp_path, None, "javascript")
        names = {p.name for p in found}
        assert names == {"es2022.yml"}


HINDI = {"lambda": "लैम्ब्डा", "let": "मान", "in": "में"}
ARABIC = {"lambda": "لامدا", "let": "ليكن", "in": "في"}


def _write_pack(
    root: Path, target: str, lang: str, files: dict[str, dict[str, str]]
) -> Path:
    """A pack in the tree's layout; ``files`` maps a file stem to its keywords."""
    packs = root / target / lang / f"legesher_i18n_{target}_{lang}" / "packs"
    packs.mkdir(parents=True)
    (packs.parent / "__init__.py").write_text('__version__ = "0.0.1"\n', "utf-8")
    for stem, keywords in files.items():
        data = {
            "language": lang,
            "target": target,
            "version": "3.10" if target == "python" else "1.0",
            "keywords": keywords,
            "builtins": {},
            "exceptions": {},
        }
        text = yaml.safe_dump(data, allow_unicode=True)
        (packs / f"{stem}.yml").write_text(text, "utf-8")
    return packs


@pytest.fixture
def tree(tmp_path, monkeypatch) -> Path:
    """A pack tree with Python and one other programming language."""
    monkeypatch.setattr(audit_packs, "_PACKS_ROOT", tmp_path)
    monkeypatch.setattr(pack_loader, "_MONOREPO_PACKS_ROOT", tmp_path)
    _write_pack(tmp_path, "python", "hi", {"3.10": {"if": "अगर"}})
    _write_pack(tmp_path, "lambda-calculus", "hi", {"1.0": HINDI, "default": HINDI})
    _write_pack(tmp_path, "lambda-calculus", "ar", {"1.0": ARABIC, "default": ARABIC})
    return tmp_path


class TestEveryTargetIsAudited:
    """With no ``--target`` the audit reads every programming language."""

    def test_the_real_tree_is_covered(self) -> None:
        folders = {p.name for p in audit_packs._PACKS_ROOT.iterdir() if p.is_dir()}
        assert "python" in folders
        assert set(audit_packs._targets_in_tree()) == folders - {"__pycache__"}

    def test_a_sound_tree_passes_and_counts_every_file(self, tree, capsys) -> None:
        assert audit_packs.main([]) == 0
        assert "Packs audited: 5" in capsys.readouterr().out

    def test_an_error_in_another_target_fails_the_audit(self, tree, capsys) -> None:
        # Two keywords with one word: the pack cannot be read back.
        twice = {**HINDI, "let": HINDI["in"]}
        _write_pack(tree, "lambda-calculus", "mr", {"1.0": twice, "default": twice})
        assert audit_packs.main([]) == 1
        out = capsys.readouterr().out
        assert "=== lambda-calculus/mr" in out and "duplicate-target" in out

    def test_target_limits_the_audit(self, tree, capsys) -> None:
        assert audit_packs.main(["--target", "lambda-calculus"]) == 0
        assert "Packs audited: 4" in capsys.readouterr().out

    def test_a_target_without_a_folder_is_refused(self, tree, capsys) -> None:
        with pytest.raises(SystemExit) as refused:
            audit_packs.main(["--target", "iota"])
        assert refused.value.code == 2
        assert "iota" in capsys.readouterr().err

    def test_lang_need_not_have_every_target(self, tree, capsys) -> None:
        assert audit_packs.main(["--lang", "ar"]) == 0
        assert "Packs audited: 2" in capsys.readouterr().out
        assert audit_packs.main(["--lang", "es"]) == 2

    def test_a_target_folder_without_a_pack_is_refused(self, tree, capsys) -> None:
        (tree / "iota" / "hi").mkdir(parents=True)
        assert audit_packs.main([]) == 2
        assert "iota" in capsys.readouterr().err
        assert audit_packs.main(["--lang", "hi"]) == 2

    def test_a_tree_without_packs_is_refused(self, tmp_path, monkeypatch) -> None:
        for root in (tmp_path, tmp_path / "missing"):
            monkeypatch.setattr(audit_packs, "_PACKS_ROOT", root)
            assert audit_packs.main([]) == 2


class TestDataContractReadsEveryTarget:
    """The data contract check finds its packs the way the audit does."""

    def test_a_sound_tree_passes_and_counts_every_file(self, tree, capsys) -> None:
        assert enforce_data_contract.main([]) == 0
        assert "Pack files checked: 5" in capsys.readouterr().out

    def test_code_in_another_target_fails_the_check(self, tree, capsys) -> None:
        packs = tree / "lambda-calculus/ar/legesher_i18n_lambda-calculus_ar/packs"
        with (packs / "1.0.yml").open("a", encoding="utf-8") as fh:
            fh.write("on_load: boom\n")
        assert enforce_data_contract.main([]) == 1
        assert "unknown-key" in capsys.readouterr().out
        assert enforce_data_contract.main(["--target", "python"]) == 0

    def test_a_target_folder_without_a_pack_is_refused(self, tree, capsys) -> None:
        (tree / "iota" / "hi").mkdir(parents=True)
        assert enforce_data_contract.main([]) == 2
        assert "iota" in capsys.readouterr().err


class TestDefaultFile:
    """A pack for a target other than Python answers when no version is named."""

    def test_a_missing_default_is_an_error(self, tree, capsys) -> None:
        (
            tree
            / "lambda-calculus/ar/legesher_i18n_lambda-calculus_ar/packs/default.yml"
        ).unlink()
        assert audit_packs.main([]) == 1
        out = capsys.readouterr().out
        assert "missing-default (lambda-calculus/ar default)" in out
        assert "Packs audited: 4" in out
        assert "lambda-calculus/hi" not in out

    def test_python_packs_need_none(self, tree, capsys) -> None:
        assert audit_packs.main(["--target", "python"]) == 0
        assert "missing-default" not in capsys.readouterr().out

    def test_a_default_with_other_words_is_an_error(self, tree, capsys) -> None:
        other = {**HINDI, "let": "मानो"}
        _write_pack(tree, "lambda-calculus", "mr", {"1.0": HINDI, "default": other})
        assert audit_packs.main([]) == 1
        out = capsys.readouterr().out
        assert "default-differs (lambda-calculus/mr default)" in out
        assert "other keywords than 1.0.yml" in out

    def test_a_default_that_states_no_version_of_the_pack_is_an_error(
        self, tree, capsys
    ) -> None:
        _write_pack(tree, "lambda-calculus", "mr", {"2.0": HINDI, "default": HINDI})
        assert audit_packs.main([]) == 1
        assert "default-version (lambda-calculus/mr default)" in capsys.readouterr().out

    @pytest.mark.parametrize("stems", [["default"], ["default", "1.0"]])
    def test_a_default_that_states_a_later_version_is_an_error(
        self, tree, capsys, stems
    ) -> None:
        """The loader answers a later version with the newest it has, also when
        that file states the later version itself."""
        packs = _write_pack(
            tree, "lambda-calculus", "mr", {"1.0": HINDI, "default": HINDI}
        )
        for stem in stems:
            path = packs / f"{stem}.yml"
            text = path.read_text("utf-8")
            path.write_text(text.replace("'1.0'", "'1.5'"), "utf-8")
        assert audit_packs.main([]) == 1
        out = capsys.readouterr().out
        assert "default-version (lambda-calculus/mr default)" in out
        assert "states version 1.5, which the pack does not have" in out

    def test_every_word_section_of_a_default_is_compared(self, tree, capsys) -> None:
        for section in WORD_SECTIONS:
            packs = tree / "lambda-calculus/hi/legesher_i18n_lambda-calculus_hi/packs"
            data = yaml.safe_load((packs / "1.0.yml").read_text("utf-8"))
            data[section] = {**data.get(section, {}), "succ": "अगला"}
            (packs / "default.yml").write_text(
                yaml.safe_dump(data, allow_unicode=True), "utf-8"
            )
            assert audit_packs.main([]) == 1, section
            assert f"has other {section} than 1.0.yml" in capsys.readouterr().out

    @pytest.mark.parametrize("name", ["default", "1.0"])
    @pytest.mark.parametrize(
        "content",
        [b"a: [1", b"\xff\xfe\x00", b"- a\n- b\n"],
        ids=["yaml", "utf8", "list"],
    )
    def test_a_file_that_cannot_be_read_is_reported_with_the_rest(
        self, tree, capsys, name, content
    ) -> None:
        packs = tree / "lambda-calculus/ar/legesher_i18n_lambda-calculus_ar/packs"
        (packs / f"{name}.yml").write_bytes(content)
        assert audit_packs.main([]) == 1
        out = capsys.readouterr().out
        assert f"load-error (lambda-calculus/ar {name})" in out
        assert "Packs audited: 5" in out
