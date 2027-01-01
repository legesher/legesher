"""Run one test suite and write how long it took to the CI job summary.

The CI workflow runs each package's tests through this script, so the page
for a run lists every suite with its duration, the number of tests it
collected, and pytest's result line. A suite that grows shows up there
long before it reaches the job's time limit, and a count that drops shows
that tests stopped being collected.

The command's output passes through unchanged and its exit code becomes
this script's exit code, so a step that fails without the script fails the
same way with it. The step ends when the command does: a process the command
started and left running is not waited for beyond a few seconds.

Usage::

    uv run python scripts/timed_suite.py core -- pytest libs/core/tests/ -v

The summary line is appended to the file named by ``GITHUB_STEP_SUMMARY``.
Outside GitHub Actions that variable is unset and the line is only printed.
"""

from __future__ import annotations

import os
import platform
import re
import shutil
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import IO

USAGE = "usage: timed_suite.py NAME -- COMMAND [ARG ...]"
# How long to keep reading output after the command itself has exited.
OUTPUT_GRACE_SECONDS = 5.0

_ANSI = re.compile(rb"\x1b\[[0-9;]*m")
# pytest-xdist: "2 workers [18990 items]" (also "1 worker [1 item]").
_XDIST = re.compile(rb"(\d+) workers? \[(\d+) items?\]")
# One process: "collected 75 items" or "collected 448 items / 20 deselected / 428 selected".
# Without a terminal pytest prints it after "collecting ... " on the same line.
_COLLECTED = re.compile(
    rb"^(?:collecting \.\.\. )?collected (\d+) items?(?: / .*?(\d+) selected)?"
)
# "===== 17203 passed, 906 skipped in 424.83s (0:07:04) =====", the last line pytest prints.
_RESULT = re.compile(rb"^=+ (.+?) in [\d.]+s(?: \([\d:]+\))? =+$")


@dataclass
class PytestFacts:
    """What pytest said about its own run; each field stays ``None`` when it was not printed."""

    collected: int | None = None
    workers: int | None = None
    result: str | None = None

    def read(self, raw_line: bytes) -> None:
        """Take what one line of output says; most lines say nothing."""
        line = _ANSI.sub(b"", raw_line).strip()
        # The count comes from the header, so the first line that gives one
        # wins; the result is the last such line pytest prints.
        if self.collected is None and (match := _XDIST.search(line)):
            self.workers = int(match[1])
            self.collected = int(match[2])
        elif self.collected is None and (match := _COLLECTED.match(line)):
            self.collected = int(match[2] or match[1])
        elif match := _RESULT.match(line):
            self.result = match[1].decode("utf-8", "replace")


def format_duration(seconds: float) -> str:
    """Whole seconds as ``7 min 04 s``, or ``38 s`` under a minute."""
    whole = max(0, round(seconds))
    minutes, rest = divmod(whole, 60)
    return f"{minutes} min {rest:02d} s" if minutes else f"{rest} s"


def describe_runner() -> str:
    """CPU count and model, so a slow run on a slower machine can be told from a suite that grew."""
    count = os.cpu_count() or 0
    model = ""
    cpuinfo = Path("/proc/cpuinfo")
    if cpuinfo.is_file():
        for line in cpuinfo.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.lower().startswith("model name"):
                model = line.partition(":")[2].strip()
                break
    model = model or platform.processor() or platform.machine()
    cpus = f"{count} CPU" + ("" if count == 1 else "s")
    return f"{cpus}, {model}" if model else cpus


def summary_line(
    name: str, seconds: float, facts: PytestFacts, exit_code: int, runner: str
) -> str:
    """One Markdown list item: the suite, its duration, and what pytest reported."""
    head = f"- **{name}**: {format_duration(seconds)}"
    if exit_code != 0:
        head += f", **exit code {exit_code}**"
    parts = [head]
    if facts.collected is not None:
        tests = f"{facts.collected} test" + ("" if facts.collected == 1 else "s")
        if facts.workers is not None:
            tests += f" on {facts.workers} worker" + ("" if facts.workers == 1 else "s")
        parts.append(tests)
    if facts.result:
        parts.append(facts.result)
    parts.append(f"runner: {runner}")
    return "; ".join(parts)


def _copy_output(pipe: IO[bytes], facts: PytestFacts) -> None:
    """Copy the command's output through as it arrives and give ``facts`` each whole line."""
    out: IO[bytes] | None = sys.stdout.buffer
    pending = b""
    while chunk := pipe.read(65536):
        if out is not None:
            try:
                out.write(chunk)
                out.flush()
            except (OSError, ValueError):
                # Nobody reads our output any more. Keep taking the command's,
                # so it is not left blocked on a full pipe.
                out = None
        *lines, pending = (pending + chunk).split(b"\n")
        for line in lines:
            facts.read(line)
    facts.read(pending)


def run(command: list[str], facts: PytestFacts) -> int:
    """Run ``command``, copy its output through byte for byte, and return its exit code."""
    program = shutil.which(command[0])
    if program is None:
        print(f"timed_suite: command not found: {command[0]}", file=sys.stderr)
        return 127
    # Unbuffered, so the copying thread reads the pipe itself and holds no lock.
    child = subprocess.Popen([program, *command[1:]], stdout=subprocess.PIPE, bufsize=0)
    assert child.stdout is not None
    copier = threading.Thread(
        target=_copy_output, args=(child.stdout, facts), daemon=True
    )
    copier.start()
    while True:
        try:
            code = child.wait()
            # The output ends when the command exits, unless a process it
            # started is still running and holds the pipe. The step is over
            # when the command is, so that one gets a few seconds and no more.
            copier.join(OUTPUT_GRACE_SECONDS)
            break
        except KeyboardInterrupt:
            # Ctrl-C in a terminal interrupts the command as well. Keep
            # waiting, so its own report is printed and the summary line is
            # still written.
            continue
    if copier.is_alive():
        print(
            "timed_suite: the command exited, but a process it started still holds "
            "its output; not waiting for it",
            file=sys.stderr,
        )
    else:
        child.stdout.close()
    return code if code >= 0 else 128 - code


def main(argv: list[str]) -> int:
    if len(argv) < 3 or argv[1] != "--":
        print(USAGE, file=sys.stderr)
        return 2
    name, command = argv[0], argv[2:]

    facts = PytestFacts()
    started = time.monotonic()
    exit_code = run(command, facts)
    line = summary_line(
        name, time.monotonic() - started, facts, exit_code, describe_runner()
    )

    print(line, flush=True)
    summary_file = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_file:
        try:
            with open(summary_file, "a", encoding="utf-8", newline="\n") as handle:
                handle.write(line + "\n")
        except OSError as error:
            # The summary is a convenience; the suite's own result stands.
            print(
                f"timed_suite: could not write the job summary: {error}",
                file=sys.stderr,
            )
    return exit_code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
