"""The data the "Review your language pack" page draws from.

Two files under docs/generated/, written by generate_snippets.py beside its
other artifacts, so ``make generate-docs`` refreshes them and
``make check-generated-docs`` fails when they drift:

* review-templates.json: one entry per review template, from the registry the
  template generator (scripts/generate_reference_docs.py) writes a template for.
  The tag is the template's file name and review folder
  (``legesher_i18n.intake.review_template.review_folder``), a BCP 47 tag that
  can differ from the pack code (``fil`` for ``tl``, ``zh-Hans`` for ``zh``).
  English is left out: it is the source language every pack is read against,
  and its template lists the English words themselves, so there is nothing in
  it to review.
* pack-stages.json: the review stages a pack moves through, in order, from the
  library (``LanguagePackMetadata.review_status`` in
  ``legesher_i18n.schema_validator``).

scripts/tests/test_docs_review_page.py holds both files to their sources.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import get_args

REPO_ROOT = Path(__file__).resolve().parents[2]
for _path in (REPO_ROOT / "libs" / "i18n", REPO_ROOT / "scripts"):
    if str(_path) not in sys.path:
        sys.path.append(str(_path))

from generate_reference_docs import LANGUAGES_JSON, load_languages  # noqa: E402
from legesher_i18n.intake.review_template import review_folder  # noqa: E402
from legesher_i18n.schema_validator import LanguagePackMetadata  # noqa: E402

TEMPLATES_FILE = "review-templates.json"
STAGES_FILE = "pack-stages.json"


def source_language() -> str:
    """The registry code of the language every pack is read against (English)."""
    return json.loads(LANGUAGES_JSON.read_text(encoding="utf-8"))["canonical_language"]


def template_entries() -> list[dict[str, str]]:
    """One entry per review template, sorted by English name.

    The template generator writes one template per registry language; the
    in-your-language repository serves each one as ``reference/<tag>.md``.
    """
    registry = load_languages()
    source = source_language()
    entries = []
    for code in sorted(registry):
        if code == source:
            continue
        info = registry[code]
        tag = review_folder(code, info["bcp47"])
        entries.append(
            {
                "tag": tag,
                "name": info["name"],
                "native": info["native"],
                "dir": "rtl" if info.get("rtl") else "ltr",
                "template": f"reference/{tag}.md",
            }
        )
    return sorted(entries, key=lambda entry: (entry["name"].casefold(), entry["tag"]))


def review_stages() -> list[str]:
    """The review stages in the library's order: experimental, reviewed, official."""
    return list(get_args(LanguagePackMetadata.model_fields["review_status"].annotation))


def _write(path: Path, payload: object) -> None:
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )


def emit_review_page_data(out_dir: Path) -> None:
    """Write review-templates.json and pack-stages.json under *out_dir*."""
    out_dir.mkdir(parents=True, exist_ok=True)
    _write(out_dir / TEMPLATES_FILE, template_entries())
    _write(out_dir / STAGES_FILE, review_stages())
