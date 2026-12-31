"""The docs name a language pack's review stages the way the library does.

A pack's review stamp is ``experimental``, ``reviewed`` or ``official``
(``review_status`` in ``legesher_i18n.schema_validator``;
``libs/i18n/docs/pack-maturity-ladder.md`` says what each asserts). The
Supported Languages page explains those three stages, in that order, in every
docs language, and no guarded page goes back to the words used before them.

The Bridge API's ``status`` field is a separate, versioned contract with its
own values (``Literal`` on ``LanguageMetadata.status`` in
``legesher_i18n.language_registry``). The API Languages page lists those
values as returned and says how they line up with the three stages.

The list on the Supported Languages page and each language's own reference
page show a pack's stage by name. They take the names from
``docs/src/pack-reference/labels.json``, held here to the ones below.

What this cannot hold: whether a translated entry reads well. That is the
native reviewer's, and the translated pages carry a needs-review badge.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs" / "src" / "content" / "docs"
I18N = ROOT / "libs" / "i18n" / "legesher_i18n"
PAGE = Path("reference") / "supported-languages.mdx"
PACK_PAGE_LABELS = ROOT / "docs" / "src" / "pack-reference" / "labels.json"


def _literal(source: Path, field: str) -> list[str]:
    """The values of ``<field>: Literal[...]`` as the library declares them."""
    match = re.search(
        rf"^\s+{field}: Literal\[([^\]]+)\]", source.read_text(encoding="utf-8"), re.M
    )
    assert match, f"{source.relative_to(ROOT)} no longer declares {field} as a Literal"
    return re.findall(r'"([^"]+)"', match.group(1))


def _locales() -> list[str]:
    """The site's non-root languages: the keys of ``locales`` in the Starlight config."""
    config = (ROOT / "docs" / "astro.config.mjs").read_text(encoding="utf-8")
    block = re.search(r"\blocales:\s*\{(.*?)\n\t\t\t\},", config, re.S)
    assert block, (
        "docs/astro.config.mjs no longer has the locales block this test reads"
    )
    keys = re.findall(r"""^\s*['"]?([\w-]+)['"]?\s*:\s*\{""", block.group(1), re.M)
    assert "root" in keys, f"docs/astro.config.mjs locales read as {keys}"
    return [key for key in keys if key != "root"]


REVIEW_STAGES = _literal(I18N / "schema_validator.py", "review_status")
API_STATUSES = _literal(I18N / "language_registry.py", "status")
LOCALES = _locales()

# The stage names each docs language shows, in the library's order. The
# English names are checked against the library; a new docs language needs
# its three names here before its page can pass.
STAGE_NAMES = {
    "": ["Experimental", "Reviewed", "Official"],
    "es": ["Experimental", "Revisado", "Oficial"],
    "ar": ["تجريبية", "مُراجَعة", "رسمية"],
}

# The words the pages used for a stage before experimental, reviewed, official:
# "accepted" in any weight or letter case, and "available" (which the API still
# returns, and which is an ordinary word) only as a bold stage name.
RETIRED = re.compile(
    r"\baccepted\b|\baceptad[oa]s?\b|(?:ال)?مقبولة"
    r"|\*\*\s*(?:available|disponibles?|stable|estable|(?:ال)?متاحة)\s*\*\*",
    re.I,
)

# A legend entry: a list item that opens with a bold name and a colon.
ENTRY = re.compile(r"^- \*\*([^*]+)\*\*:", re.M)

GUARDED = [
    *(DOCS / locale / PAGE for locale in ["", *LOCALES]),
    *(DOCS / locale / "index.mdx" for locale in ["", *LOCALES]),
    ROOT / "README.md",
]
GUARDED_IDS = [str(path.relative_to(ROOT)) for path in GUARDED]


def _legend(locale: str) -> list[str]:
    """The entries of the page's stage legend: the section whose first entry is the first stage."""
    page = DOCS / locale / PAGE
    sections = re.split(r"^## ", page.read_text(encoding="utf-8"), flags=re.M)
    first = STAGE_NAMES[locale][0]
    legends = [
        ENTRY.findall(section)
        for section in sections
        if ENTRY.findall(section)[:1] == [first]
    ]
    assert len(legends) == 1, (
        f"{page.relative_to(ROOT)}: expected one section whose entries open with {first!r}"
    )
    return legends[0]


def test_the_library_ladder_has_three_stages() -> None:
    assert REVIEW_STAGES == ["experimental", "reviewed", "official"]


def test_the_english_names_are_the_library_names() -> None:
    assert [name.lower() for name in STAGE_NAMES[""]] == REVIEW_STAGES


def test_every_docs_language_has_its_stage_names() -> None:
    assert sorted(STAGE_NAMES) == sorted(["", *LOCALES]), (
        "add the new docs language's three stage names to STAGE_NAMES"
    )


def test_every_docs_language_has_the_page() -> None:
    found = sorted(str(page.relative_to(DOCS)) for page in DOCS.rglob(str(PAGE)))
    assert found == sorted(str(Path(locale) / PAGE) for locale in ["", *LOCALES])


@pytest.mark.parametrize(
    "locale", sorted(STAGE_NAMES), ids=lambda locale: locale or "en"
)
def test_page_explains_the_three_stages_in_order(locale: str) -> None:
    assert _legend(locale) == STAGE_NAMES[locale], str(
        (DOCS / locale / PAGE).relative_to(ROOT)
    )


@pytest.mark.parametrize("page", GUARDED, ids=GUARDED_IDS)
def test_page_uses_no_retired_stage_word(page: Path) -> None:
    found = [
        match.group(0) for match in RETIRED.finditer(page.read_text(encoding="utf-8"))
    ]
    assert found == [], f"{page.relative_to(ROOT)} uses {found}"


@pytest.mark.parametrize(
    "words",
    [
        "promoted to **accepted** status",
        "marked as accepted",
        "- **Available**:",
        "**available**",
        "estado **aceptado**",
    ]
    + [
        "- **Aceptado**:",
        "- **Disponible**:",
        "- **Estable**:",
        "- **Stable** (planned):",
        "الحالة **المقبولة**",
    ]
    + ["- **مقبولة**:", "- **متاحة**:"],
)
def test_retired_pattern_fires(words: str) -> None:
    assert RETIRED.search(words)


@pytest.mark.parametrize(
    "words",
    [
        "Legesher is available in pre-beta",
        "`available`",
        "moving up to **reviewed** and **official**",
        "**Experimental**",
    ],
)
def test_retired_pattern_leaves_current_words(words: str) -> None:
    assert not RETIRED.search(words)


def _pack_page_labels() -> dict:
    """The pack reference pages' labels per site language (``en`` is the root locale)."""
    return json.loads(PACK_PAGE_LABELS.read_text(encoding="utf-8"))


def test_every_docs_language_has_pack_page_labels() -> None:
    assert sorted(_pack_page_labels()) == sorted(
        locale or "en" for locale in ["", *LOCALES]
    ), "docs/src/pack-reference/labels.json needs an entry for every docs language"


@pytest.mark.parametrize(
    "locale", sorted(STAGE_NAMES), ids=lambda locale: locale or "en"
)
def test_pack_pages_name_the_three_stages_as_the_legend_does(locale: str) -> None:
    stages = _pack_page_labels()[locale or "en"]["stages"]
    missing = [stage for stage in REVIEW_STAGES if stage not in stages]
    assert missing == [], (
        f"docs/src/pack-reference/labels.json ({locale or 'en'}) has no name for {missing}"
    )
    assert [stages[stage] for stage in REVIEW_STAGES] == STAGE_NAMES[locale], (
        f"docs/src/pack-reference/labels.json ({locale or 'en'})"
    )


def test_api_page_lists_the_api_values_and_maps_them_to_the_stages() -> None:
    path = "docs/src/content/docs/api/languages.md"
    text = (ROOT / path).read_text(encoding="utf-8")
    rows = [line for line in text.splitlines() if line.startswith("| `status`")]
    assert len(rows) == 1, f"{path} no longer has one `status` row in its field table"
    assert sorted(re.findall(r"`([a-z_]+)`", rows[0].split("|")[2])) == sorted(
        API_STATUSES
    ), path
    prose = " ".join(line for line in text.splitlines() if not line.startswith("|"))
    naming = [
        clause
        for clause in re.split(r"[;.]\s", prose)
        if all(stage in clause for stage in REVIEW_STAGES)
    ]
    assert naming, f"{path} no longer names the three review stages in one clause"
    first, *later = REVIEW_STAGES
    mapping = [
        clause for clause in re.split(r"[;.]\s", prose) if "`available`" in clause
    ]
    assert len(mapping) == 1, (
        f"{path}: expected one clause that maps `available`, found {mapping}"
    )
    assert all(stage in mapping[0] for stage in later) and first not in mapping[0], (
        f"{path}: {mapping[0]!r}"
    )
