"""`legesher translate --full` from the built wheels, outside the workspace.

Every other test here runs inside the monorepo, where the source tree is on
disk beside the code. Full mode once failed only from an installed wheel: the
style guides that every model prompt is built from were not in it, every model
call failed, and the command still printed `✓ Translated` and wrote the
keyword-only file.

This module builds the four wheels the CLI needs, installs them into a fresh
virtualenv in an empty directory, and runs `--full` against a stand-in
OpenAI-compatible server on localhost. The server answers every request with
one JSON object that maps each name and comment in the source file to
vocalised Arabic, so the assertions do not depend on how prompts are worded.

Marked ``scheduled``: building wheels and a venv costs far too much for the
per-commit run, and installing the third-party dependencies needs the package
index. Run it with ``make test-legesher-scheduled`` before a foundation release.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import threading
import unicodedata
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from legesher_i18n.style_guides import STYLE_GUIDES_DIR, StyleGuideLoader

pytestmark = [
    pytest.mark.scheduled,
    pytest.mark.skipif(sys.platform == "win32", reason="POSIX venv layout"),
]

#: What `legesher` installs from an index, built from this tree. legesher-i18n
#: requires legesher-packs (CORE-3104), so the packs wheel is built here too.
WHEEL_PACKAGES = (
    "legesher-core",
    "legesher-i18n",
    "legesher-runtime",
    "legesher",
    "legesher-packs",
)

SOURCE = """def average(scores):
    # Add up the scores
    total = sum(scores)
    return total / len(scores)


print(average([90, 85, 77]))
"""

NAMES = {
    "average": unicodedata.normalize("NFC", "مُتَوَسِّط"),
    "scores": unicodedata.normalize("NFC", "دَرَجَات"),
    "total": unicodedata.normalize("NFC", "مَجْمُوع"),
}
ANSWERS = {
    **NAMES,
    "Add up the scores": unicodedata.normalize("NFC", "اِجْمَعِ الدَّرَجَات"),
}


def _arabic_naming_rule() -> str:
    """The Arabic style guide's own naming rule, read from the source tree.

    The prompt builder renders it into the identifier prompt, so finding it in
    what the stand-in received shows the installed wheel loaded its guides.
    Read when the test runs, not at import, so a renamed guide key cannot stop
    the per-commit run from collecting.
    """
    naming = StyleGuideLoader(STYLE_GUIDES_DIR).load("ar")["naming"]
    return " ".join(naming["detail"].split())


def _monorepo_root() -> Path | None:
    for parent in Path(__file__).resolve().parents:
        if (parent / "libs" / "legesher").is_dir() and (parent / "uv.lock").is_file():
            return parent
    return None


@pytest.fixture(scope="module")
def legesher_command(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Build the wheels and install them into a fresh venv; return the CLI."""
    root = _monorepo_root()
    if root is None:  # pragma: no cover - only when run from an installed wheel
        pytest.skip("needs the monorepo checkout to build wheels")
    if shutil.which("uv") is None:  # pragma: no cover - uv is the repo's toolchain
        pytest.skip("needs `uv` on PATH to build wheels and create the venv")

    wheelhouse = tmp_path_factory.mktemp("wheelhouse")
    for package in WHEEL_PACKAGES:
        _run(
            [
                "uv",
                "build",
                "--package",
                package,
                "--wheel",
                "--out-dir",
                str(wheelhouse),
            ],
            cwd=root,
        )
    wheels = sorted(str(path) for path in wheelhouse.glob("*.whl"))
    assert len(wheels) == len(WHEEL_PACKAGES), wheels

    venv = tmp_path_factory.mktemp("clean-env") / "venv"
    _run(["uv", "venv", "--python", sys.executable, str(venv)])
    python = venv / "bin" / "python"
    _run(["uv", "pip", "install", "--python", str(python), *wheels])
    return venv / "bin" / "legesher"


def _run(args: list[str], **kwargs) -> None:
    """Run a build or install step; a failure shows the tool's own output."""
    done = subprocess.run(args, capture_output=True, text=True, check=False, **kwargs)
    assert done.returncode == 0, f"{' '.join(args)}\n{done.stdout}\n{done.stderr}"


class _StandIn(BaseHTTPRequestHandler):
    """An OpenAI-compatible chat endpoint that answers from ``ANSWERS``.

    It keeps every prompt it is sent, so a test can check what reached the
    model, not only what came back.
    """

    status = 200
    requests = 0
    url = ""
    prompts: list[str] = []

    def do_POST(self) -> None:  # noqa: N802 - the handler API names it
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
        type(self).requests += 1
        type(self).prompts.append(
            "\n".join(str(m.get("content", "")) for m in body.get("messages", []))
        )
        if self.status != 200:
            self.send_response(self.status)
            self.end_headers()
            self.wfile.write(b"stand-in failure")
            return
        content = json.dumps(ANSWERS, ensure_ascii=False)
        body = json.dumps(
            {
                "choices": [{"message": {"content": content}}],
                "usage": {"prompt_tokens": 1, "completion_tokens": 1},
            }
        ).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        pass


@pytest.fixture
def model_server() -> Iterator[type[_StandIn]]:
    handler = type(
        "Handler", (_StandIn,), {"status": 200, "requests": 0, "prompts": []}
    )
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    handler.url = f"http://127.0.0.1:{server.server_address[1]}/v1"
    try:
        yield handler
    finally:
        server.shutdown()
        server.server_close()


def _translate(legesher: Path, workdir: Path, url: str) -> subprocess.CompletedProcess:
    """Run `--full` the way a user would: from an empty directory, plain env."""
    (workdir / "average.py").write_text(SOURCE, encoding="utf-8")
    env = {"PATH": f"{legesher.parent}:/usr/bin:/bin", "HOME": str(workdir)}
    return subprocess.run(
        [
            str(legesher),
            "translate",
            "average.py",
            "--to",
            "ar",
            "--full",
            "--llm-backend",
            "openai-compat",
            "--llm-base-url",
            url,
            "--llm-model",
            "stand-in",
            "--output",
            "average_ar.py",
        ],
        cwd=workdir,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=300,
        check=False,
    )


def test_full_mode_translates_names_from_the_installed_wheels(
    legesher_command: Path, model_server, tmp_path: Path
) -> None:
    result = _translate(legesher_command, tmp_path, model_server.url)

    # A guide missing from the wheel fails here, and stderr names the file.
    assert result.returncode == 0, result.stderr
    assert "✓ Translated average.py → average_ar.py\n" in result.stdout, result.stderr
    assert model_server.requests > 0

    # The installed wheel built the prompts from its own style guides: the
    # Arabic guide's naming rule reached the model, and no provider fell back
    # to the plain prompt it uses when the guides cannot be loaded.
    assert "style guide" not in result.stderr.lower(), result.stderr
    rule = _arabic_naming_rule()
    assert any(rule in prompt for prompt in model_server.prompts), model_server.prompts[
        :1
    ]

    out = (tmp_path / "average_ar.py").read_text(encoding="utf-8")
    code = "\n".join(
        line for line in out.splitlines() if not line.lstrip().startswith("#")
    )
    for english, arabic in NAMES.items():
        assert arabic in code, (english, out)
        assert english not in code, (english, out)
    assert ANSWERS["Add up the scores"] in out
    assert unicodedata.is_normalized("NFC", out)

    stored = json.loads(
        (tmp_path / ".legesher" / "identifier_map.json").read_text(encoding="utf-8")
    )["identifiers"]
    assert {name: langs["ar"] for name, langs in stored.items()} == NAMES


def test_a_failed_model_call_fails_the_command(
    legesher_command: Path, model_server, tmp_path: Path
) -> None:
    model_server.status = 500
    result = _translate(legesher_command, tmp_path, model_server.url)

    assert result.returncode == 1, result.stdout + result.stderr
    assert "✓" not in result.stdout + result.stderr
    assert "so no translation was written" in result.stderr
    assert "API error 500" in result.stderr
    assert not (tmp_path / "average_ar.py").exists()
    assert not (tmp_path / ".legesher" / "identifier_map.json").exists()


#: Run inside the clean environment: where each registered language's pack is
#: found, and which files one load of it reads.
PACKS_PROBE = r"""
import json, sys
from importlib.metadata import requires
import legesher_packs
from legesher_i18n.language_registry import get_active_language_codes
from legesher_i18n.pack_loader import LanguagePackLoader

loader = LanguagePackLoader()
found = loader._discover_packs()
tier = f"{sys.version_info[0]}.{sys.version_info[1]}"
languages = {}
for code in sorted(get_active_language_codes()):
    entry = {"module_dir": str(found.get(f"python-{code}")), "files": [], "error": None}
    try:
        entry["files"] = loader.load(code, "python", tier).inheritance_chain
    except Exception as error:
        entry["error"] = f"{type(error).__name__}: {error}"
    languages[code] = entry
print(json.dumps({
    "requires": [r for r in requires("legesher-i18n") or [] if r.startswith("legesher-packs")],
    "packs_root": str(legesher_packs.ROOT),
    "languages": languages,
}, ensure_ascii=False))
"""


def test_every_registered_language_loads_from_the_installed_packs_package(
    legesher_command: Path, tmp_path: Path
) -> None:
    """What `pip install legesher` loads: every language, from legesher-packs.

    legesher-i18n requires legesher-packs (CORE-3104), and the loader reads an
    installed legesher-packs before the copy inside the legesher-i18n wheel.
    A pack this interpreter is too old for may refuse to load; it must still
    be found in the package.
    """
    from legesher_i18n.language_registry import get_active_language_codes

    python = legesher_command.parent / "python"
    done = subprocess.run(
        [str(python), "-I", "-c", PACKS_PROBE],
        cwd=tmp_path,
        env={"PATH": f"{python.parent}:/usr/bin:/bin", "HOME": str(tmp_path)},
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=300,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    report = json.loads(done.stdout)
    assert report["requires"], (
        "the installed legesher-i18n does not require legesher-packs"
    )
    assert sorted(report["languages"]) == sorted(get_active_language_codes())
    root = Path(report["packs_root"]).resolve()
    wrong = sorted(
        f"{code}: {path}"
        for code, entry in report["languages"].items()
        for path in [entry["module_dir"], *entry["files"]]
        if not Path(path).resolve().is_relative_to(root)
    )
    assert not wrong, "not read from legesher-packs:\n" + "\n".join(wrong)
    refused = sorted(
        f"{code}: {entry['error']}"
        for code, entry in report["languages"].items()
        if entry["error"]
        and not entry["error"].startswith("UnsupportedInterpreterError")
    )
    assert not refused, "\n".join(refused)
