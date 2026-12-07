"""Configuration management commands for Legesher.

This module provides CLI commands for viewing and modifying Legesher
configuration. Values live in the project config (.legesher/config.yml)
or the user-level config (~/.legesher/config.yml); project values take
precedence when both define a key. The telemetry section is per user:
it is read from the user-level config only and set with --global only.

Commands:
    legesher config list: Display all configuration values
    legesher config get <key>: Get a specific configuration value
    legesher config set <key> <value>: Set a configuration value
    legesher config set --global <key> <value>: Set a user-level value

``pack_versions`` is per project: it names the release of each language's
pack the project's code is written in (``pack_versions.sv = 0.0.5``), so it
is read from the project config only and never set with --global.
"""

import sys
from pathlib import Path

import click
import yaml

from legesher.config import (
    PROJECT_ONLY_SECTIONS,
    USER_ONLY_SECTIONS,
    dump_config,
    find_project_config,
    is_user_config,
    merge_config_data,
    pack_versions_section,
    usable_pack_versions,
    read_config_file,
    user_config_path,
)


def _find_config_path() -> Path:
    """Find the project's .legesher/config.yml, as the runtime does.

    Returns:
        Path to config.yml

    Raises:
        click.ClickException: If no config file found
    """
    config_path = find_project_config()
    if config_path is None:
        raise click.ClickException(
            "No .legesher/config.yml found. Run 'legesher init' first."
        )
    return config_path


def _user_config_path() -> Path:
    """Return the user-level config path (~/.legesher/config.yml)."""
    return user_config_path()


def _load_yaml_mapping(config_path: Path) -> dict:
    """Load a config file, requiring the YAML root to be a mapping.

    An empty file loads as an empty dict.

    Raises:
        click.ClickException: If the YAML root is not a mapping.
    """
    try:
        with open(config_path, encoding="utf-8") as f:
            data = yaml.safe_load(f)
    except (yaml.YAMLError, RecursionError) as e:
        raise click.ClickException(
            f"Config file {config_path} is not valid YAML. Fix or remove the file.\n{e}"
        ) from e
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise click.ClickException(
            f"Config file {config_path} is not a YAML mapping "
            f"(found {type(data).__name__}). Fix or remove the file."
        )
    return data


def _load_config() -> tuple[dict, Path]:
    """Load config file and return data + path."""
    config_path = _find_config_path()
    return _load_yaml_mapping(config_path), config_path


def _load_merged_config() -> tuple[dict, list[Path]]:
    """Load user-level and project config merged (project takes precedence).

    Each file is read by ``read_config_file`` and the two are merged by
    ``merge_config_data``, as ``LegesherConfig.load()`` does, so these
    commands report what the runtime uses: a top-level
    key the project file names replaces the user's (a section whole), a
    file in the shape ``legesher init`` once wrote reports the
    ``language`` and ``git.filter_enabled`` it stands for, and the
    telemetry section is the user's own filled out with the defaults.
    The runtime's built-in defaults for keys neither file names are not
    reported. A file the runtime leaves out is an error here.

    Returns:
        Tuple of (merged data, list of contributing config paths)

    Raises:
        click.ClickException: If neither config file exists
    """
    paths: list[Path] = []

    user_path = _user_config_path()
    user_data = _usable(user_path) if user_path.exists() else None
    if user_data is not None:
        paths.append(user_path)

    project_data = None
    project_path = find_project_config()
    if project_path is not None:
        project_data = _usable(project_path)
        paths.append(project_path)
    elif not paths:
        _find_config_path()  # raises the "run legesher init" error

    return merge_config_data(user_data, project_data), paths


def _usable(config_path: Path) -> dict:
    """A config file as the runtime uses it; an error for one it leaves out.

    Reporting the values of a file the runtime ignores would show settings
    that are not in effect, so ``get`` and ``list`` refuse until it is
    fixed. ``set`` reads the file as written, so it can fix a value that
    fails validation.
    """
    data, problem = read_config_file(config_path)
    if problem is not None:
        raise click.ClickException(
            f"Cannot use {config_path}: {problem}. legesher run and the git "
            "filter leave this file out until it is fixed."
        )
    if data and "pack_versions" in data and not is_user_config(config_path):
        # Report the entries the runtime uses, and say which it does not. A
        # user file's section is never read (``merge_config_data``).
        entries, unused = usable_pack_versions(data["pack_versions"])
        data = {**data, "pack_versions": entries}
        if not entries:
            data.pop("pack_versions")
        if unused is not None:
            click.echo(f"Note: {config_path}: pack_versions: {unused}", err=True)
    return data or {}


_MISSING = object()


def _get_nested(data: dict, dotted_key: str, default=_MISSING):
    """Get a value from a nested dict using dotted key notation.

    Returns _MISSING sentinel if key is not found (to distinguish from None values).
    """
    keys = dotted_key.split(".")
    current = data
    for key in keys:
        if not isinstance(current, dict) or key not in current:
            return default
        current = current[key]
    return current


def _validate_key(dotted_key: str) -> None:
    """Validate a dotted config key.

    Raises:
        click.ClickException: If the key is empty or contains invalid characters.
    """
    if not dotted_key or not dotted_key.strip():
        raise click.ClickException("Key cannot be empty.")
    for part in dotted_key.split("."):
        if not part:
            raise click.ClickException(
                f"Invalid key '{dotted_key}': contains empty segment."
            )


def _set_nested(data: dict, dotted_key: str, value: str) -> None:
    """Set a value in a nested dict using dotted key notation.

    Automatically coerces value strings to appropriate types.
    """
    _validate_key(dotted_key)
    keys = dotted_key.split(".")
    current = data
    for key in keys[:-1]:
        if key not in current or not isinstance(current[key], dict):
            current[key] = {}
        current = current[key]

    # Coerce value to appropriate type
    current[keys[-1]] = _coerce_value(value)


def _coerce_value(value: str):
    """Coerce a string value to its appropriate Python type.

    Only booleans, null/none, and pure integer strings are coerced.
    Float-like strings (e.g., "3.10") are kept as strings to avoid
    corruption of version numbers.
    """
    lower = value.lower()
    if lower == "true":
        return True
    if lower == "false":
        return False
    if lower in ("null", "none"):
        return None
    try:
        return int(value)
    except ValueError:
        pass
    return value


def _pack_version_entry(key: str, value: str) -> str:
    """The release to set for a ``pack_versions.<code>`` key (CORE-1893).

    Checked by ``pack_versions_section``, the rule every reader of the file
    applies, so ``set`` never writes an entry that makes the file unusable.
    A release number stays text through ``_coerce_value``; ``latest`` is not
    one, since a project names the release it is written in.

    Raises:
        click.ClickException: For a key or value the config cannot hold.
    """
    parts = key.split(".")
    if len(parts) != 2:
        raise click.ClickException(
            "Set one language's pack release at a time: "
            "legesher config set pack_versions.<code> <release>, such as "
            "legesher config set pack_versions.sv 0.0.5"
        )
    try:
        pack_versions_section({parts[1]: value})
    except ValueError as e:
        raise click.ClickException(f"{e}.") from e
    return value


def _format_value(data, prefix: str = "") -> list[str]:
    """Flatten a nested dict into dotted key-value lines."""
    lines = []
    if isinstance(data, dict):
        for key, val in data.items():
            full_key = f"{prefix}.{key}" if prefix else key
            lines.extend(_format_value(val, full_key))
    elif isinstance(data, list):
        lines.append(f"{prefix} = {', '.join(str(v) for v in data)}")
    elif isinstance(data, bool):
        lines.append(f"{prefix} = {str(data).lower()}")
    elif data is None:
        lines.append(f"{prefix} = null")
    else:
        lines.append(f"{prefix} = {data}")
    return lines


@click.group(name="config")
def config():
    """View and modify Legesher project configuration.

    Configuration is stored in the project's .legesher/config.yml or
    the user-level ~/.legesher/config.yml and can be viewed or
    modified using these subcommands.

    \b
    Examples:
        $ legesher config list
        $ legesher config get language
        $ legesher config set python_version 3.13
        $ legesher config set --global language es
    """
    pass


@config.command(name="list")
def config_list():
    """Display all configuration values (user-level merged with project)."""
    data, paths = _load_merged_config()
    sources = ", ".join(str(path) for path in paths)
    click.echo(click.style(f"Configuration ({sources}):\n", bold=True))
    for line in _format_value(data):
        click.echo(f"  {line}")


@config.command(name="get")
@click.argument("key")
def config_get(key: str):
    """Get a specific configuration value.

    KEY is a dotted path like 'language' or 'git.filter_enabled'.
    Values are read from the user-level config merged with the project
    config (project takes precedence).
    """
    data, _paths = _load_merged_config()
    value = _get_nested(data, key)
    if value is _MISSING:
        click.echo(click.style(f"Key '{key}' not found.", fg="yellow"))
        sys.exit(1)
    if value is None:
        click.echo("null")
        return
    if isinstance(value, dict):
        for line in _format_value(value, key):
            click.echo(line)
    elif isinstance(value, list):
        click.echo(f"{', '.join(str(v) for v in value)}")
    elif isinstance(value, bool):
        click.echo(str(value).lower())
    else:
        click.echo(value)


@config.command(name="set")
@click.argument("key")
@click.argument("value")
@click.option(
    "--global",
    "use_global",
    is_flag=True,
    help="Set in user-level config (~/.legesher/config.yml)",
)
def config_set(key: str, value: str, use_global: bool):
    """Set a configuration value.

    KEY is a dotted path like 'language' or 'git.filter_enabled'.
    VALUE is the new value (booleans: true/false, numbers auto-detected).
    With --global, the value is written to the user-level config
    (~/.legesher/config.yml) instead of the project config. Telemetry
    keys are per user and need --global.
    """
    _validate_key(key)
    if key.split(".", 1)[0] in USER_ONLY_SECTIONS and not use_global:
        raise click.ClickException(
            f"'{key}' is a per-user setting and is never read from a project "
            f"config. Use: legesher config set --global {key} {value}"
        )
    if key.split(".", 1)[0] in PROJECT_ONLY_SECTIONS:
        if use_global:
            raise click.ClickException(
                f"'{key}' names the release a project's code is written in and "
                f"is never read from the user config. Set it in the project: "
                f"legesher config set {key} {value}"
            )
        value = _pack_version_entry(key, value)
    if use_global:
        config_path = _user_config_path()
        data = _load_yaml_mapping(config_path) if config_path.exists() else {}
        config_path.parent.mkdir(exist_ok=True)
    else:
        data, config_path = _load_config()
        # Writing the file back respells whatever YAML read as another type
        # (an unquoted `no:` key becomes `false:`, a release `1.10` becomes
        # `1.1`), losing what was meant. Only text survives as written, so
        # refuse a section holding anything else, except the entry being
        # set, which this command replaces.
        section = data.get("pack_versions")
        parts = key.split(".")
        setting = parts[1] if len(parts) == 2 and parts[0] == "pack_versions" else None
        if isinstance(section, dict) and any(
            not isinstance(k, str) or (k != setting and not isinstance(v, str))
            for k, v in section.items()
        ):
            unused = usable_pack_versions(section)[1]
            raise click.ClickException(
                f"pack_versions has entries that cannot be read: {unused}. "
                "Fix them first, so none is rewritten."
            )
    _set_nested(data, key, value)
    # LF on every platform, so the file is the same bytes everywhere.
    with open(config_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_config(data))
    click.echo(f"Set {key} = {_coerce_value(value)} in {config_path}")


__all__ = ["config"]
