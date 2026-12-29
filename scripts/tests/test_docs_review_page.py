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

The page lists four steps, and every docs language opens each with the same sentence
(``STEPS``). A reviewer's declarations (the relationship to the language, ``Credit me as`` and
the five ``Required`` statements) are in the pull request description, never in the review
file. So no page names the file sections that held them or a research box, step 3 shows both
ways to sign off, step 4 names the pull request template, its boxes and the privacy notice,
and every item that mentions ``Required`` says the pull request description.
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


#: The four steps every reviewer text lists, as each page words them: the bold
#: sentence that opens each step, in order.
STEPS = {
    "en": [
        "Copy your language's template and save it under the name its checklist gives.",
        "Answer every row.",
        "Open a pull request for that one language, with each commit signed off.",
        "In the pull request description, keep the text and tick the declarations.",
    ],
    "es": [
        "Copia la plantilla de tu idioma y guárdala con el nombre que indica su lista "
        "de comprobación.",
        "Responde a cada fila.",
        "Abre una pull request para ese único idioma, con cada commit firmado.",
        "En la descripción de la pull request, conserva el texto y marca las "
        "declaraciones.",
    ],
    "ar": [
        "انسخ قالب لغتك واحفظه بالاسم الذي تذكره قائمة التحقق فيه.",
        "أجب عن كل صف.",
        "افتح طلب سحب لتلك اللغة وحدها، مع توقيع كل commit.",
        "في وصف طلب السحب، أبقِ النص ثم ضع علامة على التصريحات.",
    ],
}

#: The heading over the steps. Its number is the number of steps.
STEPS_HEADING = {
    "en": "Review in four steps",
    "es": "Revisar en cuatro pasos",
    "ar": "المراجعة في أربع خطوات",
}

#: A step: a top-level numbered item that opens with a bold sentence.
STEP = re.compile(r"^(\d+)\. \*\*(.+?)\*\*", re.M | re.S)

#: A list item inside a step: an indented bullet, up to the next one or a blank line.
BULLET = re.compile(r"^ +- (.+?)(?=\n +- |\n[ \t]*\n|\Z)", re.M | re.S)

#: What a page said while the declarations were in the review file (the two file
#: sections that held them), and the research box format 2 does not have.
RETIRED_DECLARATIONS = re.compile(
    r"About you|Before you submit|`Optional`"
    r"|(?i:research)|(?i:investigaci[oó]n)|أبحاث|بحوث|بحثي|البحث"
)

#: How step 4 names the pull request template, the relationship box and the rule
#: for the two tick-one boxes, in each page language.
DECLARATIONS_STEP = {
    "en": ("pull request template", "relationship to the language", "exactly one"),
    "es": ("plantilla de pull request", "relación con el idioma", "exactamente una"),
    "ar": ("قالب طلب السحب", "علاقتك باللغة", "واحد بالضبط"),
}

#: Where the declarations are, in each page language.
DESCRIPTION = {
    "en": "pull request description",
    "es": "descripción de la pull request",
    "ar": "وصف طلب السحب",
}

PRIVACY_NOTICE = (
    "https://github.com/legesher/in-your-language/blob/main/CONTRIBUTOR_PRIVACY.md"
)


def _page(locale: str) -> Path:
    return DOCS / ("" if locale == "en" else locale) / PAGE


def _flat(text: str) -> str:
    """*text* on one line, so a sentence that wraps still matches."""
    return " ".join(text.split())


def _steps_section(page: Path) -> tuple[str, str]:
    """The heading and body of the section that holds the steps: the one with the tag table."""
    sections = re.split(r"^## ", page.read_text(encoding="utf-8"), flags=re.M)[1:]
    holding = [section for section in sections if "<ReviewTemplates />" in section]
    assert len(holding) == 1, (
        f"{page.relative_to(ROOT)}: expected one section holding <ReviewTemplates />"
    )
    heading, _, body = holding[0].partition("\n")
    return heading.strip(), body


def _steps(page: Path) -> list[tuple[str, str, str]]:
    """``(number, opening sentence, whole step as written)`` for each step, in page order."""
    _, body = _steps_section(page)
    found = list(STEP.finditer(body))
    ends = [match.start() for match in found[1:]] + [len(body)]
    return [
        (match.group(1), _flat(match.group(2)), body[match.start() : end])
        for match, end in zip(found, ends, strict=True)
    ]


def _bullets(step: str) -> list[str]:
    """The list items inside a step, each on one line."""
    return [_flat(bullet) for bullet in BULLET.findall(step)]


def _items(page: Path) -> list[str]:
    """The page cut at every heading, top-level list item and unindented paragraph."""
    items: list[list[str]] = [[]]
    blank = True
    for line in page.read_text(encoding="utf-8").splitlines():
        opens = re.match(r"(?:\d+\. |- |## )", line) or (blank and line[:1].strip())
        if opens:
            items.append([])
        items[-1].append(line)
        blank = not line.strip()
    return [_flat("\n".join(item)) for item in items if item]


@pytest.mark.parametrize("locale", sorted(LABELS))
def test_page_lists_the_four_steps(locale: str) -> None:
    page = _page(locale)
    heading, _ = _steps_section(page)
    assert heading == STEPS_HEADING[locale], (
        f"{page.relative_to(ROOT)}: the steps are under '## {heading}', "
        f"expected '## {STEPS_HEADING[locale]}'"
    )
    steps = _steps(page)
    assert [number for number, _, _ in steps] == [
        str(n) for n in range(1, len(STEPS[locale]) + 1)
    ], f"{page.relative_to(ROOT)} numbers its steps {[n for n, _, _ in steps]}"
    assert [opening for _, opening, _ in steps] == STEPS[locale], (
        f"{page.relative_to(ROOT)} opens its steps with {[o for _, o, _ in steps]}"
    )


@pytest.mark.parametrize(
    "page", PAGES, ids=[str(path.relative_to(DOCS)) for path in PAGES]
)
def test_page_keeps_no_declaration_in_the_review_file(page: Path) -> None:
    found = sorted(set(RETIRED_DECLARATIONS.findall(page.read_text(encoding="utf-8"))))
    assert not found, (
        f"{page.relative_to(ROOT)} still says {found}: the declarations are in the "
        "pull request description, and format 2 has no research box"
    )


@pytest.mark.parametrize("locale", sorted(LABELS))
def test_pull_request_step_shows_both_ways_to_sign_off(locale: str) -> None:
    page = _page(locale)
    steps = _steps(page)
    assert len(steps) == len(STEPS[locale]), (
        f"{page.relative_to(ROOT)}: {len(steps)} steps"
    )
    step = _flat(steps[2][2])
    missing = [said for said in ("github.com", "git commit -s") if said not in step]
    assert not missing, f"{page.relative_to(ROOT)}: step 3 does not mention {missing}"


@pytest.mark.parametrize("locale", sorted(LABELS))
def test_declarations_step_names_the_template_and_its_boxes(locale: str) -> None:
    page = _page(locale)
    steps = _steps(page)
    assert len(steps) == len(STEPS[locale]), (
        f"{page.relative_to(ROOT)}: {len(steps)} steps"
    )
    step = steps[3][2]
    template, relationship, exactly_one = DECLARATIONS_STEP[locale]
    missing = [
        said for said in (DESCRIPTION[locale], template) if said not in _flat(step)
    ]
    assert not missing, f"{page.relative_to(ROOT)}: step 4 does not mention {missing}"
    # One list item per box, in the template's order: what it opens with or
    # names, and what it has to say.
    boxes = [
        ("the relationship", relationship, False, exactly_one),
        ("`Credit me as`", "`Credit me as`", True, exactly_one),
        ("`Required`", "`Required`", True, PRIVACY_NOTICE),
    ]
    bullets = _bullets(step)
    assert len(bullets) == len(boxes), (
        f"{page.relative_to(ROOT)}: step 4 lists {len(bullets)} boxes, expected "
        f"{[name for name, _, _, _ in boxes]}: {[bullet[:40] for bullet in bullets]}"
    )
    for bullet, (name, names, opens, says) in zip(bullets, boxes, strict=True):
        named = bullet.startswith(names) if opens else names in bullet
        assert named, (
            f"{page.relative_to(ROOT)}: step 4's item for {name} reads '{bullet[:60]}'"
        )
        assert says in bullet, (
            f"{page.relative_to(ROOT)}: step 4's item for {name} does not say '{says}'"
        )


@pytest.mark.parametrize("locale", sorted(LABELS))
def test_page_puts_the_required_boxes_in_the_pull_request_description(
    locale: str,
) -> None:
    page = _page(locale)
    naming = [item for item in _items(page) if "`Required`" in item]
    assert len(naming) >= 2, (
        f"{page.relative_to(ROOT)} names `Required` in {len(naming)} places; the "
        "declarations step and the review check step both name it"
    )
    elsewhere = [item[:80] for item in naming if DESCRIPTION[locale] not in item]
    assert not elsewhere, (
        f"{page.relative_to(ROOT)} names `Required` without '{DESCRIPTION[locale]}' "
        f"in: {elsewhere}"
    )
