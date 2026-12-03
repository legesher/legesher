"""The docs name a language pack's review stages the way the library does.

A pack's review stamp is ``experimental``, ``reviewed`` or ``official``
(``review_status`` in ``legesher_i18n.schema_validator``;
``libs/i18n/docs/pack-maturity-ladder.md`` says what each asserts). The
Supported Languages page explains those three stages in every docs language,
and no page goes back to the words used before them.

The Bridge API's ``status`` field is a separate, versioned contract with its
own values (``Literal`` on ``LanguageMetadata.status`` in
``legesher_i18n.language_registry``). The API Languages page lists those
values as returned and says how they line up with the three stages.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs" / "src" / "content" / "docs"
I18N = ROOT / "libs" / "i18n" / "legesher_i18n"


def _literal(source: Path, field: str) -> list[str]:
    """The values of ``<field>: Literal[...]`` as the library declares them."""
    match = re.search(
        rf"^\s+{field}: Literal\[([^\]]+)\]", source.read_text(encoding="utf-8"), re.M
    )
    assert match, f"{source.relative_to(ROOT)} no longer declares {field} as a Literal"
    return re.findall(r'"([^"]+)"', match.group(1))


REVIEW_STAGES = _literal(I18N / "schema_validator.py", "review_status")
API_STATUSES = _literal(I18N / "language_registry.py", "status")

# One Supported Languages page per docs language, found in the tree.
PAGES = sorted(DOCS.rglob("reference/supported-languages.md"))
PAGE_IDS = [str(page.relative_to(DOCS)) for page in PAGES]

# The words the pages used for a stage before experimental, reviewed, official.
RETIRED = (
    "**accepted**",
    "**Available**",
    "**aceptado**",
    "**Disponible**",
    "**المقبولة**",
    "**متاحة**",
)

# A legend entry: a list item that opens with a bold stage name and a colon.
ENTRY = re.compile(r"^- \*\*([^*]+)\*\*:", re.M)


def _legend(page: Path) -> str:
    """The one section of the page that explains the stages."""
    sections = re.split(r"^## ", page.read_text(encoding="utf-8"), flags=re.M)
    explaining = [section for section in sections if ENTRY.search(section)]
    assert len(explaining) == 1, (
        f"{page.relative_to(ROOT)}: expected one section of stage entries"
    )
    return explaining[0]


def test_the_library_ladder_has_three_stages() -> None:
    assert REVIEW_STAGES == ["experimental", "reviewed", "official"]


def test_every_docs_language_has_the_page() -> None:
    # The site's own list of languages: each non-root entry of `locales` in the Starlight config.
    config = (ROOT / "docs" / "astro.config.mjs").read_text(encoding="utf-8")
    locales = re.findall(r"^\s+(\w+): \{ label: '[^']+', lang: '\1'", config, re.M)
    assert locales, (
        "docs/astro.config.mjs no longer lists the docs languages this test reads"
    )
    assert PAGE_IDS == sorted(
        [
            "reference/supported-languages.md",
            *(f"{locale}/reference/supported-languages.md" for locale in locales),
        ]
    )


@pytest.mark.parametrize("page", PAGES, ids=PAGE_IDS)
def test_page_explains_one_entry_per_stage(page: Path) -> None:
    entries = ENTRY.findall(_legend(page))
    assert len(entries) == len(REVIEW_STAGES), (
        f"{page.relative_to(ROOT)} explains {entries}"
    )


def test_english_page_uses_the_library_names() -> None:
    entries = ENTRY.findall(_legend(DOCS / "reference" / "supported-languages.md"))
    assert [entry.lower() for entry in entries] == REVIEW_STAGES


@pytest.mark.parametrize(
    "page", [*PAGES, ROOT / "README.md"], ids=[*PAGE_IDS, "README.md"]
)
def test_page_uses_no_retired_stage_word(page: Path) -> None:
    text = page.read_text(encoding="utf-8")
    assert [word for word in RETIRED if word in text] == [], page.relative_to(ROOT)


def test_api_page_lists_the_api_values_and_maps_them_to_the_stages() -> None:
    text = (DOCS / "api" / "languages.md").read_text(encoding="utf-8")
    row = next(line for line in text.splitlines() if line.startswith("| `status`"))
    assert sorted(re.findall(r"`([a-z_]+)`", row.split("|")[2])) == sorted(API_STATUSES)
    mapping = re.search(
        r"review stages ([^;]+); the API reports ([^.]+)\.", text.replace("\n", " ")
    )
    assert mapping, (
        "docs/src/content/docs/api/languages.md no longer maps the API values to the stages"
    )
    assert (
        re.findall(r"[a-z]+", mapping.group(1).replace(" and ", " ")) == REVIEW_STAGES
    )
    assert "`available`" in mapping.group(2)
