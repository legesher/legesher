"""Tests for the canon export.

The load-bearing ones are the refusals. This artifact publishes terminology
under other people's languages, so the interesting property is not that a
correct database exports correctly — it is that a database carrying something
unpublishable stops the export dead rather than shipping it.
"""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path

import pytest

from legesher_i18n.db.schema_v2 import (
    apply_schema_v2,
    contributor_id,
    endorsement_uid,
)
from scripts.export_canon import (
    DECLARED_LICENSE,
    DEFAULT_TARGET_REPO,
    PUSH_ENV_VAR,
    ROLE_BY_DECIDER,
    TARGET_OVERRIDE_ENV_VAR,
    LADDER,
    ExportRefused,
    export_canon,
    map_decider_role,
    require_intended_target,
    require_push_approval,
)
from scripts.correct_canon_review_rung import correct

OPT_ZH = "opt_" + "a" * 24
OPT_UK = "opt_" + "b" * 24
OPT_JS = "opt_" + "c" * 24


@pytest.fixture
def canon_db(tmp_path: Path) -> Path:
    """A v2 database holding one row of each kind the export has to tell apart.

    One Chinese row decided by a native reviewer, one Ukrainian row decided by
    a batch label, and one Arabic JavaScript row the target filter must remove.
    If a filter or the role mapping regresses, a test here fails with the
    specific row that got through or went missing.
    """
    path = tmp_path / "v2.db"
    conn = sqlite3.connect(path)
    apply_schema_v2(conn)

    conn.executemany(
        "INSERT INTO programming_languages (code, name, status) VALUES (?, ?, ?)",
        [("python", "Python", "shipping"), ("javascript", "JavaScript", "planned")],
    )
    conn.executemany(
        "INSERT INTO locales (tag, language_subtag, script_subtag, name, "
        "native_name, direction, in_registry) VALUES (?, ?, ?, ?, ?, ?, 1)",
        [
            ("zh-Hans", "zh", "Hans", "Chinese (Simplified)", "简体中文", "ltr"),
            ("uk", "uk", None, "Ukrainian", "Українська", "ltr"),
            ("ar", "ar", None, "Arabic", "العربية", "rtl"),
        ],
    )
    conn.executemany(
        "INSERT INTO concepts (id, slug, definition_en, category) VALUES (?, ?, ?, ?)",
        [
            (1, "true-constant", "The boolean truth value.", "value_literal"),
            (2, "print-builtin", "Write to standard output.", "builtin_operation"),
            (3, "const-declaration", "An immutable binding.", "declaration"),
        ],
    )
    conn.executemany(
        "INSERT INTO terms (concept_id, programming_language, name, category) "
        "VALUES (?, ?, ?, 'keyword')",
        [(1, "python", "True"), (2, "python", "print"), (3, "javascript", "const")],
    )
    conn.executemany(
        "INSERT INTO options (uid, concept_id, locale, surface_form, "
        "first_seen_at) VALUES (?, ?, ?, ?, '2026-06-01T00:00:00')",
        [
            (OPT_ZH, 1, "zh-Hans", "真实"),
            (OPT_UK, 2, "uk", "друкувати"),
            (OPT_JS, 3, "ar", "ثابت"),
        ],
    )
    conn.executemany(
        "INSERT INTO option_validations (option_uid, validator_version, "
        "identifier_valid, nfkc_stable, script_consistent, collides_en_keyword, "
        "min_interpreter_ok, format_chars_clean) "
        "VALUES (?, 'py-identifier-v1', 1, 1, 1, 0, 1, 1)",
        [(OPT_ZH,), (OPT_UK,), (OPT_JS,)],
    )
    conn.executemany(
        "INSERT INTO canon_selections (concept_id, locale, programming_language, "
        "option_uid, surface_form, status, decided_by, decision_reason, "
        "source_file) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [
            # Publishable: a native speaker's correction, still at `machine`
            # exactly as the real database has it.
            (
                1,
                "zh-Hans",
                "python",
                OPT_ZH,
                "真实",
                "machine",
                "reviewer_one_review",
                "Native speaker review correction",
                "libs/i18n/canon/zh-Hans.toml",
            ),
            # Publishable: a batch-decided word in a language whose pack has
            # shipped. The label is a process, never a person.
            (
                2,
                "uk",
                "python",
                OPT_UK,
                "друкувати",
                "machine",
                "language-showcase-draft",
                "Showcase draft",
                "libs/i18n/canon/uk.toml",
            ),
            # The term T4 population: a JavaScript-only concept in Arabic.
            (
                3,
                "ar",
                "javascript",
                OPT_JS,
                "ثابت",
                "machine",
                "claude-fable-5",
                "CORE-1371 in-session curation",
                "libs/i18n/canon/ar.toml",
            ),
        ],
    )
    conn.commit()
    conn.close()
    return path


def _rows(out_dir: Path) -> dict[str, list]:
    pq = pytest.importorskip("pyarrow.parquet")
    return pq.read_table(out_dir / "data" / "canon.parquet").to_pydict()


def test_javascript_selections_never_reach_the_artifact(
    canon_db: Path, tmp_path: Path
) -> None:
    """The T4 population is excluded by target, not by hoping nobody looks.

    ``canon_selections`` carries ``programming_language`` as a real populated
    column, so an unfiltered export would publish unreviewed Arabic JavaScript
    terminology *labelled by target* — worse than the corpus case, where it
    was only recoverable by a join.
    """
    out = tmp_path / "out"
    summary = export_canon(canon_db, out)
    rows = _rows(out)

    assert "ثابت" not in rows["surface_form"]
    assert "ar" not in rows["locale"]
    assert summary["filters"]["pl_scope"] == "python"


def test_a_language_whose_pack_has_shipped_reaches_the_artifact(
    canon_db: Path, tmp_path: Path
) -> None:
    """Ukrainian was held back while it was six showcase words; it is not now.

    Leaving a shipped language out would make the canon disagree with the
    corpus and the packs about which languages exist.
    """
    out = tmp_path / "out"
    summary = export_canon(canon_db, out)
    rows = _rows(out)

    assert "uk" in rows["locale"]
    assert "друкувати" in rows["surface_form"]
    assert "uk" not in summary["filters"]["excluded_locales"]


def test_a_held_back_locale_never_reaches_the_artifact(
    canon_db: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The locale filter still works for the next language seeded before it is built.

    The row count has to reconcile with the filter applied, and the ledger has
    to name what was held back so a reader can see the gap is deliberate.
    """
    from scripts import export_canon as exporter

    monkeypatch.setattr(exporter, "EXCLUDED_LOCALES", frozenset({"uk"}))
    out = tmp_path / "out"
    summary = export_canon(canon_db, out)
    rows = _rows(out)

    assert "uk" not in rows["locale"]
    assert "друкувати" not in rows["surface_form"]
    assert rows["locale"] == ["zh-Hans"]
    assert summary["filters"]["excluded_locales"] == ["uk"]


def test_the_publishable_rows_survive_with_their_roles_mapped(
    canon_db: Path, tmp_path: Path
) -> None:
    out = tmp_path / "out"
    export_canon(canon_db, out)
    rows = _rows(out)

    # Compared as sorted lists, so a row published twice fails here.
    assert sorted(zip(rows["locale"], rows["surface_form"], strict=True)) == [
        ("uk", "друкувати"),
        ("zh-Hans", "真实"),
    ]
    # The handle is gone; the fact that a native speaker decided it is not.
    # The batch label is gone too, and it never reads as a person.
    assert sorted(zip(rows["locale"], rows["decided_by"], strict=True)) == [
        ("uk", "automated"),
        ("zh-Hans", "native-reviewer"),
    ]


def test_an_unmapped_decider_refuses_the_export() -> None:
    """A default here is a silent data-loss bug wearing a sensible hat.

    This is not hypothetical: a mapping built from the ten most common values
    dropped a single-row reviewer into ``automated`` during scoping.
    """
    with pytest.raises(ExportRefused) as caught:
        map_decider_role("someone_we_have_not_seen")
    assert "no role mapping" in str(caught.value)


def test_a_reviewer_never_seen_before_resolves_on_their_first_row() -> None:
    """Handles resolve by shape, so a new reviewer needs no code change.

    Enumerating names would mean a reviewer's first contribution classifies as
    `automated` until someone remembers to add them — silent, and exactly the
    erasure this mapping exists to prevent.
    """
    assert map_decider_role("someone_new_review") == "native-reviewer"


def test_a_process_label_shaped_like_a_handle_is_not_a_reviewer() -> None:
    """`quality_review` fits the handle shape but is a maintainer pass.

    Explicit entries are consulted before the shape for exactly this reason;
    counting it as native review would overstate how much of the canon a
    native speaker has seen.
    """
    assert map_decider_role("quality_review") == "automated"


def test_no_contributor_handle_appears_in_the_exporter_source() -> None:
    """This repo goes public; contributor names must not be in it.

    The published artifact maps handles to roles precisely so identities stay
    out of it — listing those identities in the source that does the mapping
    would undo that one import statement away.
    """
    from scripts import export_canon

    source = Path(export_canon.__file__).read_text(encoding="utf-8")
    handles = re.findall(r"[\"\']([a-z][a-z0-9_.-]*_review)[\"\']", source)
    assert [h for h in handles if h not in {"quality_review"}] == []


@pytest.mark.parametrize(
    "label",
    [
        # First-words batches: Ukrainian, Nepali, Swahili, Filipino, Xhosa.
        "CORE-1644",
        "CORE-2477",
        "CORE-2478",
        "CORE-2479",
        "CORE-2480",
        # The six showcase words Ukrainian still selects.
        "language-showcase-draft",
        # The Python 3.15 words, every pack.
        "CORE-2833",
    ],
)
def test_a_backfill_batch_label_is_automated(label: str) -> None:
    """Each label a rebuild copies into ``decided_by`` has a deliberate role.

    A rebuild carries the pack database's decider into the canon, so a batch
    that lands there reaches the export under its own label. Without an entry
    the export refuses at the first such row; with a wrong one, a batch would
    read as a person's editorial call.
    """
    assert label in ROLE_BY_DECIDER
    assert map_decider_role(label) == "automated"


def test_a_null_decider_refuses_rather_than_defaulting() -> None:
    with pytest.raises(ExportRefused):
        map_decider_role(None)


def test_every_mapped_role_is_a_published_role() -> None:
    """The mapping cannot invent a role the card does not document."""
    from scripts.export_canon import PUBLISHED_ROLES

    assert set(ROLE_BY_DECIDER.values()) <= set(PUBLISHED_ROLES)


def test_no_internal_ticket_reaches_the_artifact(
    canon_db: Path, tmp_path: Path
) -> None:
    """No published file may cite a ticket, in any column or the card."""
    out = tmp_path / "out"
    export_canon(canon_db, out)

    for path in (out / "README.md", out / "reconciliation.json"):
        assert "CORE-" not in path.read_text(encoding="utf-8")
    for values in _rows(out).values():
        for value in values:
            assert "CORE-" not in str(value)


def test_no_contributor_handle_reaches_the_artifact(
    canon_db: Path, tmp_path: Path
) -> None:
    out = tmp_path / "out"
    export_canon(canon_db, out)
    assert "reviewer_one" not in (out / "README.md").read_text(encoding="utf-8")
    for values in _rows(out).values():
        for value in values:
            assert not str(value).endswith("_review")


def test_withheld_columns_are_absent(canon_db: Path, tmp_path: Path) -> None:
    """`decision_reason` and the source-file columns stay behind this round."""
    out = tmp_path / "out"
    export_canon(canon_db, out)
    columns = set(_rows(out))
    assert not columns & {
        "decision_reason",
        "source_file",
        "source_revision",
        "programming_language",
        "pl_scope",
    }


def test_identity_ok_is_a_real_boolean(canon_db: Path, tmp_path: Path) -> None:
    """SQLite has no bool; the artifact should not make a consumer guess."""
    pa = pytest.importorskip("pyarrow")
    pq = pytest.importorskip("pyarrow.parquet")
    out = tmp_path / "out"
    export_canon(canon_db, out)
    schema = pq.read_table(out / "data" / "canon.parquet").schema
    assert schema.field("identity_ok").type == pa.bool_()


def test_an_empty_export_refuses(tmp_path: Path) -> None:
    """Zero rows means the filters or the database are wrong, not that we ship nothing."""
    path = tmp_path / "empty.db"
    conn = sqlite3.connect(path)
    apply_schema_v2(conn)
    conn.commit()
    conn.close()
    with pytest.raises(ExportRefused, match="zero rows"):
        export_canon(path, tmp_path / "out")


def test_the_card_declares_the_licence(canon_db: Path, tmp_path: Path) -> None:
    out = tmp_path / "out"
    export_canon(canon_db, out)
    card = (out / "README.md").read_text(encoding="utf-8")
    assert f"license: {DECLARED_LICENSE}" in card
    assert DECLARED_LICENSE == "apache-2.0"


def test_the_card_explains_every_rung(canon_db: Path, tmp_path: Path) -> None:
    """The ladder is the most important column, so all four rungs get prose.

    A rung table alone tells a reader the counts without telling them what the
    counts mean, and `reviewed` vs `official` is exactly where a consumer would
    otherwise guess.
    """
    out = tmp_path / "out"
    card = (export_canon(canon_db, out), (out / "README.md").read_text("utf-8"))[1]
    for rung in LADDER:
        assert f"### `{rung}`" in card


def test_the_card_separates_canon_status_from_pack_tier(
    canon_db: Path, tmp_path: Path
) -> None:
    """Two ladders over two different things; conflating them is a known failure."""
    out = tmp_path / "out"
    export_canon(canon_db, out)
    card = (out / "README.md").read_text(encoding="utf-8")
    assert "not the same as the tier" in card


def test_a_language_with_no_human_input_is_machine(
    canon_db: Path, tmp_path: Path
) -> None:
    """Status is derived from the renderings, so it cannot drift from them."""
    out = tmp_path / "out"
    export_canon(canon_db, out)
    rows = _locale_rows(out)
    assert dict(zip(rows["locale"], rows["status"], strict=True)) == {
        "uk": "machine",
        "zh-Hans": "machine",
    }


def test_one_reviewed_word_makes_a_language_experimental(
    canon_db: Path, tmp_path: Path
) -> None:
    """`experimental` means in progress, at any coverage.

    A coverage threshold belongs to the review policy, which is still open;
    asserting one here would invent it.
    """
    conn = sqlite3.connect(canon_db)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        correct(conn)
    finally:
        conn.close()

    out = tmp_path / "out"
    export_canon(canon_db, out)
    rows = _locale_rows(out)
    # Only the language a person has touched moves; the batch-decided one
    # stays where it was.
    assert dict(zip(rows["locale"], rows["status"], strict=True)) == {
        "uk": "machine",
        "zh-Hans": "experimental",
    }
    assert dict(zip(rows["locale"], rows["experimental"], strict=True)) == {
        "uk": 0,
        "zh-Hans": 1,
    }


def test_a_language_is_only_reviewed_when_every_word_is(canon_db: Path) -> None:
    """Partial review must not claim a reviewed vocabulary."""
    from scripts.export_canon import language_status

    partial = {"machine": 10, "experimental": 5, "reviewed": 20, "official": 0}
    assert language_status(partial) == "experimental"
    complete = {"machine": 0, "experimental": 0, "reviewed": 35, "official": 0}
    assert language_status(complete) == "reviewed"
    certified = {"machine": 0, "experimental": 0, "reviewed": 0, "official": 35}
    assert language_status(certified) == "official"


def test_the_card_carries_its_banner(canon_db: Path, tmp_path: Path) -> None:
    """The card links the image relatively, so it has to ship beside it."""
    out = tmp_path / "out"
    export_canon(canon_db, out)
    card = (out / "README.md").read_text(encoding="utf-8")
    assert "![Legesher Language Canon](assets/language-canon-card.png)" in card
    assert (out / "assets" / "language-canon-card.png").is_file()


def test_a_stray_image_refuses_the_export(canon_db: Path, tmp_path: Path) -> None:
    """Everything under assets/ is push-eligible."""
    out = tmp_path / "out"
    export_canon(canon_db, out)
    (out / "assets" / "old-banner.png").write_text("stale")

    with pytest.raises(ExportRefused, match="does not\\n?\\s*write"):
        export_canon(canon_db, out)


def test_push_refuses_without_the_governance_signoff() -> None:
    with pytest.raises(ExportRefused, match="governance-signoff"):
        require_push_approval(None)


def test_push_refuses_without_the_env_key(monkeypatch: pytest.MonkeyPatch) -> None:
    """The flag and the variable are two separate keys on purpose."""
    monkeypatch.delenv(PUSH_ENV_VAR, raising=False)
    with pytest.raises(ExportRefused, match=PUSH_ENV_VAR):
        require_push_approval("CORE-1502")


def test_push_refuses_an_unrepeated_non_default_target(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv(TARGET_OVERRIDE_ENV_VAR, raising=False)
    with pytest.raises(ExportRefused, match="not the canonical"):
        require_intended_target("someone-else/language-canon")


def test_the_canonical_target_needs_no_override() -> None:
    require_intended_target(DEFAULT_TARGET_REPO)


def test_the_rung_correction_moves_native_review_and_is_idempotent(
    canon_db: Path,
) -> None:
    """One native reviewer earns `experimental`, never `reviewed`."""
    conn = sqlite3.connect(canon_db)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        first = correct(conn)
        second = correct(conn)
        rung = conn.execute(
            "SELECT status FROM canon_selections WHERE decided_by = 'reviewer_one_review'"
        ).fetchone()["status"]
    finally:
        conn.close()

    assert first["moved"] == 1
    assert second["moved"] == 0
    assert second["already_correct"] == 1
    assert rung == "experimental"


def test_the_rung_correction_dry_run_reports_and_writes_nothing(
    canon_db: Path,
) -> None:
    """A dry run that always reports zero reads as 'nothing to do'."""
    conn = sqlite3.connect(canon_db)
    conn.row_factory = sqlite3.Row
    try:
        result = correct(conn, dry_run=True)
        rung = conn.execute(
            "SELECT status FROM canon_selections WHERE decided_by = 'reviewer_one_review'"
        ).fetchone()["status"]
    finally:
        conn.close()

    assert result["moved"] == 1
    assert rung == "machine"


def test_a_stray_parquet_refuses_the_export(canon_db: Path, tmp_path: Path) -> None:
    """Every *.parquet in data/ is push-eligible, so a leftover would publish.

    Writing `canon.parquet` overwrites only itself. Without this guard a
    previous run's differently-named file rides into the dataset repo beside
    the real one and survives the public flip.
    """
    out = tmp_path / "out"
    export_canon(canon_db, out)
    (out / "data" / "canon-OLD-REVISION.parquet").write_text("stale")

    with pytest.raises(ExportRefused, match="does not write"):
        export_canon(canon_db, out)


def test_a_dangling_concept_refuses_rather_than_vanishing(
    canon_db: Path, tmp_path: Path
) -> None:
    """The concepts join is INNER: an orphan row would disappear silently."""
    conn = sqlite3.connect(canon_db)
    # Drop the concept out from under a canon row without touching the row.
    conn.execute("PRAGMA foreign_keys = OFF")
    conn.execute("DELETE FROM concepts WHERE id = 1")
    conn.commit()
    conn.close()

    with pytest.raises(ExportRefused, match="survived the concepts join"):
        export_canon(canon_db, tmp_path / "out")


def test_the_correction_deletes_only_the_targeted_scope(canon_db: Path) -> None:
    """One option can be canon under two targets with the same uid.

    A delete keyed on option_uid would remove both rows and restore one,
    silently dropping the other target's selection.
    """
    conn = sqlite3.connect(canon_db)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    # Give the reviewed Chinese option a second, JavaScript-scoped canon row,
    # exactly as `if` in Arabic has today.
    conn.execute(
        "INSERT INTO canon_selections (concept_id, locale, programming_language, "
        "option_uid, surface_form, status, decided_by, source_file) "
        "VALUES (1, 'zh-Hans', 'javascript', ?, '真实', 'machine', "
        "'automated', 'libs/i18n/canon/zh-Hans.toml')",
        (OPT_ZH,),
    )
    conn.commit()

    try:
        correct(conn)
        surviving = conn.execute(
            "SELECT pl_scope, status FROM canon_selections "
            "WHERE option_uid = ? ORDER BY pl_scope",
            (OPT_ZH,),
        ).fetchall()
    finally:
        conn.close()

    assert [(row["pl_scope"], row["status"]) for row in surviving] == [
        ("javascript", "machine"),
        ("python", "experimental"),
    ]


def _locale_rows(out_dir: Path) -> dict[str, list]:
    pq = pytest.importorskip("pyarrow.parquet")
    return pq.read_table(out_dir / "data" / "locales.parquet").to_pydict()


def test_the_locales_config_has_one_row_per_canon_locale(
    canon_db: Path, tmp_path: Path
) -> None:
    out = tmp_path / "out"
    export_canon(canon_db, out)
    assert _locale_rows(out)["locale"] == sorted(set(_rows(out)["locale"]))


def test_locale_counts_are_derived_from_the_canon_rows(
    canon_db: Path, tmp_path: Path
) -> None:
    """The two configs cannot disagree, because one is counted from the other."""
    out = tmp_path / "out"
    export_canon(canon_db, out)
    canon, locales = _rows(out), _locale_rows(out)

    assert sum(locales["decisions"]) == len(canon["locale"])
    for index, locale in enumerate(locales["locale"]):
        rungs = [
            canon["status"][i]
            for i, row_locale in enumerate(canon["locale"])
            if row_locale == locale
        ]
        assert locales["decisions"][index] == len(rungs)
        assert locales["experimental"][index] == rungs.count("experimental")
        assert locales["machine"][index] == rungs.count("machine")


def test_language_attributes_live_only_in_the_locales_config(
    canon_db: Path, tmp_path: Path
) -> None:
    """Normalised on purpose, unlike the packs dataset.

    The packs `vocabulary` config denormalised language_name / native_name /
    rtl / tier into 46,512 rows, which means a locale's tier has to be updated
    in two places and can drift. Here the attributes exist once and `canon`
    joins on `locale`.
    """
    out = tmp_path / "out"
    export_canon(canon_db, out)
    canon_columns = set(_rows(out))
    assert not canon_columns & {"language_name", "native_name", "rtl"}
    assert {"language_name", "native_name", "rtl"} <= set(_locale_rows(out))


def test_pack_tier_is_absent_from_the_canon_dataset(
    canon_db: Path, tmp_path: Path
) -> None:
    """Row rung and pack tier are two ladders; carrying both here conflates them."""
    out = tmp_path / "out"
    export_canon(canon_db, out)
    assert "tier" not in set(_rows(out))
    assert "tier" not in set(_locale_rows(out))


def test_a_locale_with_no_metadata_row_refuses(canon_db: Path, tmp_path: Path) -> None:
    """The artifact must not name a language it cannot describe."""
    conn = sqlite3.connect(canon_db)
    conn.execute("PRAGMA foreign_keys = OFF")
    conn.execute("DELETE FROM locales WHERE tag = 'zh-Hans'")
    conn.commit()
    conn.close()

    with pytest.raises(ExportRefused, match="no row in the locales table"):
        export_canon(canon_db, tmp_path / "out")


def test_the_card_tables_every_language_with_its_ladder(
    canon_db: Path, tmp_path: Path
) -> None:
    """One row per language, carrying its rung counts.

    The card's job is to let someone see how far along their language is
    before they download anything.
    """
    out = tmp_path / "out"
    export_canon(canon_db, out)
    card = (out / "README.md").read_text(encoding="utf-8")
    for locale in sorted(set(_rows(out)["locale"])):
        assert f"| `{locale}` |" in card


def test_the_card_states_the_licence_in_prose(canon_db: Path, tmp_path: Path) -> None:
    """A frontmatter tag is machine-readable; a reader needs the sentence."""
    out = tmp_path / "out"
    export_canon(canon_db, out)
    card = (out / "README.md").read_text(encoding="utf-8")
    assert "## Licence and citation" in card
    assert "Apache-2.0" in card.split("## Licence and citation", 1)[1]


def _endorse(db: Path, option_uid: str, method: str = "github") -> None:
    """Attach one live endorsement from a real person to an option."""
    person = contributor_id("someone")
    created = "2026-07-01T00:00:00"
    conn = sqlite3.connect(db)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("INSERT OR IGNORE INTO contributors (id) VALUES (?)", (person,))
    conn.execute(
        "INSERT INTO endorsements (uid, option_uid, contributor_id, method, "
        "rung_at_endorsement, created_at) VALUES (?, ?, ?, ?, 'contributor', ?)",
        (
            endorsement_uid(option_uid, person, method, created),
            option_uid,
            person,
            method,
            created,
        ),
    )
    conn.commit()
    conn.close()


def test_an_endorsed_rendering_is_not_machine(canon_db: Path) -> None:
    """Someone put their name behind this word; `machine` says nobody did.

    This is the population the recovered legesher-translations review history
    lands in: contributors voted on renderings that were later selected as
    canon, and the rung was reporting them as auto-picked and unreviewed.
    """
    _endorse(canon_db, OPT_ZH)
    conn = sqlite3.connect(canon_db)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        result = correct(conn)
        rung = conn.execute(
            "SELECT status FROM canon_selections WHERE option_uid = ? "
            "AND pl_scope = 'python'",
            (OPT_ZH,),
        ).fetchone()["status"]
    finally:
        conn.close()

    assert result["moved"] >= 1
    assert rung == "experimental"


def test_an_endorsement_on_a_different_option_moves_nothing(
    canon_db: Path,
) -> None:
    """Evidence has to be about THIS word, not about the concept.

    A rendering that was proposed and endorsed but NOT selected says nothing
    about the rendering that was; counting it would inflate the ladder with
    other options' support.
    """
    conn = sqlite3.connect(canon_db)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute(
        "INSERT INTO options (uid, concept_id, locale, surface_form, "
        "first_seen_at) VALUES (?, 1, 'zh-Hans', '真', '2026-06-01T00:00:00')",
        ("opt_" + "d" * 24,),
    )
    conn.commit()
    conn.close()
    _endorse(canon_db, "opt_" + "d" * 24)

    conn = sqlite3.connect(canon_db)
    conn.row_factory = sqlite3.Row
    try:
        rows = correct(conn, dry_run=True)
    finally:
        conn.close()

    # Only the native-reviewer row qualifies; the rival option's endorsement
    # is not evidence about the selected rendering.
    assert rows["found"] == 1
