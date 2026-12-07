"""Legesher's language packs, one folder per language.

Data only: ``legesher-i18n`` finds this package and loads the files. The
layout under this directory:

* ``python/version-index.yml``: what each Python version added.
* ``python/<code>/legesher_i18n_python_<code>/__init__.py``: the language's
  own release number, beside its tables.
* ``python/<code>/legesher_i18n_python_<code>/packs/<X.Y>.yml``: the tables.
* ``manifest.json``: each language's release number, a checksum for every
  file, the source commit, and the generation record when the build had one.
* ``history/``: the word history, one file per pack, once a release writes it.

The same files are published as the Hugging Face dataset ``DATASET``.
"""

from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

try:
    __version__ = version("legesher-packs")
except PackageNotFoundError:  # imported from a source checkout
    __version__ = "0+unknown"

#: The Hugging Face dataset published from the same pack files.
DATASET = "legesher/language-packs"

#: This package's directory, which holds one folder per target language.
ROOT = Path(__file__).resolve().parent

MANIFEST = ROOT / "manifest.json"
HISTORY_DIR = ROOT / "history"

__all__ = ["DATASET", "HISTORY_DIR", "MANIFEST", "ROOT", "__version__"]
