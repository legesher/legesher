"""The review page's language table and stage ladder read data that agrees with its sources.

The docs page "Review your language pack" (``contribute/review-a-language-pack.mdx`` in every
docs language) lists one review template per language in a table and draws the
experimental, reviewed, official ladder. Neither is typed on the page. Both components
read committed files under ``docs/generated/`` that ``docs/scripts/review_page.py`` writes
(``make generate-docs``; ``make check-generated-docs`` diffs them):

* ``review-templates.json``: one entry per review template the template generator
  (``scripts/generate_reference_docs.py``) writes, keyed by the BCP 47 tag that names the
  template, with English (the source language) left out. Held here to the committed
  templates themselves, read through their metadata line, and to the registry.
* ``pack-stages.json``: the library's review stages, in order.

How each docs language names the stages is held by ``test_docs_pack_status_words.py``.

The page also lists the hashtags a reviewer can put in ``Comments``, one table row each. Every
docs language lists the same hashtags in the same order, and they are the ones the review
importer reads: the descriptors (``DESCRIPTORS`` in ``legesher_i18n.intake.review_parser``),
then the hashtags that only give a flag its reason (``FLAG_HASHTAGS``: ``#harmful``). That
module gains both with CORE-3137, so until this branch is rebased onto it the second check
is a strict expected failure on ``ImportError`` alone: any other failure, and a pass, fail
the run. Every page also says which hashtags give a flag its reason, ``#harmful`` among them.

Step 1 of the page shows where a review file goes: the format 2 name,
``reviews/<tag>/<tag>-v<pack-version>-<username>.md``, the same in every docs language. The
library spells that name in ``review_file_name`` (``legesher_i18n.intake.review_template``),
which gains it with CORE-3137; until this branch is rebased onto it, the check against the
library is a strict expected failure on ``AssertionError`` alone.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

from legesher_i18n.intake.review_template import parse_metadata_line

ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT / "docs" / "scripts"))

import review_page  # noqa: E402

GENERATED = ROOT / "docs" / "generated"
DOCS = ROOT / "docs" / "src" / "content" / "docs"
PAGE = Path("contribute") / "review-a-language-pack.mdx"
PACKS_DIR = ROOT / "libs" / "i18n" / "language-packs" / "python"
REGISTRY_PATH = ROOT / "libs" / "i18n" / "legesher_i18n" / "languages.json"
REGISTRY = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
SOURCE = REGISTRY["canonical_language"]
REVIEWABLE = sorted(code for code in REGISTRY["languages"] if code != SOURCE)
LABELS = json.loads(
    (ROOT / "docs" / "src" / "review" / "labels.json").read_text(encoding="utf-8")
)
PAGES = [DOCS / ("" if locale == "en" else locale) / PAGE for locale in sorted(LABELS)]
ENGLISH_PAGE = DOCS / PAGE
# A row of the hashtag table: its first cell is one hashtag in code.
HASHTAG_ROW = re.compile(r"^[ \t]*\|[ \t]*`#([A-Za-z]+)`[ \t]*\|", re.M)


def _committed(name: str) -> object:
    return json.loads((GENERATED / name).read_text(encoding="utf-8"))


TEMPLATES = _committed(review_page.TEMPLATES_FILE)
BY_TAG = {entry["tag"]: entry for entry in TEMPLATES}


def _declared_tags() -> dict[str, str]:
    """``bcp47 -> code`` from the metadata line of every committed template but English's."""
    declared = {}
    for path in sorted(PACKS_DIR.glob("*/REFERENCE.md")):
        metadata = parse_metadata_line(path.read_text(encoding="utf-8"))
        if metadata.code != SOURCE:
            declared[metadata.bcp47] = metadata.code
    return declared


def test_templates_file_is_a_fresh_build() -> None:
    assert TEMPLATES == review_page.template_entries(), (
        "docs/generated/review-templates.json is stale; run make generate-docs"
    )


def test_one_entry_per_committed_template() -> None:
    declared = _declared_tags()
    assert declared, f"no REFERENCE.md templates found under {PACKS_DIR}"
    listed = [entry["tag"] for entry in TEMPLATES]
    duplicated = sorted({tag for tag in listed if listed.count(tag) > 1})
    assert not duplicated, f"review-templates.json lists {duplicated} more than once"
    missing = sorted(set(declared) - set(listed))
    extra = sorted(set(listed) - set(declared))
    assert not missing and not extra, (
        f"review-templates.json and the committed templates disagree: "
        f"templates with no entry {missing}, entries with no template {extra}"
    )


def test_one_entry_per_language_the_generator_writes() -> None:
    written = {REGISTRY["languages"][code]["bcp47"] for code in REVIEWABLE}
    listed = set(BY_TAG)
    assert listed == written, (
        f"missing {sorted(written - listed)}, not in the registry {sorted(listed - written)}"
    )


def test_english_is_left_out() -> None:
    tag = REGISTRY["languages"][SOURCE]["bcp47"]
    assert tag not in BY_TAG, (
        f"review-templates.json lists {tag}, the source language; it has nothing to review"
    )


@pytest.mark.parametrize("code", REVIEWABLE)
def test_entry_carries_the_registry_names_direction_and_path(code: str) -> None:
    info = REGISTRY["languages"][code]
    entry = BY_TAG.get(info["bcp47"])
    assert entry is not None, f"{code}: no entry for its tag {info['bcp47']}"
    assert entry == {
        "tag": info["bcp47"],
        "name": info["name"],
        "native": info["native"],
        "dir": "rtl" if info["rtl"] else "ltr",
        "template": f"reference/{info['bcp47']}.md",
    }, code


def test_stages_file_is_the_library_ladder() -> None:
    assert _committed(review_page.STAGES_FILE) == review_page.review_stages(), (
        "docs/generated/pack-stages.json is stale; run make generate-docs"
    )


def test_every_labelled_docs_language_has_the_page() -> None:
    found = sorted(str(path.relative_to(DOCS)) for path in DOCS.rglob(str(PAGE)))
    assert found == sorted(str(path.relative_to(DOCS)) for path in PAGES)


@pytest.mark.parametrize(
    "page", PAGES, ids=[str(path.relative_to(DOCS)) for path in PAGES]
)
def test_page_draws_the_table_and_ladder_from_the_components(page: Path) -> None:
    text = page.read_text(encoding="utf-8")
    missing = [
        tag
        for tag in ("<ReviewTemplates />", "<PackStageLadder />", "<ReviewFlow>")
        if tag not in text
    ]
    assert not missing, f"{page.relative_to(ROOT)} no longer uses {missing}"
    typed = [entry["template"] for entry in TEMPLATES if entry["template"] in text]
    assert not typed, (
        f"{page.relative_to(ROOT)} types template paths {typed}; the table lists them"
    )


def _page_hashtags(page: Path) -> list[str]:
    """The hashtags in the page's hashtag table, in order, without the ``#``."""
    return HASHTAG_ROW.findall(page.read_text(encoding="utf-8"))


@pytest.mark.parametrize(
    "page", PAGES, ids=[str(path.relative_to(DOCS)) for path in PAGES]
)
def test_page_lists_the_same_hashtags_as_the_english_page(page: Path) -> None:
    english = _page_hashtags(ENGLISH_PAGE)
    assert english, f"{ENGLISH_PAGE.relative_to(ROOT)} has no hashtag table"
    assert len(set(english)) == len(english), f"a hashtag is listed twice: {english}"
    found = _page_hashtags(page)
    assert found == english, (
        f"{page.relative_to(ROOT)} lists {found}, the English page lists {english}"
    )


#: The page's sentence that on a 🔴 row the hashtags describe the word already in
#: the pack, even when `Suggested` has a word (CORE-3137), in each page language.
FLAG_ROW_RULE = {
    "en": (
        "On a 🔴 row, hashtags always describe the word already in the pack, even when "
        "`Suggested` has a word."
    ),
    "es": (
        "En una fila 🔴, los hashtags siempre describen la palabra que ya está en el "
        "paquete, aunque `Suggested` tenga una palabra."
    ),
    "ar": (
        "وفي صف يحمل 🔴، تصف الهاشتاغات دائمًا الكلمة الموجودة في الحزمة، حتى لو كانت في "
        "`Suggested` كلمة."
    ),
}


@pytest.mark.parametrize("locale", sorted(LABELS))
def test_page_says_a_flag_rows_hashtags_describe_the_word_in_the_pack(
    locale: str,
) -> None:
    page = DOCS / ("" if locale == "en" else locale) / PAGE
    text = " ".join(page.read_text(encoding="utf-8").split())
    assert FLAG_ROW_RULE[locale] in text, (
        f"{page.relative_to(ROOT)} does not say that a 🔴 row's hashtags describe "
        "the word already in the pack"
    )


#: The page's sentence naming the hashtags that give a flag its reason, ``#harmful``
#: among them (CORE-3137), in each page language.
FLAG_REASONS = {
    "en": (
        "They also give the flag its reason: `#formal` or `#informal` for the wrong "
        "register, `#transliteration` for a transliteration, `#harmful` for a harmful word."
    ),
    "es": (
        "También dan el motivo de la marca: `#formal` o `#informal` para un registro "
        "equivocado, `#transliteration` para una transliteración, `#harmful` para una "
        "palabra dañina."
    ),
    "ar": (
        "وتحدد الهاشتاغات أيضًا سبب الإبلاغ: `#formal` أو `#informal` لمستوى لغوي غير "
        "مناسب، و`#transliteration` للنقل الصوتي، و`#harmful` لكلمة ضارة."
    ),
}


@pytest.mark.parametrize("locale", sorted(LABELS))
def test_page_says_which_hashtags_give_a_flag_its_reason(locale: str) -> None:
    page = DOCS / ("" if locale == "en" else locale) / PAGE
    text = " ".join(page.read_text(encoding="utf-8").split())
    assert FLAG_REASONS[locale] in text, (
        f"{page.relative_to(ROOT)} does not name the hashtags that give a flag its reason"
    )
    assert "harmful" in _page_hashtags(page), (
        f"{page.relative_to(ROOT)} has no `#harmful` row in its hashtag table"
    )


@pytest.mark.xfail(
    strict=True,
    raises=ImportError,
    reason="CORE-3137: review_parser.DESCRIPTORS and FLAG_HASHTAGS are not on main yet; "
    "remove this mark once the branch is rebased onto it",
)
def test_page_hashtags_are_the_importers_hashtags() -> None:
    from legesher_i18n.intake.review_parser import DESCRIPTORS, FLAG_HASHTAGS

    expected = [*DESCRIPTORS, *FLAG_HASHTAGS]
    found = _page_hashtags(ENGLISH_PAGE)
    assert found == expected, (
        f"{ENGLISH_PAGE.relative_to(ROOT)} lists {found}; the importer reads {expected}"
    )


#: Where a review file goes, as step 1 of the page shows it: the format 2 name
#: (CORE-3137), the same in every docs language.
REVIEW_FILE = "reviews/<tag>/<tag>-v<pack-version>-<username>.md"


@pytest.mark.parametrize(
    "page", PAGES, ids=[str(path.relative_to(DOCS)) for path in PAGES]
)
def test_page_names_the_format_2_review_file(page: Path) -> None:
    text = page.read_text(encoding="utf-8")
    assert f"\u2192 {REVIEW_FILE}" in text, (
        f"{page.relative_to(ROOT)} does not show {REVIEW_FILE} in step 1"
    )
    assert "<tag>-<username>.md" not in text, (
        f"{page.relative_to(ROOT)} still shows the format 1 name"
    )


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="CORE-3137: review_file_name does not write the format 2 name on main yet; "
    "remove this mark once the branch is rebased onto it",
)
def test_page_review_file_is_the_library_name() -> None:
    from legesher_i18n.intake.review_template import review_file_name

    name = review_file_name("<tag>", "<username>", "<pack-version>")
    assert f"reviews/<tag>/{name}" == REVIEW_FILE, (
        f"the library names a review reviews/<tag>/{name}; the page shows {REVIEW_FILE}"
    )
