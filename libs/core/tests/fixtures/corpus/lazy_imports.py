"""Lazy imports and the other names Python 3.15 added (3.15+)."""

lazy import json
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
