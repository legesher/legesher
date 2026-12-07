"""Interactive initialization command for Legesher projects.

This module provides the `legesher init` command for setting up Legesher in
a new Python project. It guides users through language selection, Python version
detection, git integration setup, and AI context generation.

Example:
    $ legesher init
    $ legesher init --language es ar zh  # Pre-select languages
    $ legesher init --no-git             # Skip git setup
    $ legesher init --no-ai-context      # Skip AI context generation
"""

import re
import sys
from pathlib import Path
from collections.abc import Sequence

import click
import questionary
import yaml

try:
    import tomllib  # Python 3.11+
except ImportError:
    import tomli as tomllib  # type: ignore[import-not-found]

from legesher_core import AIContextGenerator
from legesher_i18n import LanguagePackLoader, PackNotFoundError
from legesher_i18n.language_registry import LANGUAGE_METADATA

from legesher.pack_version_check import installed_pack_versions
from legesher.config import (
    CONFIG_RELATIVE_PATH,
    LegesherConfig,
    dump_config,
    home_directory,
    home_is_the_repository,
    is_user_config,
    project_root,
    usable_pack_versions,
)


#: The comment at the top of a config file this command writes.
CONFIG_HEADER = """\
# Legesher configuration, written by `legesher init`.
# `language` is the one in use; `languages` records every language chosen.
# `pack_versions` records the release of each language's pack the code is
# written in.
# Documentation: https://docs.legesher.io

"""

# Generate AVAILABLE_LANGUAGES from LANGUAGE_METADATA (single source of truth)
AVAILABLE_LANGUAGES = {
    code: f"{meta['name']} ({meta['native']})"
    for code, meta in LANGUAGE_METADATA.items()
}


@click.command()
@click.option(
    "--language",
    "-l",
    multiple=True,
    type=click.Choice(list(AVAILABLE_LANGUAGES.keys()), case_sensitive=False),
    help="Pre-select languages (can specify multiple times)",
)
@click.option(
    "--python-version",
    "-p",
    type=str,
    help="Python version (auto-detected from pyproject.toml if not provided)",
)
@click.option(
    "--git/--no-git",
    default=None,
    help="Enable/disable git integration (prompts if not specified)",
)
@click.option(
    "--ai-context/--no-ai-context",
    default=None,
    help="Enable/disable AI context generation (prompts if not specified)",
)
@click.option(
    "--force",
    "-f",
    is_flag=True,
    help="Overwrite existing configuration",
)
def init(
    language: tuple[str, ...],
    python_version: str | None,
    git: bool | None,
    ai_context: bool | None,
    force: bool,
) -> None:
    """Initialize Legesher in your Python project.

    This interactive command helps you set up Legesher for multilingual
    Python development. It will:

    \b
    1. Detect your Python version from pyproject.toml
    2. Let you choose which languages to support
    3. Optionally set up the git clean filter and the guard hook
    4. Generate AI assistant context files
    5. Create .legesher/config.yml with your preferences

    Examples:

        \b
        # Interactive setup (recommended)
        $ legesher init

        \b
        # Pre-select Spanish and Arabic, skip prompts
        $ legesher init -l es -l ar --git --ai-context

        \b
        # Force overwrite existing configuration
        $ legesher init --force
    """
    click.echo(click.style("\n🌍 Welcome to Legesher!\n", fg="cyan", bold=True))
    click.echo("Let's set up your project for multilingual Python development.\n")

    # The config belongs at the git repository's root, where `git setup`
    # writes it and git runs the filter; in this directory outside one.
    root = project_root()
    here = Path.cwd().resolve()
    legesher_dir = Path(".legesher") if root == here else root / ".legesher"
    config_path = legesher_dir / CONFIG_RELATIVE_PATH.name

    # ~/.legesher/config.yml is the user-level config, never a project's.
    if root == home_directory() or is_user_config(config_path):
        click.echo(
            click.style(
                "❌ Here .legesher/config.yml is your user-level config,",
                fg="red",
            )
        )
        click.echo("   not a project's.\n")
        click.echo("   Run 'legesher init' inside a project directory, or set a")
        click.echo("   default with: legesher config set --global language <code>")
        sys.exit(1)

    # Check if already initialized
    if config_path.exists() and not force:
        click.echo(
            click.style(
                "❌ Legesher is already initialized in this project.",
                fg="red",
            )
        )
        click.echo(f"   Config found at: {config_path}\n")
        click.echo("   Use --force to overwrite existing configuration.")
        sys.exit(1)

    # A replaced file's recorded releases are kept (CORE-1893), so read them
    # before anything is written; one that cannot be read stops here.
    recorded = _recorded_pack_versions(config_path) if config_path.exists() else {}

    # Step 1: Detect Python version
    detected_version = _detect_python_version(root)
    if python_version:
        py_version = python_version
        click.echo(f"✓ Using Python version: {py_version} (from --python-version flag)")
    elif detected_version:
        py_version = detected_version
        click.echo(f"✓ Detected Python version: {py_version} (from pyproject.toml)")
    else:
        if sys.stdin.isatty():
            py_version = questionary.text(
                "Python version (e.g., 3.13):",
                default="3.13",
            ).ask()
            if not py_version:
                click.echo(click.style("\n❌ Setup cancelled.", fg="red"))
                sys.exit(1)
        else:
            click.echo(
                click.style(
                    "❌ Cannot detect Python version in non-interactive mode.",
                    fg="red",
                )
            )
            click.echo("   Use --python-version / -p to specify it.")
            sys.exit(1)

    click.echo()

    # Step 2: Language selection
    if language:
        # In the order given, each once: the first is the one in use.
        selected_languages = list(dict.fromkeys(language))
        click.echo(f"✓ Using pre-selected languages: {', '.join(selected_languages)}")
    else:
        if sys.stdin.isatty():
            selected_languages = _select_languages()
            if not selected_languages:
                click.echo(click.style("\n❌ Setup cancelled.", fg="red"))
                sys.exit(1)
        else:
            click.echo(
                click.style(
                    "❌ No languages specified in non-interactive mode.",
                    fg="red",
                )
            )
            click.echo("   Use --language / -l to specify languages.")
            sys.exit(1)

    # One language is the one in use; the rest are on record beside it.
    working_language = selected_languages[0]
    if len(selected_languages) > 1:
        if not language and sys.stdin.isatty():
            chosen = _select_working_language(selected_languages)
            if not chosen:
                click.echo(click.style("\n❌ Setup cancelled.", fg="red"))
                sys.exit(1)
            working_language = chosen
        click.echo(f"✓ Working language: {working_language}")
        click.echo("   Change it with: legesher config set language <code>")

    click.echo()

    # Step 3: Git integration
    if git is None:
        if sys.stdin.isatty():
            git_enabled = questionary.confirm(
                "Set up the git clean filter and the guard hook?",
                default=True,
            ).ask()
            if git_enabled is None:
                click.echo(click.style("\n❌ Setup cancelled.", fg="red"))
                sys.exit(1)
        else:
            git_enabled = True
    else:
        git_enabled = git

    if git_enabled:
        click.echo("✓ Git integration will be enabled")
    else:
        click.echo("○ Git integration will be skipped")

    click.echo()

    # Step 4: AI context generation
    if ai_context is None:
        if sys.stdin.isatty():
            ai_enabled = questionary.confirm(
                "Generate AI assistant context files? (helps Claude Code, Copilot, etc.)",
                default=True,
            ).ask()
            if ai_enabled is None:
                click.echo(click.style("\n❌ Setup cancelled.", fg="red"))
                sys.exit(1)
        else:
            ai_enabled = True
    else:
        ai_enabled = ai_context

    if ai_enabled:
        click.echo("✓ AI context generation will be enabled")
    else:
        click.echo("○ AI context generation will be skipped")

    click.echo("\n" + "─" * 60 + "\n")

    # Step 5: Generate files
    click.echo(click.style("📦 Creating Legesher configuration...\n", bold=True))

    # Create .legesher directory structure
    legesher_dir.mkdir(exist_ok=True)
    (legesher_dir / "metadata").mkdir(exist_ok=True)

    # Set up git first: the config records whether the filter was set up,
    # not whether it was asked for.
    git_configured = _setup_git_integration() if git_enabled else False

    # Generate config.yml. A release a replaced file already names is kept:
    # it is what that language's code is written in, and only `legesher
    # migrate` moves it (CORE-1893).
    pack_versions = {
        **installed_pack_versions(selected_languages),
        **recorded,
    }
    _generate_config(
        config_path,
        working_language,
        selected_languages,
        py_version,
        git_configured,
        pack_versions,
    )
    click.echo(f"✓ Created {config_path}")
    if pack_versions:
        recorded = ", ".join(
            f"{code} {release}" for code, release in pack_versions.items()
        )
        click.echo(f"   Language pack releases recorded: {recorded}")
    if root != here:
        click.echo("   (at the git repository's root, where the git filter reads it)")

    # Generate AI context files if enabled
    generated_ai_contexts = []
    if ai_enabled:
        loader = LanguagePackLoader()  # Cache: reuse for all languages
        for lang in selected_languages:
            try:
                pack = loader.load(lang, "python", py_version)

                # Generate AI context
                generator = AIContextGenerator(
                    language_code=lang,
                    python_version=py_version,
                    keywords=pack.keywords,
                    builtins=pack.builtins,
                    exceptions=getattr(pack, "exceptions", {}),
                )

                ai_context_path = legesher_dir / f"AI-CONTEXT-{lang}.md"
                generator.generate(ai_context_path)
                click.echo(f"✓ Generated {ai_context_path}")
                generated_ai_contexts.append(lang)
            except PackNotFoundError:
                click.echo(
                    click.style(
                        f"  ⚠ Language pack '{lang}' not found for Python {py_version}",
                        fg="yellow",
                    )
                )
                click.echo(f"    Available packs may not support Python {py_version}")
            except Exception as e:
                click.echo(
                    click.style(
                        f"  ⚠ Unexpected error generating AI context for {lang}: {e}",
                        fg="yellow",
                    )
                )

    # Success summary
    click.echo("\n" + "─" * 60 + "\n")
    if git_enabled and not git_configured:
        click.echo(
            click.style("✅ Legesher setup complete", fg="green", bold=True)
            + click.style(
                " — git integration skipped (see warnings above).", fg="yellow"
            )
        )
        click.echo("   Set it up later with: legesher git setup\n")
    else:
        click.echo(click.style("✅ Legesher setup complete!\n", fg="green", bold=True))

    click.echo("📁 Created files:")
    click.echo(f"   • {config_path}")
    if generated_ai_contexts:
        for lang in generated_ai_contexts:
            click.echo(f"   • {legesher_dir / f'AI-CONTEXT-{lang}.md'}")
    if git_configured:
        click.echo("   • .gitattributes (updated)")
        click.echo("   • .git/config (updated)")

    click.echo("\n🚀 Next steps:")
    click.echo("   1. Start coding in your language!")
    click.echo("   2. Create a new .py file and write Python code")
    click.echo(f"   3. Use these language keywords: {', '.join(selected_languages)}")
    click.echo("   4. AI assistants will understand your multilingual code\n")

    if generated_ai_contexts:
        click.echo("💡 Tip: Your AI coding assistant (Claude Code, Copilot, etc.)")
        click.echo("   can now understand your multilingual code thanks to the")
        click.echo("   AI-CONTEXT files. They'll suggest code in your language!\n")


def _detect_python_version(root: Path | None = None) -> str | None:
    """Detect Python version from pyproject.toml.

    The one in the working directory, else the one at ``root``, the
    project's root, where the config is written.

    Returns:
        Python version string (e.g., "3.13") or None if not found
    """
    pyproject_path = Path("pyproject.toml")
    if not pyproject_path.exists() and root is not None:
        pyproject_path = root / "pyproject.toml"
    if not pyproject_path.exists():
        return None

    try:
        with open(pyproject_path, "rb") as f:
            data = tomllib.load(f)

        # Try to extract from project.requires-python
        requires_python = data.get("project", {}).get("requires-python", "")
        if requires_python:
            # Parse ">=3.13" or "^3.13" or "~=3.13" etc.
            match = re.search(r"(\d+\.\d+)", requires_python)
            if match:
                return match.group(1)

        # Try to extract from tool.poetry.dependencies.python
        poetry_python = (
            data.get("tool", {})
            .get("poetry", {})
            .get("dependencies", {})
            .get("python", "")
        )
        if poetry_python:
            match = re.search(r"(\d+\.\d+)", poetry_python)
            if match:
                return match.group(1)

    except Exception:
        # Silently fail if pyproject.toml is malformed or missing required fields
        # User will be prompted for version if detection fails
        pass

    return None


def _select_languages() -> list[str]:
    """Interactive language selection with multi-select checkboxes.

    Returns:
        List of selected language codes
    """
    click.echo(click.style("🌐 Language Selection", bold=True))
    click.echo(
        "Select the languages you want to code in (space to select, enter to confirm):\n"
    )

    choices = [
        questionary.Choice(
            title=f"{code}: {name}",
            value=code,
        )
        for code, name in sorted(AVAILABLE_LANGUAGES.items(), key=lambda x: x[1])
    ]

    selected = questionary.checkbox(
        "Languages:",
        choices=choices,
    ).ask()

    if not selected:
        return []

    click.echo()
    click.echo(f"✓ Selected {len(selected)} language(s): {', '.join(selected)}")
    return selected


def _select_working_language(languages: Sequence[str]) -> str | None:
    """Ask which of several selected languages is the one in use.

    Returns:
        The chosen language code, or None if the prompt was cancelled
    """
    return questionary.select(
        "Which one do you write in? (the others stay on record)",
        choices=[
            questionary.Choice(title=f"{code}: {AVAILABLE_LANGUAGES[code]}", value=code)
            for code in languages
        ],
    ).ask()


def _recorded_pack_versions(config_path: Path) -> dict[str, str]:
    """The ``pack_versions`` a config file being replaced names.

    Read on its own, so a file left out for another reason still gives its
    recorded releases. Nothing when the file cannot be read as YAML at all.

    Raises:
        click.ClickException: When the file names releases that cannot be
            read; replacing them with the installed releases would hide a
            project written with other words.
    """
    try:
        raw = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    except (OSError, ValueError, yaml.YAMLError, RecursionError):
        return {}
    if not isinstance(raw, dict) or raw.get("pack_versions") is None:
        return {}
    entries, problem = usable_pack_versions(raw["pack_versions"])
    if problem is not None:
        raise click.ClickException(
            f"{config_path} names pack releases that cannot be read: {problem}. "
            "Fix pack_versions there, or remove it to record the installed "
            "releases, then run legesher init --force again."
        )
    return entries


def _generate_config(
    config_path: Path,
    language: str,
    languages: Sequence[str],
    python_version: str,
    git_enabled: bool,
    pack_versions: dict[str, str] | None = None,
) -> None:
    """Write .legesher/config.yml in the schema every command reads.

    The same keys ``legesher git setup`` writes (``LegesherConfig``), plus
    ``languages``, the record of every language chosen here, and
    ``pack_versions``, the release of each one's pack the project starts on.

    Args:
        config_path: Path to config.yml
        language: The language in use
        languages: Every selected language code, ``language`` among them
        python_version: Python version string
        git_enabled: Whether the git filter was set up
        pack_versions: The installed release of each language's pack
    """
    config = LegesherConfig(
        language=language,
        languages=list(languages),
        pack_versions=pack_versions,
        python_version=python_version,
        git_canonical_language="en",
        git_filter_enabled=git_enabled,
    )
    # LF on every platform, so the file is the same bytes everywhere.
    config_path.write_text(
        CONFIG_HEADER + dump_config(config.file_dict()),
        encoding="utf-8",
        newline="\n",
    )


def _setup_git_integration() -> bool:
    """Set up the clean filter, attributes and guard hook.

    Delegates to the shared helpers behind ``legesher git setup`` so both
    entry points configure identical git integration: the ``legesher-filter``
    clean command, ``filter.legesher.required=false``, the same
    .gitattributes entry (CORE-1344), and the pre-commit hook that runs
    ``legesher guard`` (CORE-1841).

    Returns:
        True if git integration was configured, False if it was skipped
        (not inside a git repository, or the filters could not be set).
    """
    from legesher.cli.git import (
        _configure_git_filters,
        _create_gitattributes,
        _report_hook,
    )

    try:
        repo_root = LegesherConfig._find_repo_root()
    except ValueError as e:
        click.echo(
            click.style(f"  ⚠ Could not set up git integration: {e}", fg="yellow")
        )
        click.echo("    Run 'legesher git setup' from within a git repository.")
        return False

    if home_is_the_repository(repo_root):
        click.echo(
            click.style(
                "  ⚠ Could not set up git integration: this repository is your",
                fg="yellow",
            )
        )
        click.echo("    home directory's, and git runs the filter at its root, where")
        click.echo("    .legesher/config.yml is your user-level config. Run 'git init'")
        click.echo("    here to give the project its own repository, then")
        click.echo("    'legesher git setup'.")
        return False

    if not _configure_git_filters():
        click.echo(click.style("  ⚠ Could not configure git filters", fg="yellow"))
        click.echo("    You can configure them later with: legesher git setup")
        return False
    click.echo("✓ Configured git filters")

    _create_gitattributes(repo_root)
    click.echo("✓ Updated .gitattributes")
    _report_hook(repo_root, install=True)
    return True


__all__ = ["init"]
