"""generate_onboarding_pro.py: Pro views for the onboarding examples, from the API.

No test reaches the network: every request goes through a fake opener.
"""

import io
import json
import sys
import urllib.error
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
DOCS = SCRIPTS.parent
ONBOARDING = DOCS / "snippets" / "onboarding"

sys.path.insert(0, str(SCRIPTS))
import generate_onboarding_pro as pro  # noqa: E402
import generate_snippets  # noqa: E402

KEY = "lgsh_test_not_a_real_key_0123456789"
# Test data only: Sinhala with a zero-width joiner, carried byte for byte.
SINHALA_ZWJ = "ශ්‍රී"


class FakeResponse(io.BytesIO):
    def __init__(self, body: dict, status: int = 200):
        super().__init__(json.dumps(body, ensure_ascii=False).encode("utf-8"))
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def _enhanced(source: str, lang: str) -> dict:
    return {
        "translated_source": f"{SINHALA_ZWJ} = {len(source)}\n",
        "source_lang": "en",
        "target_lang": lang,
        "python_version": generate_snippets.runtime_python_version(),
        "pivoted": False,
        "mode_used": "enhanced",
        "mode_fallback": False,
        "fallback_reason": None,
        "metadata": {
            "identifier_glossary": {"count": SINHALA_ZWJ},
            "enhanced_elements": {},
        },
    }


def _opener(responder, seen=None):
    def urlopen(request, timeout=None):
        body = json.loads(request.data.decode("utf-8"))
        if seen is not None:
            seen.append((request, body))
        return responder(body)

    return urlopen


def _snippets_copy(tmp_path: Path) -> Path:
    src = tmp_path / "snippets"
    (src / "onboarding").mkdir(parents=True)
    for path in ONBOARDING.glob("*.py"):
        (src / "onboarding" / path.name).write_text(
            path.read_text(encoding="utf-8"), encoding="utf-8"
        )
    return src


def test_without_a_key_it_stops_before_any_request(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv(pro.KEY_ENV, raising=False)
    seen = []
    code = pro.main(
        [
            "--snippets",
            str(_snippets_copy(tmp_path)),
            "--langs",
            "si",
            "--no-regenerate",
        ],
        urlopen=_opener(
            lambda body: FakeResponse(_enhanced(body["source"], "si")), seen
        ),
    )
    assert code != 0
    assert seen == []
    assert pro.KEY_ENV in capsys.readouterr().err


def test_requests_ask_for_enhanced_mode_with_the_key_from_the_environment(
    tmp_path, monkeypatch
):
    monkeypatch.setenv(pro.KEY_ENV, KEY)
    seen = []
    src = _snippets_copy(tmp_path)
    code = pro.main(
        ["--snippets", str(src), "--langs", "si", "--no-regenerate"],
        urlopen=_opener(
            lambda body: FakeResponse(_enhanced(body["source"], body["target_lang"])),
            seen,
        ),
    )
    assert code == 0
    assert len(seen) == 3
    for request, body in seen:
        assert request.full_url == "https://api.legesher.io/v1/translate"
        assert request.get_header("Authorization") == f"Bearer {KEY}"
        assert body["enhanced"] is True
        assert body["source_lang"] == "en"
        assert body["target_lang"] == "si"
        assert body["python_version"] == generate_snippets.runtime_python_version()
    assert sorted(body["source"] for _, body in seen) == sorted(
        p.read_text(encoding="utf-8") for p in ONBOARDING.glob("*.py")
    )


def test_a_saved_view_is_marked_as_model_output_and_matches_its_source(
    tmp_path, monkeypatch
):
    monkeypatch.setenv(pro.KEY_ENV, KEY)
    src = _snippets_copy(tmp_path)
    pro.main(
        ["--snippets", str(src), "--langs", "si", "--no-regenerate"],
        urlopen=_opener(lambda body: FakeResponse(_enhanced(body["source"], "si"))),
    )
    saved = json.loads(
        (src / "onboarding" / "pro" / "si.json").read_text(encoding="utf-8")
    )
    assert saved["language"] == "si"
    assert saved["mode_used"] == "enhanced"
    assert saved["reviewed"] is False
    assert "model" in saved["_comment"].lower()
    assert sorted(saved["files"]) == sorted(p.stem for p in ONBOARDING.glob("*.py"))
    for slug, entry in saved["files"].items():
        english = (ONBOARDING / f"{slug}.py").read_text(encoding="utf-8")
        assert entry["source_sha256"] == generate_snippets.source_digest(english)
        assert (
            entry["code"].encode("utf-8")
            == f"{SINHALA_ZWJ} = {len(english)}\n".encode()
        )
        assert entry["identifier_glossary"] == {"count": SINHALA_ZWJ}
    assert KEY not in json.dumps(saved)


def test_the_saved_view_passes_the_snippet_generator(tmp_path, monkeypatch):
    monkeypatch.setenv(pro.KEY_ENV, KEY)
    src = _snippets_copy(tmp_path)
    pro.main(
        ["--snippets", str(src), "--langs", "si", "--no-regenerate"],
        urlopen=_opener(lambda body: FakeResponse(_enhanced(body["source"], "si"))),
    )
    out = tmp_path / "out"
    generate_snippets.emit_artifacts(src, out)
    data = json.loads((out / "onboarding" / "loops.json").read_text(encoding="utf-8"))
    assert set(data["pro"]) == {"si"}


@pytest.mark.parametrize("reason", ["not_configured", "model_provider_unavailable"])
def test_a_fallback_result_is_never_saved(tmp_path, monkeypatch, capsys, reason):
    monkeypatch.setenv(pro.KEY_ENV, KEY)
    src = _snippets_copy(tmp_path)

    def fallback(body):
        result = _enhanced(body["source"], "si")
        result.update(
            mode_used="standard",
            mode_fallback=True,
            fallback_reason=reason,
            metadata=None,
        )
        return FakeResponse(result)

    code = pro.main(
        ["--snippets", str(src), "--langs", "si", "--no-regenerate"],
        urlopen=_opener(fallback),
    )
    assert code != 0
    assert not (src / "onboarding" / "pro" / "si.json").exists()
    err = capsys.readouterr().err
    assert reason in err
    assert KEY not in err


def test_one_failed_example_saves_nothing_for_that_language(tmp_path, monkeypatch):
    monkeypatch.setenv(pro.KEY_ENV, KEY)
    src = _snippets_copy(tmp_path)

    def respond(body):
        if body["target_lang"] == "hi" and "fibonacci" in body["source"]:
            result = _enhanced(body["source"], "hi")
            result.update(
                mode_used="standard",
                mode_fallback=True,
                fallback_reason="model_budget_exhausted",
            )
            return FakeResponse(result)
        return FakeResponse(_enhanced(body["source"], body["target_lang"]))

    code = pro.main(
        ["--snippets", str(src), "--langs", "si,hi", "--no-regenerate"],
        urlopen=_opener(respond),
    )
    assert code != 0
    assert (src / "onboarding" / "pro" / "si.json").exists()
    assert not (src / "onboarding" / "pro" / "hi.json").exists()


def test_a_plan_without_enhanced_mode_stops_the_run(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv(pro.KEY_ENV, KEY)
    src = _snippets_copy(tmp_path)

    def refuse(body):
        payload = json.dumps(
            {
                "error": {
                    "code": "tier_required",
                    "message": "Enhanced translation mode requires a paid plan.",
                }
            }
        ).encode("utf-8")
        raise urllib.error.HTTPError(
            "https://api.legesher.io/v1/translate",
            402,
            "Payment Required",
            {},
            io.BytesIO(payload),
        )

    seen = []
    code = pro.main(
        ["--snippets", str(src), "--langs", "si,hi", "--no-regenerate"],
        urlopen=_opener(refuse, seen),
    )
    assert code != 0
    assert len(seen) == 1
    err = capsys.readouterr().err
    assert "tier_required" in err
    assert KEY not in err


def test_english_and_unknown_languages_are_refused(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv(pro.KEY_ENV, KEY)
    seen = []
    code = pro.main(
        [
            "--snippets",
            str(_snippets_copy(tmp_path)),
            "--langs",
            "en,xx",
            "--no-regenerate",
        ],
        urlopen=_opener(
            lambda body: FakeResponse(_enhanced(body["source"], "si")), seen
        ),
    )
    assert code != 0
    assert seen == []
    err = capsys.readouterr().err
    assert "en" in err and "xx" in err


def test_a_result_flagged_as_fallback_is_never_saved_even_if_marked_enhanced(
    tmp_path, monkeypatch
):
    monkeypatch.setenv(pro.KEY_ENV, KEY)
    src = _snippets_copy(tmp_path)

    def flagged(body):
        result = _enhanced(body["source"], "si")
        result.update(mode_fallback=True, fallback_reason="model_budget_exhausted")
        return FakeResponse(result)

    code = pro.main(
        ["--snippets", str(src), "--langs", "si", "--no-regenerate"],
        urlopen=_opener(flagged),
    )
    assert code != 0
    assert not (src / "onboarding" / "pro" / "si.json").exists()


def test_a_result_for_another_python_version_is_never_saved(
    tmp_path, monkeypatch, capsys
):
    """A pack can respell words between versions; Run needs the runtime's spelling."""
    monkeypatch.setenv(pro.KEY_ENV, KEY)
    src = _snippets_copy(tmp_path)

    def other_version(body):
        result = _enhanced(body["source"], "si")
        result.update(python_version="3.12")
        return FakeResponse(result)

    code = pro.main(
        ["--snippets", str(src), "--langs", "si", "--no-regenerate"],
        urlopen=_opener(other_version),
    )
    assert code != 0
    assert not (src / "onboarding" / "pro" / "si.json").exists()
    err = capsys.readouterr().err
    assert "3.12" in err and generate_snippets.runtime_python_version() in err


def test_a_saved_view_records_the_runtime_python_version(tmp_path, monkeypatch):
    monkeypatch.setenv(pro.KEY_ENV, KEY)
    src = _snippets_copy(tmp_path)
    pro.main(
        ["--snippets", str(src), "--langs", "si", "--no-regenerate"],
        urlopen=_opener(lambda body: FakeResponse(_enhanced(body["source"], "si"))),
    )
    saved = json.loads(
        (src / "onboarding" / "pro" / "si.json").read_text(encoding="utf-8")
    )
    assert saved["python_version"] == generate_snippets.runtime_python_version()


@pytest.mark.parametrize(
    "base", ["http://api.legesher.io", "file:///etc", "api.legesher.io"]
)
def test_the_key_is_only_ever_sent_over_https(tmp_path, monkeypatch, capsys, base):
    monkeypatch.setenv(pro.KEY_ENV, KEY)
    seen = []
    code = pro.main(
        [
            "--snippets",
            str(_snippets_copy(tmp_path)),
            "--langs",
            "si",
            "--api-base",
            base,
            "--no-regenerate",
        ],
        urlopen=_opener(
            lambda body: FakeResponse(_enhanced(body["source"], "si")), seen
        ),
    )
    assert code != 0
    assert seen == []
    err = capsys.readouterr().err
    assert "https" in err
    assert KEY not in err
