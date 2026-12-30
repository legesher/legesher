"""``scripts/timed_suite.py`` must never change what a test step reports.

It sits between the CI job and every package's pytest run, so the two things
it must not get wrong are the exit code and the output: a wrapper that
returned ``0`` for a failing suite would turn the whole test job green. The
rest is the summary line it writes for the run's page.

Run with:  uv run pytest scripts/tests -q
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from timed_suite import PytestFacts, format_duration, main, summary_line  # noqa: E402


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
