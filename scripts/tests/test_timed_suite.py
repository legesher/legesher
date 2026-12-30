"""``scripts/timed_suite.py`` must never change what a test step reports.

It sits between the CI job and every package's pytest run, so the two things
it must not get wrong are the exit code and the output: a wrapper that
returned ``0`` for a failing suite would turn the whole test job green. The
rest is the summary line it writes for the run's page.

Run with:  uv run pytest scripts/tests -q
"""

from __future__ import annotations

import os
import re
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "timed_suite.py"
sys.path.insert(0, str(SCRIPT.parent))

import timed_suite  # noqa: E402
from timed_suite import PytestFacts, format_duration, main, summary_line  # noqa: E402

posix_only = pytest.mark.skipif(
    sys.platform == "win32", reason="Windows has no POSIX signals to send"
)


def _child(code: str) -> list[str]:
    """Arguments that run ``code`` in a child Python, through the script's own command lookup."""
    return ["suite", "--", sys.executable, "-c", code]


def _facts(*lines: bytes) -> PytestFacts:
    facts = PytestFacts()
    for line in lines:
        facts.read(line)
    return facts


class TestExitCode:
    @pytest.mark.parametrize("code", [0, 1, 2, 5])
    def test_the_command_exit_code_is_returned(self, code: int, monkeypatch) -> None:
        monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
        assert main(_child(f"import sys; sys.exit({code})")) == code

    def test_a_command_that_does_not_exist_fails(self, monkeypatch, capsys) -> None:
        monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
        assert main(["suite", "--", "no-such-command-anywhere"]) == 127
        assert "no-such-command-anywhere" in capsys.readouterr().err

    @posix_only
    def test_a_command_killed_by_a_signal_fails_with_128_plus_the_signal(
        self, monkeypatch
    ) -> None:
        monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
        killed = "import os, signal; os.kill(os.getpid(), signal.SIGKILL)"
        assert main(_child(killed)) == 128 + signal.SIGKILL

    @pytest.mark.parametrize("code", [0, 3])
    def test_a_summary_file_that_cannot_be_written_leaves_the_exit_code_alone(
        self, code: int, monkeypatch, tmp_path, capsys
    ) -> None:
        # A directory: opening it for writing fails on every platform.
        monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(tmp_path))
        assert main(_child(f"import sys; sys.exit({code})")) == code
        assert "could not write the job summary" in capsys.readouterr().err

    @posix_only
    def test_an_interrupt_waits_for_the_command_and_still_writes_the_summary(
        self, tmp_path
    ) -> None:
        summary = tmp_path / "summary.md"
        command = (
            "import signal, sys, time\n"
            "def stop(*_):\n"
            "    print('=== 1 passed in 0.01s ===', flush=True)\n"
            "    sys.exit(3)\n"
            "signal.signal(signal.SIGINT, stop)\n"
            "print('ready', flush=True)\n"
            "time.sleep(60)\n"
        )
        wrapper = subprocess.Popen(
            [sys.executable, str(SCRIPT), "suite", "--", sys.executable, "-c", command],
            stdout=subprocess.PIPE,
            env={**os.environ, "GITHUB_STEP_SUMMARY": str(summary)},
            # Its own process group, so the interrupt reaches the wrapper and
            # its command, as Ctrl-C in a terminal does, and nothing else.
            start_new_session=True,
        )
        try:
            assert wrapper.stdout is not None
            assert wrapper.stdout.readline() == b"ready\n"
            os.killpg(wrapper.pid, signal.SIGINT)
            wrapper.communicate(timeout=30)
        finally:
            if wrapper.poll() is None:
                os.killpg(wrapper.pid, signal.SIGKILL)
                wrapper.wait()
        assert wrapper.returncode == 3
        line = summary.read_text(encoding="utf-8")
        assert "**exit code 3**" in line
        assert "1 passed" in line

    @pytest.mark.parametrize(
        "argv", [[], ["suite"], ["suite", "--"], ["suite", "pytest", "tests"]]
    )
    def test_a_call_without_a_name_and_a_command_is_a_usage_error(
        self, argv, capsys
    ) -> None:
        assert main(argv) == 2
        assert "usage:" in capsys.readouterr().err


class TestOutput:
    def test_output_passes_through_byte_for_byte(
        self, monkeypatch, capfdbinary
    ) -> None:
        monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
        # Not valid UTF-8 on purpose, and no newline at the end.
        payload = b"\xe0\xa4\x95\xe0\xa5\x8d\xe0\xa4\xb7 first\n\xff\xfe raw\nlast"
        main(_child(f"import sys; sys.stdout.buffer.write({payload!r})"))
        assert capfdbinary.readouterr().out.startswith(payload)

    def test_the_summary_line_is_printed_and_appended_to_the_summary_file(
        self, monkeypatch, tmp_path, capfd
    ) -> None:
        summary = tmp_path / "summary.md"
        summary.write_text("- **earlier**: 1 s\n", encoding="utf-8")
        monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
        main(
            [
                "core",
                "--",
                sys.executable,
                "-c",
                "print('2 workers [18990 items]'); print('===== 17203 passed, 906 skipped in 424.83s (0:07:04) =====')",
            ]
        )
        earlier, line = summary.read_text(encoding="utf-8").splitlines()
        assert earlier == "- **earlier**: 1 s"
        assert line.startswith("- **core**: ")
        assert "18990 tests on 2 workers; 17203 passed, 906 skipped; runner: " in line
        assert line in capfd.readouterr().out

    def test_a_process_the_command_leaves_running_does_not_hold_the_step(
        self, monkeypatch, tmp_path, capfd
    ) -> None:
        summary = tmp_path / "summary.md"
        monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
        monkeypatch.setattr(timed_suite, "OUTPUT_GRACE_SECONDS", 0.5)
        # The command starts a process that inherits its output and outlives it.
        command = (
            "import subprocess, sys; "
            "left = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(120)'], stdout=sys.stdout); "
            "print('left running:', left.pid); "
            "print('=== 1 passed in 0.01s ===')"
        )
        started = time.monotonic()
        code = main(_child(command))
        waited = time.monotonic() - started
        captured = capfd.readouterr()
        left_running = re.search(r"left running: (\d+)", captured.out)
        assert left_running, captured.out
        try:
            os.kill(int(left_running[1]), signal.SIGTERM)
        except OSError:
            pass  # it ended by itself, which only a wait far too long allows

        assert code == 0
        assert waited < 60, (
            f"waited {waited:.0f} s for a process that is not the command"
        )
        assert "still holds its output" in captured.err
        assert "1 passed" in summary.read_text(encoding="utf-8")

    def test_a_failing_command_still_gets_its_summary_line(
        self, monkeypatch, tmp_path
    ) -> None:
        summary = tmp_path / "summary.md"
        monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
        assert (
            main(
                _child(
                    "import sys; print('=== 1 failed, 2 passed in 0.10s ==='); sys.exit(1)"
                )
            )
            == 1
        )
        line = summary.read_text(encoding="utf-8")
        assert "**exit code 1**" in line
        assert "1 failed, 2 passed" in line


class TestPytestFacts:
    def test_parallel_run(self) -> None:
        facts = _facts(b"created: 2/2 workers\n", b"2 workers [18990 items]\n")
        assert (facts.collected, facts.workers) == (18990, 2)

    def test_one_worker_one_item(self) -> None:
        facts = _facts(b"1 worker [1 item]\n")
        assert (facts.collected, facts.workers) == (1, 1)

    @pytest.mark.parametrize(
        "line", [b"collected 75 items\n", b"collecting ... collected 75 items\n"]
    )
    def test_single_process_run(self, line: bytes) -> None:
        facts = _facts(line)
        assert (facts.collected, facts.workers) == (75, None)

    def test_the_count_comes_from_the_header_not_from_later_output(self) -> None:
        facts = _facts(
            b"2 workers [18990 items]\n",
            b"E   assert '3 workers [5 items]' == ''\n",
            b"collected 1 item\n",
        )
        assert (facts.collected, facts.workers) == (18990, 2)

    def test_deselected_tests_are_not_counted(self) -> None:
        facts = _facts(b"collected 448 items / 20 deselected / 428 selected\n")
        assert facts.collected == 428

    @pytest.mark.parametrize(
        ("line", "result"),
        [
            (
                b"========= 17203 passed, 906 skipped, 881 xfailed in 424.83s (0:07:04) ==========\n",
                "17203 passed, 906 skipped, 881 xfailed",
            ),
            (
                b"======================= 52 passed, 23 skipped in 17.88s ========================\n",
                "52 passed, 23 skipped",
            ),
            (
                b"==== 1 failed, 7021 passed, 24 warnings in 2838.41s (0:47:18) ====\r\n",
                "1 failed, 7021 passed, 24 warnings",
            ),
            (
                b"\x1b[32m======= \x1b[32m\x1b[1m3 passed\x1b[0m\x1b[32m in 0.01s\x1b[0m\x1b[32m =======\x1b[0m\n",
                "3 passed",
            ),
        ],
    )
    def test_result_line(self, line: bytes, result: str) -> None:
        assert _facts(line).result == result

    def test_section_headings_are_not_results(self) -> None:
        facts = _facts(
            b"============================= test session starts ==============================\n",
            b"=========================== short test summary info ============================\n",
            b"FAILED tests/test_a.py::test_b - assert 1 in 0.5s ===\n",
        )
        assert facts.result is None


class TestSummaryLine:
    @pytest.mark.parametrize(
        ("seconds", "text"),
        [
            (0, "0 s"),
            (37.78, "38 s"),
            (59.6, "1 min 00 s"),
            (424.83, "7 min 05 s"),
            (2838.41, "47 min 18 s"),
        ],
    )
    def test_duration(self, seconds: float, text: str) -> None:
        assert format_duration(seconds) == text

    def test_a_passing_suite(self) -> None:
        facts = PytestFacts(collected=7087, workers=4, result="6887 passed, 87 skipped")
        assert summary_line("i18n", 708.9, facts, 0, "4 CPUs, Some Processor") == (
            "- **i18n**: 11 min 49 s; 7087 tests on 4 workers; 6887 passed, 87 skipped; runner: 4 CPUs, Some Processor"
        )

    def test_a_command_that_is_not_pytest(self) -> None:
        assert (
            summary_line("audit", 1.2, PytestFacts(), 0, "2 CPUs")
            == "- **audit**: 1 s; runner: 2 CPUs"
        )
