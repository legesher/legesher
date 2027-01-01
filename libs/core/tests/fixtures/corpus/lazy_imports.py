"""Lazy imports and the other names Python 3.15 added (3.15+).

A lazy import keeps a module name as written, as a plain import does
(CORE-2931). Two of the modules below are spelled like a word a pack reads:
``input`` is a builtin, and ``string`` is the Indonesian and Malay word for
``str``.
"""

lazy import json
lazy import input
lazy import string
lazy from collections import OrderedDict

MISSING = sentinel("MISSING")
DEFAULTS = frozendict(retries=3, timeout=30)

try:
    statistics = __lazy_import__("statistics")
except ImportCycleError as error:
    statistics = None


def setting(name, default=MISSING):
    if name in DEFAULTS:
        return DEFAULTS[name]
    if default is MISSING:
        raise KeyError(name)
    return default


def report(values):
    ordered = OrderedDict(sorted(values.items()))
    return json.dumps(ordered)


def title(name):
    return string.capwords(input.clean(name))
