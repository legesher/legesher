"""Write the onboarding playground's Pro views with the Legesher Bridge API.

The onboarding page's playground has a Community and a Pro view of its three
examples (docs/snippets/onboarding/*.py). Community is generated offline from
the language packs (generate_snippets.py). Pro is what enhanced mode returns:
the pack's words plus names, comments, docstrings and strings written by
Legesher's model. This script asks the API for that once per example and
language and saves the result as model output, not reviewed by a native
speaker, in docs/snippets/onboarding/pro/<lang>.json. It then reruns the
snippet generator so docs/generated/ carries the new views. The playground
offers Pro only for a language that has a saved view.

Usage, from the repository root (the key needs a plan that includes enhanced
mode):

    LEGESHER_API_KEY=... uv run python docs/scripts/generate_onboarding_pro.py
    LEGESHER_API_KEY=... uv run python docs/scripts/generate_onboarding_pro.py --langs si,es

A language is saved only when all three examples came back from the model
pass. A result the API served in standard mode instead (`mode_fallback`) is
never saved. The key is read from the environment and is never printed or
written to a file.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))

import generate_snippets  # noqa: E402

KEY_ENV = "LEGESHER_API_KEY"
API_BASE = "https://api.legesher.io"
TIMEOUT_S = 120
MAX_RATE_LIMIT_RETRIES = 5

COMMENT = (
    "Model output: written by Legesher's model through the Legesher Bridge API in enhanced mode. "
    "Not reviewed by a native speaker. Regenerate with docs/scripts/generate_onboarding_pro.py; "
    "do not edit by hand."
)


class StopRun(Exception):
    """A failure that ends the whole run (for example, the plan lacks enhanced mode)."""


class SkipLanguage(Exception):
    """A failure that leaves one language without a saved view."""


def _error_code(exc: urllib.error.HTTPError) -> str:
    try:
        return json.loads(exc.read().decode("utf-8"))["error"]["code"]
    except Exception:  # noqa: BLE001 - any unreadable body is reported by status alone
        return f"HTTP {exc.code}"


def translate_enhanced(
    source: str, lang: str, key: str, api_base: str, urlopen: Callable
) -> dict:
    body = json.dumps(
        {
            "source": source,
            "source_lang": "en",
            "target_lang": lang,
            "enhanced": True,
            # The pack version the playground runs, so Pro spells every pack
            # word the way the in-browser engine reads it (see
            # generate_snippets.runtime_python_version).
            "python_version": generate_snippets.runtime_python_version(),
        }
    ).encode("utf-8")
    for attempt in range(MAX_RATE_LIMIT_RETRIES + 1):
        request = urllib.request.Request(
            f"{api_base}/v1/translate",
            data=body,
            method="POST",
            headers={
                "Authorization": f"Bearer {key}",
                "Content-Type": "application/json",
            },
        )
        try:
            with urlopen(request, timeout=TIMEOUT_S) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            code = _error_code(exc)
            if (
                exc.code == 429
                and code == "rate_limited"
                and attempt < MAX_RATE_LIMIT_RETRIES
            ):
                retry_after = exc.headers.get("Retry-After") if exc.headers else None
                time.sleep(float(retry_after) if retry_after else 2**attempt)
                continue
            if exc.code in (401, 402, 429):
                raise StopRun(f"the API answered {exc.code} {code}") from None
            raise SkipLanguage(f"the API answered {exc.code} {code}") from None
        except urllib.error.URLError as exc:
            raise StopRun(f"the API could not be reached ({exc.reason})") from None
    raise StopRun("the API kept answering 429 rate_limited")


def views_for_language(
    lang: str, sources: dict[str, str], key: str, api_base: str, urlopen: Callable
) -> dict:
    runtime_version = generate_snippets.runtime_python_version()
    files = {}
    for slug, source in sources.items():
        result = translate_enhanced(source, lang, key, api_base, urlopen)
        if result.get("mode_used") != "enhanced" or result.get("mode_fallback"):
            reason = result.get("fallback_reason") or "the model pass did not run"
            raise SkipLanguage(f"{slug}: served in standard mode ({reason})")
        # A pack can respell a word between Python versions, and the playground
        # runs the runtime's version: any other spelling fails on Run.
        if result.get("python_version") != runtime_version:
            raise SkipLanguage(
                f"{slug}: translated for Python {result.get('python_version')}, "
                f"not {runtime_version}, the version the playground runs"
            )
        metadata = result.get("metadata") or {}
        files[slug] = {
            "source_sha256": generate_snippets.source_digest(source),
            "code": result["translated_source"],
            "identifier_glossary": metadata.get("identifier_glossary") or {},
        }
    return {
        "_comment": COMMENT,
        "language": lang,
        "mode_used": "enhanced",
        "reviewed": False,
        "python_version": runtime_version,
        "files": files,
    }


def main(
    argv: list[str] | None = None, urlopen: Callable = urllib.request.urlopen
) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--snippets", type=Path, default=SCRIPTS.parent / "snippets")
    parser.add_argument("--out", type=Path, default=SCRIPTS.parent / "generated")
    parser.add_argument(
        "--langs",
        default=None,
        help="comma-separated language codes (default: every shipped pack except English)",
    )
    parser.add_argument("--api-base", default=API_BASE)
    parser.add_argument(
        "--no-regenerate",
        action="store_true",
        help="save the views without rerunning generate_snippets.py",
    )
    args = parser.parse_args(argv)

    # urllib keeps the Authorization header across redirects, so the key is
    # only ever sent to an https address.
    if not args.api_base.startswith("https://"):
        print(
            "error: --api-base must be an https:// address; the key is never sent otherwise.",
            file=sys.stderr,
        )
        return 2

    active = set(generate_snippets.get_active_language_codes())
    langs = (
        [code.strip() for code in args.langs.split(",") if code.strip()]
        if args.langs
        else sorted(active - {"en"})
    )
    refused = [code for code in langs if code == "en" or code not in active]
    if refused:
        print(
            f"error: no Pro view is made for {', '.join(refused)}: English has none, and the "
            "others are not shipped packs.",
            file=sys.stderr,
        )
        return 2

    key = os.environ.get(KEY_ENV, "").strip()
    if not key:
        print(
            f"error: set {KEY_ENV} to a Legesher Bridge API key whose plan includes enhanced mode.",
            file=sys.stderr,
        )
        return 2

    src_dir = args.snippets / generate_snippets.ONBOARDING_DIR
    sources = {
        p.stem: p.read_text(encoding="utf-8") for p in sorted(src_dir.glob("*.py"))
    }
    pro_dir = src_dir / "pro"

    failed: list[str] = []
    saved: list[str] = []
    for lang in langs:
        try:
            payload = views_for_language(lang, sources, key, args.api_base, urlopen)
        except SkipLanguage as exc:
            print(f"skipped {lang}: {exc}", file=sys.stderr)
            failed.append(lang)
            continue
        except StopRun as exc:
            print(f"error: stopped at {lang}: {exc}", file=sys.stderr)
            failed.append(lang)
            break
        pro_dir.mkdir(parents=True, exist_ok=True)
        (pro_dir / f"{lang}.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
        )
        saved.append(lang)
        print(f"saved {lang}")

    if saved and not args.no_regenerate:
        # The same call `make generate-docs` makes, stories included.
        stories = args.snippets.parent / "stories"
        generate_snippets.emit_artifacts(
            args.snippets, args.out, stories_dir=stories if stories.is_dir() else None
        )
        print(f"regenerated {args.out}")
    print(f"{len(saved)} saved, {len(failed)} not saved")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
