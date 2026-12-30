"""The pack reference make targets read the released legesher-packs (CORE-3105).

The docs site's pack reference pages describe the ``legesher-packs`` release
pinned in ``docs/scripts/requirements.txt``. ``uv sync`` installs this
checkout's own ``libs/packs`` in ``.venv``, editable and usually at that same
version. A ``uv run`` that reuses ``.venv`` counts the pin as met and hands the
generator the source tree, which it refuses. So the targets run it in an
environment of its own.
"""

from __future__ import annotations

import importlib.util
import os
import re
import shlex
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
GENERATOR = "docs/scripts/generate_pack_reference.py"
TARGETS = ("generate-pack-reference", "check-generated-pack-reference")
WHERE = "import importlib.util as u; print(u.find_spec('legesher_packs').origin)"


def _interpreter(target: str) -> list[str]:
    """The command *target* runs the generator with, up to the script's name."""
    recipe = subprocess.run(
        ["make", "-n", target], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout
    commands = [shlex.split(line) for line in recipe.splitlines() if GENERATOR in line]
    assert len(commands) == 1, f"make {target} runs {GENERATOR} once, not: {recipe}"
    return commands[0][: commands[0].index(GENERATOR)]


@pytest.mark.parametrize("target", TARGETS)
def test_the_target_finds_the_release_and_not_this_checkout(target: str) -> None:
    # What the target must not pick up: the package as `uv sync` installs it.
    here = importlib.util.find_spec("legesher_packs")
    assert here is not None and here.origin is not None, "run this with `uv run pytest`"
    assert ROOT in Path(here.origin).resolve().parents, (
        f"legesher_packs is at {here.origin}, not in this checkout: run this with "
        "`uv run pytest`, whose environment holds the checkout's own copy"
    )

    found = subprocess.run(
        [*_interpreter(target), "-c", WHERE],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=600,
    )
    if found.returncode != 0 and "error sending request" in found.stderr:
        message = f"make {target} installs {GENERATOR}'s requirements from PyPI"
        if os.environ.get("CI"):
            pytest.fail(f"{message}:\n{found.stderr[-2000:]}")
        pytest.skip(message)
    assert found.returncode == 0, found.stderr[-2000:]

    origin = Path(found.stdout.strip()).resolve()
    assert ROOT not in origin.parents, (
        f"make {target} reads legesher-packs from this checkout ({origin}), not the "
        "release docs/scripts/requirements.txt pins"
    )


def test_make_generate_runs_every_generate_target() -> None:
    """``make help`` says it writes all derived files."""
    makefile = (ROOT / "Makefile").read_text(encoding="utf-8")
    targets = re.findall(r"^(generate-[\w-]+):", makefile, re.M)
    prerequisites = re.findall(r"^generate:(.*)$", makefile, re.M)
    assert TARGETS[0] in targets
    assert [sorted(line.split()) for line in prerequisites] == [sorted(targets)]
