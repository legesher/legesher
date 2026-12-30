"""The legesher-packs release run's decisions and refusals (CORE-3102).

``scripts/release_packs.py`` decides what a run of ``release-packs.yml``
publishes and refuses what may not go out. The tests drive it with a stand-in
for the package index and the Hub, and with the real pack tree: languages and
release numbers come from the tree, never from a list written here. The
workflow tests at the end read ``release-packs.yml`` itself, so the order of
its jobs, its approvals and the push's two keys cannot drift from what the
script assumes.
"""

from __future__ import annotations

import hashlib
import importlib.util
import io
import json
import re
import shutil
import subprocess
import sys
import tarfile
import unicodedata
import zipfile
from pathlib import Path
from typing import Any

import pytest
import yaml

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts" / "release_packs.py"
WORKFLOW = REPO / ".github" / "workflows" / "release-packs.yml"


def _load() -> Any:
    spec = importlib.util.spec_from_file_location("release_packs", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules["release_packs"] = module
    spec.loader.exec_module(module)
    return module


rp = _load()
HOOK = rp.build_hook()
NUMBERS = rp.release_numbers(rp.PACK_TREE)
ALL_NUMBERS = rp.all_release_numbers(rp.PACK_TREE)
LABELLED = rp.labelled_numbers(rp.PACK_TREE)
#: The legesher-i18n wheels the script names by checksum, read before any
#: test replaces them.
NAMED_WHEELS = dict(rp.I18N_WHEELS)
SHA = "a" * 40
OTHER = "b" * 40


def _combining_language() -> str:
    """A language whose 3.10 keywords carry a combining mark, from its own table."""
    for code in NUMBERS:
        tier = (
            rp.PACK_TREE
            / rp.TARGET
            / code
            / f"legesher_i18n_{rp.TARGET}_{code}"
            / "packs"
            / "3.10.yml"
        )
        words = (yaml.safe_load(tier.read_text(encoding="utf-8")) or {}).get(
            "keywords"
        ) or {}
        if any(
            unicodedata.category(ch) in ("Mn", "Mc")
            for w in words.values()
            for ch in str(w)
        ):
            return code
    raise AssertionError("no pack has a keyword with a combining mark")


MARKED = _combining_language()


# -- a stand-in for the indexes and the Hub ---------------------------------


class FakeNet(rp.Net):
    """Answers from a dict of URL to body; anything else is a 404."""

    def __init__(self, bodies: dict[str, bytes] | None = None) -> None:
        self.bodies = dict(bodies or {})
        self.asked: list[str] = []

    def get(self, url: str) -> bytes | None:
        self.asked.append(url)
        return self.bodies.get(url)

    def put_json(self, url: str, value: Any) -> None:
        self.bodies[url] = json.dumps(value).encode()

    def put_release(
        self,
        index: str,
        name: str,
        version: str,
        wheel: bytes | None = None,
        latest: bool = False,
    ) -> None:
        base = rp.INDEXES[index].base
        filename = f"{name.replace('-', '_')}-{version}-py3-none-any.whl"
        url = f"https://files.example/{index}/{filename}"
        release = {
            "info": {"version": version},
            "urls": [
                {
                    "packagetype": "bdist_wheel",
                    "filename": filename,
                    "url": url,
                    "digests": {"sha256": hashlib.sha256(wheel or b"").hexdigest()},
                }
            ],
        }
        self.put_json(f"{base}/pypi/{name}/{version}/json", release)
        if latest:
            self.put_json(f"{base}/pypi/{name}/json", release)
        if wheel is not None:
            self.bodies[url] = wheel

    def put_hub(self, revision: str, manifest: dict) -> None:
        self.put_json(
            f"{rp.HUB}/datasets/{rp.DATASET_REPO}/resolve/{revision}/manifest.json",
            manifest,
        )

    def put_hub_tags(self, tags: dict[str, str]) -> None:
        self.put_json(
            f"{rp.HUB}/api/datasets/{rp.DATASET_REPO}/refs",
            {"tags": [{"name": n, "targetCommit": c} for n, c in tags.items()]},
        )


def _wheel(files: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    return buffer.getvalue()


def _bundled_i18n_wheel() -> bytes:
    """A legesher-i18n wheel whose bundled packs are this tree's."""
    files = {}
    for rel, path in HOOK.collect_pack_files(rp.PACK_TREE).items():
        files[f"{rp.I18N_BUNDLED}{rel}"] = path.read_bytes()
    files["legesher_i18n/__init__.py"] = b""
    return _wheel(files)


# -- the plan ---------------------------------------------------------------


@pytest.fixture
def tree(monkeypatch: pytest.MonkeyPatch):
    """The plan's view of git and the tree, set per test."""
    state: dict[str, Any] = {
        "version": "0.1.0",
        "dataset": "0.6.0",
        "tags": {},  # tag -> commit
        "changed_since": [],
        "migration": "expected_failure",
    }
    monkeypatch.setattr(
        rp, "git", lambda *a, **k: SHA if a[:2] == ("rev-parse", "HEAD") else ""
    )
    monkeypatch.setattr(rp, "package_version", lambda *a: state["version"])
    monkeypatch.setattr(rp, "dataset_version", lambda: state["dataset"])
    monkeypatch.setattr(rp, "dataset_tag", lambda v: f"language-packs-v{v}")
    monkeypatch.setattr(rp, "tag_commit", lambda t: state["tags"].get(t))
    monkeypatch.setattr(
        rp,
        "released_versions",
        lambda sha: [
            t[len(rp.TAG_PREFIX) :]
            for t in state["tags"]
            if t.startswith(rp.TAG_PREFIX)
        ],
    )
    monkeypatch.setattr(
        rp, "pack_files_changed_since", lambda tag, sha: state["changed_since"]
    )
    monkeypatch.setattr(rp, "migration_state", lambda *a: state["migration"])
    return state


@pytest.fixture
def net(monkeypatch: pytest.MonkeyPatch) -> FakeNet:
    """PyPI with one legesher-i18n, and the Hub at the dataset's last release.

    The wheels the script names are real files the stand-in cannot serve, so
    the script names none here; the tests of those names set them back.
    """
    monkeypatch.setattr(rp, "I18N_WHEELS", {})
    fake = FakeNet()
    fake.put_release(
        "pypi", rp.I18N_PACKAGE, "9.9.9", _bundled_i18n_wheel(), latest=True
    )
    fake.put_hub("main", {"version": "0.5.0"})
    return fake


def test_the_first_release_publishes_both_and_compares_with_legesher_i18n(
    tree, net, tmp_path
):
    plan = rp.plan("pypi", "main", SHA, tmp_path, net)
    assert (plan.publish_package, plan.push_dataset) == (True, True)
    assert (plan.tag_package, plan.tag_dataset) == (True, True)
    assert plan.previous is None
    assert (
        plan.baseline["kind"] == rp.I18N_PACKAGE and plan.baseline["version"] == "9.9.9"
    )
    bundled = Path(plan.baseline["dir"])
    assert rp.release_numbers(bundled) == NUMBERS
    assert json.loads((tmp_path / "plan.json").read_text())["version"] == "0.1.0"


# -- the first release's history starts from what legesher-i18n bundled -------


def _i18n_on_pypi(net: FakeNet, wheels: dict[str, bytes], also: tuple[str, ...]) -> str:
    """Put ``wheels`` on PyPI as legesher-i18n releases; the newest is the latest.

    ``also`` names versions the project lists and nothing here may fetch.
    """
    base = rp.INDEXES["pypi"].base
    for version, wheel in wheels.items():
        net.put_release("pypi", rp.I18N_PACKAGE, version, wheel)
    latest = max(wheels, key=rp.release_order)
    project = json.loads(net.bodies[f"{base}/pypi/{rp.I18N_PACKAGE}/{latest}/json"])
    project["releases"] = dict.fromkeys([*wheels, *also], [])
    net.put_json(f"{base}/pypi/{rp.I18N_PACKAGE}/json", project)
    return latest


def _around_the_first() -> tuple[str, str, str]:
    """``PACK_VERSIONS_SINCE``, a release after it, and a newer minor."""
    first = rp.PACK_VERSIONS_SINCE
    x, y, z = (int(part) for part in first.split("."))
    return first, f"{x}.{y}.{z + 1}", f"{x}.{y + 1}.0"


def test_the_first_release_starts_its_history_from_every_legesher_i18n_that_recorded_releases(
    tree, net, tmp_path, monkeypatch
):
    wheel = _bundled_i18n_wheel()
    first = rp.PACK_VERSIONS_SINCE
    x, y, z = (int(part) for part in first.split("."))
    before, later, newest = f"{x}.{y - 1}.9", f"{x}.{y}.{z + 1}", f"{x}.{y + 1}.0"
    development = f"{x}.{y + 2}.0.dev1"
    # One of them is a wheel the script names by its own checksum.
    monkeypatch.setattr(rp, "I18N_WHEELS", {later: hashlib.sha256(wheel).hexdigest()})
    latest = _i18n_on_pypi(
        net, dict.fromkeys([first, later, newest], wheel), also=(before, development)
    )
    plan = rp.plan("pypi", "main", SHA, tmp_path, net)
    assert plan.baseline["version"] == latest == newest
    assert [seed["version"] for seed in plan.history_seeds] == [first, later]
    for seed in plan.history_seeds:
        assert rp.release_numbers(Path(seed["dir"])) == NUMBERS
    base = rp.INDEXES["pypi"].base
    for version in (before, development):
        assert f"{base}/pypi/{rp.I18N_PACKAGE}/{version}/json" not in net.asked
    reread = rp.Plan.read(tmp_path)
    assert reread.history_seeds == plan.history_seeds


def test_a_rehearsal_starts_its_history_the_same_way(tree, net, tmp_path, monkeypatch):
    monkeypatch.setattr(rp, "I18N_WHEELS", {})
    tree["version"] = "0.1.0.dev1"
    wheel = _bundled_i18n_wheel()
    first = rp.PACK_VERSIONS_SINCE
    _i18n_on_pypi(net, {first: wheel, "9.9.9": wheel}, also=())
    plan = rp.plan("testpypi", "rehearsal/one", SHA, tmp_path, net)
    assert [seed["version"] for seed in plan.history_seeds] == [first]


def test_a_release_after_the_first_fetches_no_legesher_i18n(tree, net, tmp_path):
    tree["version"] = "0.2.0"
    tree["tags"]["legesher-packs-v0.1.0"] = OTHER
    net.put_release(
        "pypi", rp.PACKAGE, "0.1.0", _wheel({"legesher_packs/manifest.json": b"{}"})
    )
    _i18n_on_pypi(
        net, dict.fromkeys([rp.PACK_VERSIONS_SINCE, "9.9.9"], b"never read"), also=()
    )
    plan = rp.plan("pypi", "main", SHA, tmp_path, net)
    assert plan.history_seeds == []
    assert not [url for url in net.asked if rp.I18N_PACKAGE in url]


def test_a_named_wheel_with_other_bytes_is_refused_whatever_the_index_says(
    tree, net, tmp_path, monkeypatch
):
    wheel = _bundled_i18n_wheel()
    first = rp.PACK_VERSIONS_SINCE
    monkeypatch.setattr(
        rp, "I18N_WHEELS", {first: hashlib.sha256(b"the wheel released").hexdigest()}
    )
    # The index states the checksum of the bytes it serves, so only the name
    # in the script can tell.
    _i18n_on_pypi(net, {first: wheel, "9.9.9": wheel}, also=())
    with pytest.raises(
        rp.ReleaseRefused,
        match=rf"{rp.I18N_PACKAGE} {re.escape(first)} on PyPI is not the wheel",
    ):
        rp.plan("pypi", "main", SHA, tmp_path, net)


def test_the_script_names_the_wheels_that_first_recorded_pack_releases():
    assert rp.PACK_VERSIONS_SINCE in rp.I18N_WHEELS
    for version, checksum in rp.I18N_WHEELS.items():
        assert rp.Version.parse(version) >= rp.Version.parse(rp.PACK_VERSIONS_SINCE)
        assert re.fullmatch(r"[0-9a-f]{64}", checksum), version


def test_an_index_page_that_lists_no_releases_is_refused(
    tree, net, tmp_path, monkeypatch
):
    """The named wheels are a floor. A project page without its releases
    (the key is deprecated in PyPI's JSON) is not read as none to start from."""
    monkeypatch.setattr(rp, "I18N_WHEELS", NAMED_WHEELS)
    project = json.loads(
        net.bodies[f"{rp.INDEXES['pypi'].base}/pypi/{rp.I18N_PACKAGE}/json"]
    )
    assert "releases" not in project
    named = ", ".join(sorted(NAMED_WHEELS, key=rp.release_order))
    with pytest.raises(
        rp.ReleaseRefused,
        match=rf"PyPI does not list {rp.I18N_PACKAGE} {re.escape(named)},",
    ):
        rp.plan("pypi", "main", SHA, tmp_path, net)


def test_a_listing_without_a_named_release_is_refused(tree, net, tmp_path, monkeypatch):
    wheel = _bundled_i18n_wheel()
    first, later, newest = _around_the_first()
    checksum = hashlib.sha256(wheel).hexdigest()
    monkeypatch.setattr(rp, "I18N_WHEELS", {first: checksum, later: checksum})
    _i18n_on_pypi(net, {first: wheel, newest: wheel}, also=())
    with pytest.raises(
        rp.ReleaseRefused,
        match=rf"PyPI does not list {rp.I18N_PACKAGE} {re.escape(later)},",
    ):
        rp.plan("pypi", "main", SHA, tmp_path, net)


def test_a_named_release_that_is_the_baseline_needs_no_listing(
    tree, net, tmp_path, monkeypatch
):
    wheel = _bundled_i18n_wheel()
    first, _, newest = _around_the_first()
    checksum = hashlib.sha256(wheel).hexdigest()
    monkeypatch.setattr(rp, "I18N_WHEELS", {first: checksum, newest: checksum})
    _i18n_on_pypi(net, {first: wheel, newest: wheel}, also=())
    base = rp.INDEXES["pypi"].base
    project = json.loads(net.bodies[f"{base}/pypi/{rp.I18N_PACKAGE}/json"])
    del project["releases"][newest]
    net.put_json(f"{base}/pypi/{rp.I18N_PACKAGE}/json", project)
    plan = rp.plan("pypi", "main", SHA, tmp_path, net)
    assert plan.baseline["version"] == newest
    assert [seed["version"] for seed in plan.history_seeds] == [first]


def test_a_release_the_index_lists_and_does_not_serve_is_refused(tree, net, tmp_path):
    wheel = _bundled_i18n_wheel()
    first, later, newest = _around_the_first()
    _i18n_on_pypi(net, {first: wheel, newest: wheel}, also=(later,))
    with pytest.raises(
        rp.ReleaseRefused,
        match=rf"PyPI lists {rp.I18N_PACKAGE} {re.escape(later)} and does not serve it",
    ):
        rp.plan("pypi", "main", SHA, tmp_path, net)


def test_an_earlier_release_without_bundled_packs_is_refused(tree, net, tmp_path):
    first, _, newest = _around_the_first()
    _i18n_on_pypi(
        net,
        {
            first: _wheel({"legesher_i18n/__init__.py": b""}),
            newest: _bundled_i18n_wheel(),
        },
        also=(),
    )
    with pytest.raises(
        rp.ReleaseRefused,
        match=rf"{rp.I18N_PACKAGE} {re.escape(first)} carries no bundled packs",
    ):
        rp.plan("pypi", "main", SHA, tmp_path, net)


def test_the_history_starts_from_what_pip_installs_oldest_first(tree, net, tmp_path):
    """Whatever order the index lists them in. A post-release is what pip
    installs by default, so a project may have recorded its packs; a
    pre-release or a development release it installs only when asked."""
    wheel = _bundled_i18n_wheel()
    first, later, newest = _around_the_first()
    post = f"{first}.post1"
    candidate, development = f"{newest}rc1", f"{newest}.dev1"
    _i18n_on_pypi(
        net,
        dict.fromkeys([newest, later, post, first], wheel),
        also=(candidate, development),
    )
    plan = rp.plan("pypi", "main", SHA, tmp_path, net)
    assert plan.baseline["version"] == newest
    assert [seed["version"] for seed in plan.history_seeds] == [first, post, later]
    base = rp.INDEXES["pypi"].base
    for version in (candidate, development):
        assert f"{base}/pypi/{rp.I18N_PACKAGE}/{version}/json" not in net.asked


def test_the_releases_a_history_starts_from_are_named_oldest_first():
    """PyPI's latest is not the newest when the newest was yanked, and a
    yanked release may have been installed, so it is a seed and the
    baseline comes before it."""
    seeds = [{"version": "0.31.1", "dir": ""}, {"version": "0.30.0", "dir": ""}]
    assert rp.history_sources(seeds, "0.31.0") == ["0.30.0", "0.31.0", "0.31.1"]


@pytest.mark.parametrize(
    "index, ref",
    [
        ("pypi", "rehearsal/0.1.0"),
        ("pypi", "feature"),
        ("testpypi", "main"),
        ("testpypi", "rehearsal/"),
    ],
)
def test_each_index_takes_its_own_branch(tree, net, tmp_path, index, ref):
    with pytest.raises(rp.ReleaseRefused, match="is dispatched from"):
        rp.plan(index, ref, SHA, tmp_path, net)


def test_a_checkout_at_another_commit_is_refused(tree, net, tmp_path):
    with pytest.raises(rp.ReleaseRefused, match="not at the dispatched commit"):
        rp.plan("pypi", "main", OTHER, tmp_path, net)


def test_a_package_tag_on_another_commit_is_refused(tree, net, tmp_path):
    tree["tags"]["legesher-packs-v0.1.0"] = OTHER
    with pytest.raises(rp.ReleaseRefused, match="already names commit"):
        rp.plan("pypi", "main", SHA, tmp_path, net)


def test_a_version_that_does_not_move_forward_is_refused(tree, net, tmp_path):
    tree["tags"]["legesher-packs-v0.2.0"] = OTHER
    with pytest.raises(rp.ReleaseRefused, match="not after the released 0.2.0"):
        rp.plan("pypi", "main", SHA, tmp_path, net)


def test_the_previous_release_is_the_baseline(tree, net, tmp_path):
    tree["version"] = "0.2.0"
    tree["tags"].update(
        {"legesher-packs-v0.1.0": OTHER, "legesher-packs-v0.1.1": OTHER}
    )
    previous = _wheel(
        {
            "legesher_packs/manifest.json": b"{}",
            "legesher_packs/history/python/x.json": b"{}",
        }
    )
    net.put_release("pypi", rp.PACKAGE, "0.1.1", previous)
    plan = rp.plan("pypi", "main", SHA, tmp_path, net)
    assert plan.previous == "0.1.1"
    assert plan.baseline["kind"] == rp.PACKAGE and plan.baseline["version"] == "0.1.1"
    assert (Path(plan.baseline["dir"]) / "history" / "python" / "x.json").is_file()


def test_a_tagged_previous_release_missing_from_pypi_is_refused(tree, net, tmp_path):
    tree["version"] = "0.2.0"
    tree["tags"]["legesher-packs-v0.1.0"] = OTHER
    with pytest.raises(rp.ReleaseRefused, match="is not on PyPI"):
        rp.plan("pypi", "main", SHA, tmp_path, net)


def test_a_rehearsal_of_a_version_testpypi_has_is_refused(tree, net, tmp_path):
    tree["version"] = "0.1.0.dev1"
    net.put_release("testpypi", rp.PACKAGE, "0.1.0.dev1")
    with pytest.raises(rp.ReleaseRefused, match="already on TestPyPI"):
        rp.plan("testpypi", "rehearsal/packs", SHA, tmp_path, net)


def test_a_rehearsal_may_use_a_development_release_and_pushes_nothing(
    tree, net, tmp_path
):
    tree["version"] = "0.1.0.dev1"
    plan = rp.plan("testpypi", "rehearsal/packs", SHA, tmp_path, net)
    assert plan.publish_package and not plan.push_dataset
    assert not (plan.tag_package or plan.tag_dataset)
    assert any("pushes nothing" in note for note in plan.notes)
    tree["version"] = "0.1.0"
    with pytest.raises(
        rp.ReleaseRefused, match="a rehearsal publishes a development release"
    ):
        rp.plan("testpypi", "rehearsal/packs", SHA, tmp_path, net)
    tree["version"] = "0.1.0.dev1"
    with pytest.raises(rp.ReleaseRefused, match="not a release number"):
        rp.plan("pypi", "main", SHA, tmp_path, net)


def test_a_dataset_version_behind_the_hub_is_refused(tree, net, tmp_path):
    tree["dataset"] = "0.4.0"
    with pytest.raises(rp.ReleaseRefused, match="behind the Hub"):
        rp.plan("pypi", "main", SHA, tmp_path, net)


def test_a_dataset_tag_on_another_commit_is_refused(tree, net, tmp_path):
    tree["tags"]["language-packs-v0.6.0"] = OTHER
    with pytest.raises(rp.ReleaseRefused, match="raise DATASET_VERSION"):
        rp.plan("pypi", "main", SHA, tmp_path, net)


def test_a_package_only_release_needs_the_dataset_tag_and_unchanged_pack_files(
    tree, net, tmp_path
):
    tree["dataset"] = "0.5.0"
    net.put_hub_tags({"language-packs-v0.5.0": "c" * 40})
    with pytest.raises(
        rp.ReleaseRefused, match="no language-packs-v0.5.0 tag is in this repository"
    ):
        rp.plan("pypi", "main", SHA, tmp_path, net)

    tree["tags"]["language-packs-v0.5.0"] = OTHER
    tree["changed_since"] = [
        f"python/{MARKED}/legesher_i18n_python_{MARKED}/packs/3.10.yml"
    ]
    with pytest.raises(
        rp.ReleaseRefused, match=f"changed since language-packs-v0.5.0.*{MARKED}"
    ):
        rp.plan("pypi", "main", SHA, tmp_path, net)

    tree["changed_since"] = []
    plan = rp.plan("pypi", "main", SHA, tmp_path, net)
    assert plan.publish_package and not plan.push_dataset and not plan.tag_dataset


def test_a_dataset_upload_that_landed_without_its_hub_tag_is_pushed_again(
    tree, net, tmp_path
):
    """A version counts as published once its revision carries its tag."""
    net.put_hub("main", {"version": "0.6.0"})
    plan = rp.plan("pypi", "main", SHA, tmp_path, net)
    assert plan.dataset_on_hub == "0.6.0"
    assert plan.push_dataset and plan.tag_dataset


def test_a_version_on_pypi_without_a_tag_still_counts_as_released(tree, net, tmp_path):
    tree["tags"]["legesher-packs-v0.1.0"] = OTHER
    net.put_json(
        f"{rp.INDEXES['pypi'].base}/pypi/{rp.PACKAGE}/json",
        {"releases": {"0.1.0": [], "0.2.0": [], "0.3.0.dev1": []}},
    )
    tree["version"] = "0.1.5"
    with pytest.raises(rp.ReleaseRefused, match="not after the released 0.2.0"):
        rp.plan("pypi", "main", SHA, tmp_path, net)

    tree["version"] = "0.2.1"
    net.put_release(
        "pypi", rp.PACKAGE, "0.2.0", _wheel({"legesher_packs/manifest.json": b"{}"})
    )
    plan = rp.plan("pypi", "main", SHA, tmp_path, net)
    assert plan.previous == "0.2.0", "the patch rule and the history start there"


def test_nothing_to_release_is_refused(tree, net, tmp_path):
    tree["dataset"] = "0.5.0"
    tree["tags"].update(
        {"language-packs-v0.5.0": OTHER, "legesher-packs-v0.1.0": OTHER}
    )
    net.put_hub_tags({"language-packs-v0.5.0": "c" * 40})
    net.put_release("pypi", rp.PACKAGE, "0.1.0", b"")
    with pytest.raises(rp.ReleaseRefused, match="nothing to release"):
        rp.plan("pypi", "main", SHA, tmp_path, net)


def test_a_dataset_only_release_compares_with_the_published_package(
    tree, net, tmp_path
):
    tree["tags"]["legesher-packs-v0.1.0"] = OTHER
    published = _wheel({"legesher_packs/manifest.json": b"{}"})
    net.put_release("pypi", rp.PACKAGE, "0.1.0", published)
    plan = rp.plan("pypi", "main", SHA, tmp_path, net)
    assert not plan.publish_package and plan.push_dataset
    assert not plan.tag_package, "the package's tag stays where it is"
    assert plan.previous is None, "no new package version is judged"
    assert plan.baseline == {
        "kind": rp.PACKAGE,
        "version": "0.1.0",
        "dir": str(tmp_path / "previous"),
    }


def test_a_run_that_published_and_stopped_before_tagging_tags_now(tree, net, tmp_path):
    net.put_release(
        "pypi", rp.PACKAGE, "0.1.0", _wheel({"legesher_packs/manifest.json": b"{}"})
    )
    plan = rp.plan("pypi", "main", SHA, tmp_path, net)
    assert not plan.publish_package and plan.tag_package and plan.push_dataset


def test_a_download_that_does_not_match_the_index_is_refused(net):
    net.bodies["https://files.example/x.whl"] = b"tampered"
    with pytest.raises(rp.ReleaseRefused, match="does not match the index"):
        rp.download(
            net, "https://files.example/x.whl", hashlib.sha256(b"original").hexdigest()
        )


@pytest.mark.parametrize(
    "name", ["legesher_packs/../escape.json", "legesher_packs//abs"]
)
def test_a_wheel_path_that_leaves_the_folder_is_refused(tmp_path, name):
    with pytest.raises(rp.ReleaseRefused, match="unsafe path"):
        rp.extract(_wheel({name: b"x"}), "legesher_packs/", tmp_path)


# -- the migration checks' state --------------------------------------------


@pytest.mark.parametrize(
    "content, state",
    [
        ('{"state": "pass", "ticket": "CORE-1893"}', "pass"),
        ('{"state": "expected_failure"}', "expected_failure"),
        ('{"state": "passing"}', "not a known state ('passing')"),
        ('{"state": null}', "not a known state (None)"),
        ("[]", "not a known state (None)"),
        ("not json", "unreadable"),
    ],
)
def test_the_migration_state_is_read_exactly(tmp_path, content, state):
    path = tmp_path / "migration_checks.json"
    path.write_text(content, encoding="utf-8")
    assert rp.migration_state(path).startswith(state)


def test_a_missing_migration_state_is_not_a_pass():
    missing = rp.REPO / "libs" / "packs" / "tests" / "no-such-file.json"
    assert rp.migration_state(missing).startswith("missing")


# -- the word refusals ------------------------------------------------------


def _states(**overrides: str) -> dict[str, str]:
    states = dict.fromkeys(NUMBERS, "same")
    states.update(overrides)
    return states


def test_numbers_that_move_with_unchanged_words_are_the_same_words():
    current = {MARKED: ("0.0.9", "sha256:same"), "xx": ("0.0.1", "sha256:new")}
    before = {MARKED: ("0.0.3", "sha256:same"), "yy": ("0.0.1", "sha256:gone")}
    assert rp.compare_words(current, before) == {
        MARKED: "same",
        "xx": "added",
        "yy": "removed",
    }
    current[MARKED] = ("0.0.9", "sha256:other")
    assert rp.compare_words(current, before)[MARKED] == "changed"


@pytest.mark.parametrize("state", ["changed", "removed"])
@pytest.mark.parametrize(
    "migration",
    [
        "expected_failure",
        "missing (x)",
        "unreadable (x)",
        "not a known state ('passing')",
    ],
)
def test_a_word_change_is_refused_while_the_migration_checks_do_not_pass(
    state, migration
):
    found = rp.refusals(
        _states(**{MARKED: state}),
        version="0.2.0",
        previous="0.1.0",
        baseline="legesher-packs 0.1.0",
        migration=migration,
        format_changed=False,
    )
    assert (
        len(found) == 1
        and f"in {MARKED}," in found[0]
        and "legesher migrate" in found[0]
    )


def test_a_word_change_in_a_minor_release_goes_once_the_checks_pass():
    assert not rp.refusals(
        _states(**{MARKED: "changed"}),
        version="0.2.0",
        previous="0.1.0",
        baseline="legesher-packs 0.1.0",
        migration="pass",
        format_changed=False,
    )


@pytest.mark.parametrize(
    "states, format_changed, named",
    [
        ({MARKED: "changed"}, False, f"words differ in {MARKED}"),
        ({MARKED: "removed"}, False, f"words differ in {MARKED}"),
        ({"zz": "added"}, False, "zz is new"),
        ({}, True, "the file format changed"),
    ],
)
def test_a_patch_release_that_changes_words_languages_or_format_is_refused(
    states, format_changed, named
):
    found = rp.refusals(
        _states(**states),
        version="0.1.1",
        previous="0.1.0",
        baseline="legesher-packs 0.1.0",
        migration="pass",
        format_changed=format_changed,
    )
    assert len(found) == 1 and "patch release" in found[0] and named in found[0]


def test_a_patch_release_with_the_same_words_goes():
    assert not rp.refusals(
        _states(),
        version="0.1.1",
        previous="0.1.0",
        baseline="b",
        migration="expected_failure",
        format_changed=False,
    )


def test_a_new_language_in_a_minor_release_goes_while_the_checks_do_not_pass():
    """A new language changes no word anyone's code was written with."""
    assert not rp.refusals(
        _states(zz="added"),
        version="0.2.0",
        previous="0.1.0",
        baseline="b",
        migration="expected_failure",
        format_changed=False,
    )


def test_a_patch_word_change_while_the_checks_do_not_pass_names_both_rules():
    found = rp.refusals(
        _states(**{MARKED: "changed"}),
        version="0.1.1",
        previous="0.1.0",
        baseline="b",
        migration="expected_failure",
        format_changed=False,
    )
    assert len(found) == 2


# -- words(): the history, read the way the run reads it ---------------------


def _history(
    root: Path, digests: dict[str, dict[str, str]], target: str = "python"
) -> None:
    for code, releases in digests.items():
        path = root / target / f"{code}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(
                {
                    "format": 1,
                    "target": target,
                    "language": code,
                    "releases": releases,
                    "words": {},
                }
            ),
            encoding="utf-8",
        )


def _plan_file(work: Path, **fields: Any) -> None:
    base = {
        "index": "pypi",
        "ref": "main",
        "sha": SHA,
        "version": "0.2.0",
        "tag": "legesher-packs-v0.2.0",
        "tag_package": True,
        "previous": "0.1.0",
        "publish_package": True,
        "dataset_version": "0.6.0",
        "dataset_tag": "language-packs-v0.6.0",
        "dataset_on_hub": "0.5.0",
        "push_dataset": True,
        "tag_dataset": True,
        "baseline": {
            "kind": rp.PACKAGE,
            "version": "0.1.0",
            "dir": str(work / "previous"),
        },
        "migration_checks": "expected_failure",
        "notes": [],
    }
    base.update(fields)
    (work / "plan.json").write_text(json.dumps(base), encoding="utf-8")


@pytest.fixture
def previous_release(tmp_path, monkeypatch):
    """A previous release with this tree's numbers, and a writer that records digests."""
    work = tmp_path / "work"
    previous = work / "previous"
    for target, numbers in ALL_NUMBERS.items():
        digests = {c: {n: f"sha256:{c}"} for c, n in numbers.items()}
        _history(previous / "history", digests, target)
    (previous / "manifest.json").write_text(
        json.dumps({"format": HOOK.MANIFEST_FORMAT, "languages": ALL_NUMBERS}),
        encoding="utf-8",
    )
    written: dict[str, str] = {}

    def fake_writer(
        packs_root: Path, history_dir: Path, prior: Path | None, **_: Any
    ) -> None:
        for target, numbers in rp.all_release_numbers(packs_root).items():
            _history(
                history_dir,
                {
                    c: {n: written.get(rp.pack_label(target, c), f"sha256:{c}")}
                    for c, n in numbers.items()
                },
                target,
            )

    monkeypatch.setattr(rp, "write_history", fake_writer)
    return work, written


def test_words_pass_when_every_digest_matches_the_previous_release(previous_release):
    work, _ = previous_release
    _plan_file(work)
    report = rp.words(work)
    assert {e["words"] for e in report["languages"].values()} == {"same"}
    assert set(report["languages"]) == set(LABELLED)


OTHER_TARGET = "lambda-calculus"


def _with_another_target(root: Path, number: str = "0.0.1") -> Path:
    """A copy of a few of the tree's Python packs, and one pack for another
    programming language in a language that has a Python pack too."""
    _copy_packs(root, (LATIN, MARKED))
    _write_other(root, number, {"lambda": "लैम्ब्डा", "in": "में"})
    return root


def _write_other(root: Path, number: str, keywords: dict[str, str]) -> None:
    module = root / OTHER_TARGET / MARKED / f"legesher_i18n_{OTHER_TARGET}_{MARKED}"
    (module / "packs").mkdir(parents=True, exist_ok=True)
    (module / "__init__.py").write_text(f'__version__ = "{number}"\n', "utf-8")
    data = {
        "language": MARKED,
        "target": OTHER_TARGET,
        "version": "1.0",
        "keywords": keywords,
        "builtins": {},
        "exceptions": {},
    }
    for stem in ("1.0", "default"):
        (module / "packs" / f"{stem}.yml").write_text(
            yaml.safe_dump(data, allow_unicode=True), "utf-8"
        )


@pytest.fixture
def two_targets(tmp_path, monkeypatch) -> Path:
    """A release of Python and one other target, and the tree it came from.
    The history is the real writer's."""
    monkeypatch.setattr(rp, "PACK_TREE", _with_another_target(tmp_path / "tree"))
    work = tmp_path / "work"
    previous = work / "previous"
    rp.write_history(rp.PACK_TREE, previous / "history", None)
    (previous / "manifest.json").write_text(
        json.dumps(
            {
                "format": HOOK.MANIFEST_FORMAT,
                "languages": rp.all_release_numbers(rp.PACK_TREE),
            }
        ),
        encoding="utf-8",
    )
    _plan_file(work)
    return work


def test_words_compare_every_programming_language(two_targets):
    label = f"{OTHER_TARGET}/{MARKED}"
    report = rp.words(two_targets)
    assert set(report["languages"]) == {LATIN, MARKED, label}
    assert {e["words"] for e in report["languages"].values()} == {"same"}

    _write_other(rp.PACK_TREE, "0.0.2", {"lambda": "लैम्ब्डा", "in": "भीतर"})
    with pytest.raises(rp.ReleaseRefused, match=f"differ from .* in {label},"):
        rp.words(two_targets)
    report = json.loads((two_targets / "words.json").read_text(encoding="utf-8"))
    changed = {c for c, e in report["languages"].items() if e["words"] != "same"}
    assert changed == {label}


def test_a_target_new_to_the_package_is_added_and_a_lost_one_is_removed(two_targets):
    label = f"{OTHER_TARGET}/{MARKED}"
    manifest = two_targets / "previous" / "manifest.json"
    data = json.loads(manifest.read_text(encoding="utf-8"))
    del data["languages"][OTHER_TARGET]
    manifest.write_text(json.dumps(data), encoding="utf-8")
    assert rp.words(two_targets)["languages"][label]["words"] == "added"

    data["languages"][OTHER_TARGET] = {MARKED: "0.0.1"}
    manifest.write_text(json.dumps(data), encoding="utf-8")
    shutil.rmtree(rp.PACK_TREE / OTHER_TARGET)
    with pytest.raises(rp.ReleaseRefused, match=f"in {label},"):
        rp.words(two_targets)


def test_a_number_reused_with_other_words_names_the_pack_to_raise(two_targets):
    _write_other(rp.PACK_TREE, "0.0.1", {"lambda": "लैम्ब्डा", "in": "भीतर"})
    with pytest.raises(
        rp.ReleaseRefused, match=f"Raise the {OTHER_TARGET}/{MARKED} pack's release"
    ):
        rp.words(two_targets)


def test_the_note_names_another_target_and_where_its_packs_are(two_targets):
    rp.words(two_targets)
    (two_targets / "package.json").write_text('{"fingerprint": "sha256:x"}', "utf-8")
    note = rp.notes(two_targets, None)
    assert f"| `{OTHER_TARGET}/{MARKED}` | `0.0.1` | unchanged |" in note
    assert f"packs for {OTHER_TARGET} are in {rp.PACKAGE} only" in note

    shutil.rmtree(rp.PACK_TREE / OTHER_TARGET)
    manifest = two_targets / "previous" / "manifest.json"
    data = json.loads(manifest.read_text(encoding="utf-8"))
    del data["languages"][OTHER_TARGET]
    manifest.write_text(json.dumps(data), encoding="utf-8")
    rp.words(two_targets)
    assert f"are in {rp.PACKAGE} only" not in rp.notes(two_targets, None)


def test_the_note_does_not_place_the_packs_of_a_removed_target(
    two_targets, monkeypatch
):
    monkeypatch.setattr(rp, "refusals", lambda *_, **__: [])
    shutil.rmtree(rp.PACK_TREE / OTHER_TARGET)
    rp.words(two_targets)
    (two_targets / "package.json").write_text('{"fingerprint": "sha256:x"}', "utf-8")
    note = rp.notes(two_targets, None)
    assert f"| `{OTHER_TARGET}/{MARKED}` | `0.0.1` | removed |" in note
    assert f"are in {rp.PACKAGE} only" not in note


def test_words_refuse_one_changed_digest_and_record_the_report(previous_release):
    work, written = previous_release
    written[MARKED] = "sha256:changed"
    _plan_file(work)
    with pytest.raises(rp.ReleaseRefused, match=f"in {MARKED},"):
        rp.words(work)
    report = json.loads((work / "words.json").read_text(encoding="utf-8"))
    assert report["languages"][MARKED]["words"] == "changed"


def test_words_refuse_a_history_without_the_release_it_should_hold(previous_release):
    work, _ = previous_release
    _history(work / "previous" / "history", {MARKED: {"9.9.9": "sha256:x"}})
    _plan_file(work)
    with pytest.raises(rp.ReleaseRefused, match=f"holds no words for {MARKED}"):
        rp.words(work)


def test_words_see_a_file_format_change_in_a_patch_release(previous_release):
    work, _ = previous_release
    manifest = work / "previous" / "manifest.json"
    data = json.loads(manifest.read_text(encoding="utf-8"))
    data["format"] = HOOK.MANIFEST_FORMAT - 1
    manifest.write_text(json.dumps(data), encoding="utf-8")
    _plan_file(work, version="0.1.1", migration_checks="pass")
    with pytest.raises(rp.ReleaseRefused, match="the file format changed"):
        rp.words(work)


def test_words_refuse_a_previous_release_without_word_history(previous_release):
    work, _ = previous_release
    shutil.rmtree(work / "previous" / "history")
    _plan_file(work)
    with pytest.raises(rp.ReleaseRefused, match="carries no word history"):
        rp.words(work)


@pytest.mark.parametrize(
    "content",
    [
        {"format": 2, "language": MARKED, "releases": {"0.0.1": "sha256:x"}},
        {"format": 1, "language": "zz", "releases": {"0.0.1": "sha256:x"}},
    ],
)
def test_a_history_file_of_another_format_or_language_is_refused(tmp_path, content):
    path = tmp_path / "python" / f"{MARKED}.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(content), encoding="utf-8")
    with pytest.raises(rp.ReleaseRefused, match="not a format 1 history"):
        rp.history_digest(tmp_path, MARKED, "0.0.1")


# -- words(): the first release, with the real writer -------------------------


def _latin_language() -> str:
    """A language other than English whose 3.10 keywords are Latin letters."""
    for code in NUMBERS:
        if code in ("en", MARKED):
            continue
        tier = (
            rp.PACK_TREE
            / rp.TARGET
            / code
            / f"legesher_i18n_{rp.TARGET}_{code}"
            / "packs"
            / "3.10.yml"
        )
        words = (yaml.safe_load(tier.read_text(encoding="utf-8")) or {}).get(
            "keywords"
        ) or {}
        if words and all(
            unicodedata.name(ch, "").startswith("LATIN")
            for w in words.values()
            for ch in str(w)
        ):
            return code
    raise AssertionError("no pack has Latin keywords")


LATIN = _latin_language()
VERSION_LINE = re.compile(r'^__version__ = "([^"]+)"$', re.MULTILINE)


def _earlier(number: str) -> str:
    """A release number before ``number`` that no pack in the tree carries."""
    x, y, z = (int(part) for part in number.split("."))
    return f"{x}.{y}.{z - 1}" if z else f"{x}.{y - 1}.999" if y else f"{x - 1}.999.999"


def _copy_packs(root: Path, codes: tuple[str, ...], *, earlier: bool = False) -> Path:
    """The tree's packs for ``codes`` under ``root``, in the tree's layout.

    ``earlier`` makes them a release before: the newest Python tier is left
    out and each release number is lowered, which is how the packs inside
    legesher-i18n 0.30 stand to the tree that gained the 3.15 tier.
    """
    target = root / rp.TARGET
    target.mkdir(parents=True)
    shutil.copy(rp.PACK_TREE / rp.TARGET / "version-index.yml", target)
    for code in codes:
        module = f"legesher_i18n_{rp.TARGET}_{code}"
        source = rp.PACK_TREE / rp.TARGET / code / module
        (target / code / module / "packs").mkdir(parents=True)
        tiers = sorted(
            (source / "packs").glob("*.yml"),
            key=lambda p: tuple(int(n) for n in p.stem.split(".")),
        )
        for tier in tiers[:-1] if earlier else tiers:
            shutil.copy(tier, target / code / module / "packs")
        init = (source / "__init__.py").read_text(encoding="utf-8")
        if earlier:
            init, count = VERSION_LINE.subn(
                lambda m: f'__version__ = "{_earlier(m[1])}"', init
            )
            assert count == 1
        (target / code / module / "__init__.py").write_text(init, encoding="utf-8")
    return root


@pytest.fixture
def first_release(tmp_path, monkeypatch):
    """A first release of two packs, after one legesher-i18n that bundled a
    release before and a latest one that bundles the tree's."""
    codes = (LATIN, MARKED)
    work = tmp_path / "work"
    work.mkdir()
    tree_now = _copy_packs(tmp_path / "tree", codes)
    bundled_before = _copy_packs(tmp_path / "bundled-before", codes, earlier=True)
    bundled_latest = _copy_packs(tmp_path / "bundled-latest", codes)
    monkeypatch.setattr(rp, "PACK_TREE", tree_now)
    _plan_file(
        work,
        version="0.1.0",
        tag="legesher-packs-v0.1.0",
        previous=None,
        baseline={
            "kind": rp.I18N_PACKAGE,
            "version": "9.9.9",
            "dir": str(bundled_latest),
        },
        history_seeds=[{"version": rp.PACK_VERSIONS_SINCE, "dir": str(bundled_before)}],
        migration_checks="pass",
    )
    return work, codes


def _releases(history: Path, code: str) -> dict[str, str]:
    return json.loads(
        (history / rp.TARGET / f"{code}.json").read_text(encoding="utf-8")
    )["releases"]


def test_the_first_history_holds_the_releases_legesher_i18n_bundled(first_release):
    work, codes = first_release
    report = rp.words(work)
    assert {e["words"] for e in report["languages"].values()} == {"same"}
    for code in codes:
        now, before = NUMBERS[code], _earlier(NUMBERS[code])
        releases = _releases(work / "history", code)
        assert set(releases) == {before, now}, code
        assert releases[before] != releases[now], "the tier added words"
        assert rp.history_digest(work / "history", code, before) == releases[before]


def test_a_project_set_up_on_a_bundled_release_is_told_and_can_migrate(
    first_release, tmp_path, monkeypatch
):
    """What the history is for: the release a project recorded under
    legesher-i18n 0.30 reads back, so the mismatch is reported with its
    words and ``legesher migrate`` moves the project to the tree's release."""
    from click.testing import CliRunner
    from legesher import pack_version_check
    from legesher.cli.main import cli
    from legesher_i18n import word_history

    work, codes = first_release
    rp.words(work)
    monkeypatch.setattr(
        word_history, "installed_history_root", lambda: work / "history"
    )
    home = tmp_path / "home"
    home.mkdir()
    for name in ("HOME", "USERPROFILE"):
        monkeypatch.setenv(name, str(home))
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(home / "gitconfig"))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    for code in codes:
        now, before = NUMBERS[code], _earlier(NUMBERS[code])
        project = tmp_path / f"project-{code}"
        project.mkdir()
        subprocess.run(["git", "init", "-q"], cwd=project, check=True)
        config = project / ".legesher" / "config.yml"
        config.parent.mkdir()
        config.write_text(
            yaml.safe_dump({"language": code, "pack_versions": {code: before}}),
            encoding="utf-8",
        )
        (found,) = pack_version_check.mismatches({code: before}, [code])
        assert (found.named, found.installed) == (before, now)
        assert found.words_differ is True, f"{code} {before} is not in the history"
        monkeypatch.chdir(project)
        result = CliRunner().invoke(
            cli, ["migrate", ".", "--lang", code, "--to", now, "--write"], input=""
        )
        assert result.exit_code == 0, result.output
        entry = yaml.safe_load(config.read_text(encoding="utf-8"))["pack_versions"]
        assert entry == {code: now}
        assert pack_version_check.mismatches(entry, [code]) == []


def _module(root: Path, code: str) -> Path:
    return root / rp.TARGET / code / f"legesher_i18n_{rp.TARGET}_{code}"


def _edit_a_word(root: Path, code: str) -> None:
    """Change one word of ``code``'s oldest tier under ``root``, and not its
    release number."""
    tier = _module(root, code) / "packs" / "3.10.yml"
    data = yaml.safe_load(tier.read_text(encoding="utf-8"))
    term = sorted(data["keywords"])[0]
    data["keywords"][term] = f"{data['keywords'][term]}x"
    tier.write_text(
        yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )


def _next_release(work: Path, codes: tuple[str, ...], root: Path) -> Path:
    """The plan of the release after ``work``'s, which it published."""
    published = root / "previous"
    shutil.copytree(work / "history", published / "history")
    (published / "manifest.json").write_text(
        json.dumps(
            {
                "format": HOOK.MANIFEST_FORMAT,
                "languages": {"python": {code: NUMBERS[code] for code in codes}},
            }
        ),
        encoding="utf-8",
    )
    _plan_file(root, migration_checks="pass")
    return root


def test_the_release_after_the_first_keeps_what_the_first_history_started_from(
    first_release, tmp_path
):
    work, codes = first_release
    rp.words(work)
    following = _next_release(work, codes, tmp_path / "next")
    rp.words(following)
    for code in codes:
        assert set(_releases(following / "history", code)) == {
            _earlier(NUMBERS[code]),
            NUMBERS[code],
        }


def test_a_language_one_bundled_release_lacks_keeps_the_releases_before_it(
    first_release, tmp_path
):
    """A legesher-i18n between two others that carried no pack for one of
    the languages: the release the first carried is not dropped."""
    work, codes = first_release
    plan_path = work / "plan.json"
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    _, later, _ = _around_the_first()
    middle = _copy_packs(tmp_path / "bundled-middle", (LATIN,), earlier=True)
    plan["history_seeds"].append({"version": later, "dir": str(middle)})
    plan_path.write_text(json.dumps(plan), encoding="utf-8")
    rp.words(work)
    for code in codes:
        assert set(_releases(work / "history", code)) == {
            _earlier(NUMBERS[code]),
            NUMBERS[code],
        }, code


@pytest.mark.parametrize(
    "seed_version",
    # Older than the baseline, and newer: PyPI's latest, the baseline, is
    # not the newest when the newest was yanked.
    [rp.PACK_VERSIONS_SINCE, "9.9.10"],
)
def test_two_legesher_i18n_releases_that_give_one_pack_release_other_words_are_refused(
    first_release, seed_version
):
    """The seed's packs lack the newest tier; give them the tree's numbers.
    Neither side is the tree, so the run names both and leaves the call. The
    releases are added oldest first, so the newer one is refused."""
    work, _ = first_release
    plan_path = work / "plan.json"
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    plan["history_seeds"][0]["version"] = seed_version
    plan_path.write_text(json.dumps(plan), encoding="utf-8")
    init = _module(Path(plan["history_seeds"][0]["dir"]), MARKED) / "__init__.py"
    init.write_text(
        VERSION_LINE.sub(
            f'__version__ = "{NUMBERS[MARKED]}"', init.read_text(encoding="utf-8")
        ),
        encoding="utf-8",
    )
    older, newer = sorted([seed_version, "9.9.9"], key=rp.release_order)
    with pytest.raises(rp.ReleaseRefused) as refused:
        rp.words(work)
    message = str(refused.value)
    release = f"{MARKED} {NUMBERS[MARKED]}"
    assert f"{release} is already in the history with other words" in message
    assert f"while adding the packs inside {rp.I18N_PACKAGE} {newer}:" in message
    assert (
        f"{rp.I18N_PACKAGE} {older} and {rp.I18N_PACKAGE} {newer} "
        f"carry {release} with different words"
    ) in message


def test_a_tree_pack_that_keeps_the_baselines_number_with_other_words_is_refused(
    first_release,
):
    """A word edited in the tree without raising the pack's release number:
    the number would stand for two sets of words."""
    work, _ = first_release
    _edit_a_word(rp.PACK_TREE, LATIN)
    with pytest.raises(rp.ReleaseRefused) as refused:
        rp.words(work)
    message = str(refused.value)
    release = f"{LATIN} {NUMBERS[LATIN]}"
    assert f"{release} is already in the history with other words" in message
    assert "while adding the tree's packs:" in message
    assert f"Raise the {LATIN} pack's release number in the tree" in message


def test_a_later_tree_pack_that_keeps_a_published_number_with_other_words_is_refused(
    first_release, tmp_path
):
    work, codes = first_release
    rp.words(work)
    following = _next_release(work, codes, tmp_path / "next")
    _edit_a_word(rp.PACK_TREE, LATIN)
    with pytest.raises(
        rp.ReleaseRefused,
        match=rf"while adding the tree's packs: .* Raise the {LATIN} pack's release "
        "number in the tree",
    ):
        rp.words(following)


def test_a_first_history_that_lost_a_bundled_release_is_refused(
    first_release, monkeypatch
):
    """Whatever the writer does, the run checks the releases are there."""
    work, codes = first_release
    real = rp.write_history

    def forgetful(
        packs_root: Path, history_dir: Path, prior: Path | None, **context: Any
    ) -> None:
        real(packs_root, history_dir, None, **context)

    monkeypatch.setattr(rp, "write_history", forgetful)
    code = min(codes)  # the first the run checks
    before = _earlier(NUMBERS[code])
    with pytest.raises(
        rp.ReleaseRefused, match=rf"holds no words for {code} {re.escape(before)}"
    ):
        rp.words(work)


def test_the_first_release_note_names_the_legesher_i18n_releases_it_starts_from(
    work,
):
    rp.check_build(work, work / "dist", FakeNet())
    _plan_file(
        work,
        sha=_head(),
        version=HOOK_VERSION,
        previous=None,
        baseline={"kind": rp.I18N_PACKAGE, "version": "9.9.9", "dir": "unused"},
        history_seeds=[
            {"version": "0.30.0", "dir": "unused"},
            {"version": "0.30.1", "dir": "unused"},
        ],
    )
    (work / "words.json").write_text(
        json.dumps({"baseline": "legesher-i18n 9.9.9", "languages": {}}),
        encoding="utf-8",
    )
    note = rp.notes(work, None)
    assert "legesher-i18n 0.30.0, 0.30.1 and 9.9.9" in note
    assert "legesher migrate" in note
    assert "—" not in note and "CORE-" not in note


# -- the git readings, on a repository made here ----------------------------


@pytest.fixture
def repo(tmp_path, monkeypatch) -> dict[str, str]:
    root = tmp_path / "repo"
    tree = root / "libs" / "i18n" / "language-packs"
    module = tree / "python" / "xx" / "legesher_i18n_python_xx"
    (module / "packs").mkdir(parents=True)
    (module / "__init__.py").write_text('__version__ = "0.0.1"\n', encoding="utf-8")
    (module / "packs" / "3.10.yml").write_text("keywords: {}\n", encoding="utf-8")
    (tree / "python" / "xx" / "README.md").write_text("x\n", encoding="utf-8")
    (tree / "python" / "version-index.yml").write_text("{}\n", encoding="utf-8")

    def run(*args: str) -> str:
        return subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
            cwd=root,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()

    run("init", "-q")
    run("add", "-A")
    run("commit", "-qm", "first")
    first = run("rev-parse", "HEAD")
    run("tag", "-a", "language-packs-v0.1.0", "-m", "dataset")
    run("tag", "legesher-packs-v0.1.0")
    run("tag", "legesher-packs-vnot-a-number")
    (module / "packs" / "3.10.yml").write_text("keywords: {in: i}\n", encoding="utf-8")
    (tree / "python" / "xx" / "README.md").write_text("y\n", encoding="utf-8")
    run("commit", "-qam", "second")
    head = run("rev-parse", "HEAD")
    run("checkout", "-qb", "side", first)
    (tree / "python" / "xx" / "notes.md").write_text("z\n", encoding="utf-8")
    run("add", "-A")
    run("commit", "-qm", "side")
    run("tag", "legesher-packs-v0.9.0")
    run("checkout", "-q", head)
    monkeypatch.setattr(rp, "REPO", root)
    monkeypatch.setattr(rp, "PACK_TREE", tree)
    return {"first": first, "head": head}


def test_only_shipped_pack_files_count_as_changed(repo):
    assert rp.pack_files_changed_since("language-packs-v0.1.0", repo["head"]) == [
        "python/xx/legesher_i18n_python_xx/packs/3.10.yml"
    ]


@pytest.mark.parametrize("target", ["lambda-calculus", "iota", "python"])
def test_a_shipped_file_of_every_target_counts_as_changed(target):
    module = f"{target}/xx/legesher_i18n_{target}_xx"
    for name in ("__init__.py", "packs/1.0.yml", "packs/default.yml"):
        assert rp.SHIPPED.fullmatch(f"{module}/{name}")
    assert rp.SHIPPED.fullmatch(f"{target}/version-index.yml")
    assert not rp.SHIPPED.fullmatch(f"{target}/xx/README.md")
    assert not rp.SHIPPED.fullmatch(
        f"{target}/xx/legesher_i18n_{target}_yy/__init__.py"
    )


def test_a_tag_names_its_commit_and_a_missing_one_names_none(repo):
    assert rp.tag_commit("language-packs-v0.1.0") == repo["first"]
    assert rp.tag_commit("language-packs-v9.9.9") is None


def test_released_versions_are_tagged_numbers_reachable_from_the_commit(repo):
    assert rp.released_versions(repo["head"]) == ["0.1.0"]


def test_without_the_history_writer_the_release_is_refused(monkeypatch, tmp_path):
    monkeypatch.setattr(
        rp,
        "HISTORY_WRITER",
        rp.REPO / "libs" / "i18n" / "scripts" / "no_such_writer.py",
    )
    with pytest.raises(rp.ReleaseRefused, match="word history"):
        rp.write_history(rp.PACK_TREE, tmp_path, None)


# -- the build ---------------------------------------------------------------


def _head() -> str:
    return subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=REPO,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()


@pytest.fixture(scope="module")
def built(tmp_path_factory) -> Path:
    """legesher-packs built the way the run builds it, with a history for every pack."""
    work = tmp_path_factory.mktemp("work")
    for target, numbers in ALL_NUMBERS.items():
        digests = {c: {n: f"sha256:{c}"} for c, n in numbers.items()}
        _history(work / "history", digests, target)
    (work / "generation.json").write_text(
        json.dumps(rp.generation_record(["gate"], None)), encoding="utf-8"
    )
    subprocess.run(
        [
            "uv",
            "build",
            "libs/packs",
            "--out-dir",
            str(work / "dist"),
            "-C",
            f"history-dir={work / 'history'}",
            "-C",
            f"generation-record={work / 'generation.json'}",
            "-C",
            "dataset-revision=language-packs-v0.6.0",
        ],
        cwd=REPO,
        check=True,
        capture_output=True,
    )
    return work


def _clean_tree() -> bool:
    manifest_source = HOOK._git_source(
        rp.PACK_TREE, HOOK.collect_pack_files(rp.PACK_TREE)
    )
    return manifest_source["tree"] == "clean"


needs_clean_tree = pytest.mark.skipif(
    not _clean_tree(), reason="the pack tree has local changes"
)


@pytest.fixture
def work(built, tmp_path) -> Path:
    copy = tmp_path / "work"
    shutil.copytree(built, copy)
    _plan_file(copy, sha=_head(), version=HOOK_VERSION)
    return copy


HOOK_VERSION = rp.package_version()


@needs_clean_tree
def test_the_build_is_the_release(work):
    package = rp.check_build(work, work / "dist", FakeNet())
    manifest = json.loads((work / "manifest.json").read_text(encoding="utf-8"))
    assert package["fingerprint"] == manifest["fingerprint"]
    assert manifest["dataset_revision"] == "language-packs-v0.6.0"
    # uv also writes a .gitignore there; the upload leaves hidden files out.
    assert set(package["files"]) == {
        p.name for p in (work / "dist").iterdir() if not p.name.startswith(".")
    }


@needs_clean_tree
def test_a_build_naming_another_dataset_revision_is_refused(work):
    _plan_file(
        work, sha=_head(), version=HOOK_VERSION, dataset_tag="language-packs-v0.7.0"
    )
    with pytest.raises(rp.ReleaseRefused, match="dataset_revision"):
        rp.check_build(work, work / "dist", FakeNet())


@needs_clean_tree
def test_a_build_from_another_commit_is_refused(work):
    _plan_file(work, sha="0" * 40, version=HOOK_VERSION)
    with pytest.raises(rp.ReleaseRefused, match="manifest source"):
        rp.check_build(work, work / "dist", FakeNet())


@needs_clean_tree
def test_a_wheel_whose_pack_file_is_not_the_trees_is_refused(work):
    wheel = next((work / "dist").glob("*.whl"))
    rel = f"python/{MARKED}/legesher_i18n_python_{MARKED}/packs/3.10.yml"
    with zipfile.ZipFile(wheel) as archive:
        files = {n: archive.read(n) for n in archive.namelist()}
    files[f"legesher_packs/{rel}"] += "# हि\n".encode()
    wheel.write_bytes(_wheel(files))
    with pytest.raises(
        rp.ReleaseRefused, match=f"{rel}: the wheel's copy is not the tree's"
    ):
        rp.check_build(work, work / "dist", FakeNet())


@needs_clean_tree
def test_a_package_only_release_needs_the_hub_to_pair_with_this_build(work):
    _plan_file(
        work, sha=_head(), version=HOOK_VERSION, push_dataset=False, tag_dataset=False
    )
    net = FakeNet()
    net.put_hub(
        "language-packs-v0.6.0", {"legesher_packs": {"fingerprint": "sha256:other"}}
    )
    with pytest.raises(rp.ReleaseRefused, match="raise DATASET_VERSION"):
        rp.check_build(work, work / "dist", net)


def _built_manifest(work: Path) -> dict:
    with zipfile.ZipFile(next((work / "dist").glob("*.whl"))) as archive:
        return json.loads(archive.read("legesher_packs/manifest.json"))


def _publish(net: FakeNet, manifest: dict) -> None:
    net.put_release(
        "pypi",
        rp.PACKAGE,
        HOOK_VERSION,
        _wheel({"legesher_packs/manifest.json": json.dumps(manifest).encode()}),
    )


@needs_clean_tree
@pytest.mark.parametrize(
    "field, value",
    [
        ("fingerprint", "sha256:" + "0" * 64),
        ("source", {"commit": "0" * 40, "tree": "clean"}),
        ("dataset_revision", "language-packs-v0.5.0"),
    ],
)
def test_a_resumed_release_needs_the_published_release_to_be_this_build(
    work, field, value
):
    """The tag goes on this commit, so PyPI's release must be this build."""
    _plan_file(work, sha=_head(), version=HOOK_VERSION, publish_package=False)
    published = _built_manifest(work)
    published[field] = value
    published["generation"] = {"run": "an earlier run"}
    net = FakeNet()
    _publish(net, published)
    with pytest.raises(rp.ReleaseRefused, match=f"states another {field}"):
        rp.check_build(work, work / "dist", net)
    published.update({field: _built_manifest(work)[field]})
    _publish(net, published)
    rp.check_build(work, work / "dist", net)


@needs_clean_tree
def test_a_dataset_only_release_pairs_with_an_earlier_build_of_the_same_files(work):
    _plan_file(
        work,
        sha=_head(),
        version=HOOK_VERSION,
        publish_package=False,
        tag_package=False,
    )
    published = _built_manifest(work)
    published["source"] = {"commit": "0" * 40, "tree": "clean"}
    published["dataset_revision"] = "language-packs-v0.5.0"
    net = FakeNet()
    _publish(net, published)
    rp.check_build(work, work / "dist", net)

    published["fingerprint"] = "sha256:" + "0" * 64
    _publish(net, published)
    with pytest.raises(rp.ReleaseRefused, match="states another fingerprint"):
        rp.check_build(work, work / "dist", net)


def _rewrite(wheel: Path, edit) -> None:
    with zipfile.ZipFile(wheel) as archive:
        files = {name: archive.read(name) for name in archive.namelist()}
    edit(files)
    wheel.write_bytes(_wheel(files))


def _in_manifest(change):
    def edit(files: dict[str, bytes]) -> None:
        manifest = json.loads(files["legesher_packs/manifest.json"])
        change(manifest)
        files["legesher_packs/manifest.json"] = json.dumps(manifest).encode()

    return edit


def _without_history(files: dict[str, bytes]) -> None:
    del files[f"legesher_packs/history/python/{MARKED}.json"]

    def change(manifest: dict) -> None:
        del manifest["files"][f"history/python/{MARKED}.json"]
        manifest["fingerprint"] = HOOK.fingerprint(manifest["files"])

    _in_manifest(change)(files)


def _wrong_checksum(manifest: dict) -> None:
    manifest["files"][f"history/python/{MARKED}.json"] = "sha256:" + "0" * 64
    manifest["fingerprint"] = HOOK.fingerprint(manifest["files"])


def _metadata(files: dict[str, bytes]) -> None:
    name = f"legesher_packs-{HOOK_VERSION}.dist-info/METADATA"
    files[name] = files[name].replace(
        b"License-Expression: Apache-2.0", b"License-Expression: MIT"
    )


def _no_licence(files: dict[str, bytes]) -> None:
    for name in [n for n in files if ".dist-info/licenses/" in n]:
        del files[name]


@needs_clean_tree
@pytest.mark.parametrize(
    "edit, problem",
    [
        (lambda f: f.update({"evil.pth": b"import os\n"}), "outside the package"),
        (
            lambda f: f.update({"legesher_packs/notes.txt": b"x"}),
            "ships, but the manifest does not list it",
        ),
        (_metadata, "does not declare Apache-2.0"),
        (_no_licence, "ships no licence file"),
        (_without_history, f"no word history for {MARKED}"),
        (
            _in_manifest(lambda m: m["languages"]["python"].update({MARKED: "9.9.9"})),
            "release numbers are not the tree's",
        ),
        (
            _in_manifest(lambda m: m["languages"].update({"iota": {MARKED: "0.0.1"}})),
            "release numbers are not the tree's",
        ),
        (_in_manifest(lambda m: m.update(generation=None)), "no generation record"),
        (
            _in_manifest(lambda m: m.update(fingerprint="sha256:" + "0" * 64)),
            "fingerprint does not match",
        ),
        (
            _in_manifest(_wrong_checksum),
            f"history/python/{MARKED}.json: does not match the manifest",
        ),
    ],
)
def test_a_wheel_that_is_not_the_release_is_refused(work, edit, problem):
    _rewrite(next((work / "dist").glob("*.whl")), edit)
    with pytest.raises(rp.ReleaseRefused, match=re.escape(problem)):
        rp.check_build(work, work / "dist", FakeNet())


@needs_clean_tree
def test_a_wheel_without_the_history_of_another_target_is_refused(work, monkeypatch):
    numbers = {**ALL_NUMBERS, OTHER_TARGET: {MARKED: "0.0.1"}}
    monkeypatch.setattr(rp, "all_release_numbers", lambda _: numbers)
    with pytest.raises(
        rp.ReleaseRefused, match=f"no word history for {OTHER_TARGET}/{MARKED}"
    ):
        rp.check_build(work, work / "dist", FakeNet())


@needs_clean_tree
def test_an_sdist_without_its_manifest_is_refused(work):
    sdist = next((work / "dist").glob("*.tar.gz"))
    members = []
    with tarfile.open(sdist) as archive:
        for member in archive.getmembers():
            if member.isfile() and not member.name.endswith(
                "legesher_packs/manifest.json"
            ):
                members.append((member, archive.extractfile(member).read()))
    with tarfile.open(sdist, "w:gz") as archive:
        for member, data in members:
            archive.addfile(member, io.BytesIO(data))
    with pytest.raises(rp.ReleaseRefused, match="the sdist carries no manifest"):
        rp.check_build(work, work / "dist", FakeNet())


def test_the_pushed_export_must_equal_the_planned_one(tmp_path):
    planned = {
        "files": {"data/a.parquet": "1", "README.md": "2"},
        "legesher_packs": {"version": "0.1.0"},
    }
    (tmp_path / "a.json").write_text(json.dumps(planned), encoding="utf-8")
    (tmp_path / "b.json").write_text(json.dumps(planned), encoding="utf-8")
    rp.same_export(tmp_path / "a.json", tmp_path / "b.json")
    planned["files"]["data/a.parquet"] = "3"
    (tmp_path / "b.json").write_text(json.dumps(planned), encoding="utf-8")
    with pytest.raises(rp.ReleaseRefused, match="data/a.parquet"):
        rp.same_export(tmp_path / "a.json", tmp_path / "b.json")
    planned["files"]["data/a.parquet"] = "1"
    planned["legesher_packs"] = {"version": "0.1.1"}
    (tmp_path / "b.json").write_text(json.dumps(planned), encoding="utf-8")
    with pytest.raises(rp.ReleaseRefused, match="legesher_packs"):
        rp.same_export(tmp_path / "a.json", tmp_path / "b.json")


# -- after the publish -------------------------------------------------------


@pytest.fixture
def installed(work) -> Path:
    """The package's files as an install puts them, from the built wheel."""
    root = work / "site"
    rp.extract(next((work / "dist").glob("*.whl")).read_bytes(), "", root)
    rp.check_build(work, work / "dist", FakeNet())
    return root / "legesher_packs"


@needs_clean_tree
def test_the_installed_package_checks_against_the_tree_and_the_hub(work, installed):
    fingerprint = json.loads((work / "manifest.json").read_text())["fingerprint"]
    net = FakeNet()
    net.put_hub(
        "language-packs-v0.6.0",
        {
            "version": "0.6.0",
            "legesher_packs": {"version": HOOK_VERSION, "fingerprint": fingerprint},
        },
    )
    net.put_hub_tags({"language-packs-v0.6.0": "c" * 40})
    assert rp.verify(work, installed, net) == {"hub_commit": "c" * 40}


@needs_clean_tree
@pytest.mark.parametrize("defect", ["file", "hub", "tag", "version", "manifest"])
def test_a_published_release_that_does_not_check_out_is_refused(
    work, installed, defect
):
    fingerprint = json.loads((work / "manifest.json").read_text())["fingerprint"]
    net = FakeNet()
    paired = {
        "version": HOOK_VERSION if defect != "version" else "9.9.9",
        "fingerprint": fingerprint if defect != "hub" else "sha256:x",
    }
    if defect == "manifest":
        # Fingerprints cover the files; the manifest's own fields are checked too.
        manifest = json.loads((installed / "manifest.json").read_text())
        manifest["dataset_revision"] = "language-packs-v0.1.0"
        (installed / "manifest.json").write_text(json.dumps(manifest))
    net.put_hub("language-packs-v0.6.0", {"version": "0.6.0", "legesher_packs": paired})
    if defect != "tag":
        net.put_hub_tags({"language-packs-v0.6.0": "c" * 40})
    if defect == "file":
        target = (
            installed
            / "python"
            / MARKED
            / f"legesher_i18n_python_{MARKED}"
            / "packs"
            / "3.10.yml"
        )
        target.write_bytes(target.read_bytes() + "# हि\n".encode())
    expected = {
        "file": "3.10.yml",
        "hub": "does not pair",
        "tag": "has no tag",
        "version": f"does not state {rp.PACKAGE}",
        "manifest": "states another dataset_revision",
    }[defect]
    with pytest.raises(rp.ReleaseRefused, match=expected):
        rp.verify(work, installed, net)


@needs_clean_tree
def test_the_release_note_states_both_versions_and_every_language(work):
    rp.check_build(work, work / "dist", FakeNet())
    (work / "words.json").write_text(
        json.dumps(
            {
                "baseline": "legesher-packs 0.1.0",
                "languages": {
                    c: {"release": n, "before": n, "words": "same"}
                    for c, n in NUMBERS.items()
                },
            }
        ),
        encoding="utf-8",
    )
    note = rp.notes(work, "c" * 40)
    assert f"# legesher-packs {HOOK_VERSION}" in note
    assert "0.6.0, revision `language-packs-v0.6.0` (commit `cccccccccccc`)" in note
    assert all(f"| `{c}` | `{n}` | unchanged |" in note for c, n in NUMBERS.items())
    assert "—" not in note and "CORE-" not in note


# -- the workflow ------------------------------------------------------------


@pytest.fixture(scope="module")
def workflow() -> dict:
    return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))


def _steps(job: dict) -> list[str]:
    return [step.get("run", "") + str(step.get("uses", "")) for step in job["steps"]]


def test_the_run_is_dispatched_and_nothing_else_starts_it(workflow):
    # PyYAML reads the key `on` as True.
    assert set(workflow[True]) == {"workflow_dispatch"}
    assert workflow[True]["workflow_dispatch"]["inputs"]["index"]["options"] == sorted(
        rp.INDEXES, reverse=True
    )


#: What an expression in the plan job may read, and the actions the job may
#: use. A secret, a token or a step that writes elsewhere is none of these,
#: however it is spelled.
PLAN_READS = re.compile(
    r"inputs\.index|runner\.temp|steps\.plan\.outputs\.\w+"
    r"|github\.(?:ref_name|sha|server_url|repository|run_id)"
)
PLAN_ACTIONS = {
    "actions/checkout",
    "actions/setup-python",
    "actions/upload-artifact",
    "astral-sh/setup-uv",
}


def _texts(node: Any) -> list[str]:
    """Every key and value in a part of the workflow, as text."""
    if isinstance(node, dict):
        return [t for pair in node.items() for part in pair for t in _texts(part)]
    if isinstance(node, list):
        return [t for item in node for t in _texts(item)]
    return [str(node)]


def test_the_plan_holds_no_secret_and_writes_nothing(workflow):
    plan = workflow["jobs"]["plan"]
    assert "environment" not in plan and "permissions" not in plan
    assert workflow["permissions"] == {"contents": "read"}
    assert "env" not in workflow, "the workflow's env reaches every job"
    read = re.findall(r"\$\{\{(.*?)\}\}", "\n".join(_texts(plan)), re.DOTALL)
    assert read
    assert [r for r in read if not PLAN_READS.fullmatch(r.strip())] == []
    used = {s["uses"].split("@")[0]: s for s in plan["steps"] if "uses" in s}
    assert set(used) <= PLAN_ACTIONS
    assert used["actions/checkout"]["with"]["persist-credentials"] is False


def test_the_plan_refuses_before_it_builds(workflow):
    order = _steps(workflow["jobs"]["plan"])
    position = {
        key: next(i for i, s in enumerate(order) if key in s)
        for key in (
            "release_packs.py plan",
            "release_packs.py words",
            "audit_packs",
            "test_every_pack.py",
            "libs/packs/tests",
            "uv build libs/packs",
            "release_packs.py check-build",
            "upload-artifact",
        )
    }
    assert list(position.values()) == sorted(position.values()), position


def test_the_upload_runs_in_the_chosen_index_environment_by_trusted_publishing(
    workflow,
):
    publish = workflow["jobs"]["publish"]
    assert publish["environment"]["name"] == "${{ inputs.index }}"
    assert publish["permissions"] == {"id-token": "write"}
    assert "secrets." not in yaml.safe_dump(publish)
    assert sum("pypa/gh-action-pypi-publish@" in s for s in _steps(publish)) == 2


def test_the_tags_and_the_dataset_push_wait_for_the_release_approval(workflow):
    release = workflow["jobs"]["release"]
    assert release["environment"] == "release"
    assert "inputs.index == 'pypi'" in release["if"]
    assert release["needs"] == ["plan", "publish"]


def test_the_dataset_push_keeps_both_keys(workflow):
    """The sign-off in this file, the approval key from the environment's settings."""
    push = next(
        s
        for s in workflow["jobs"]["release"]["steps"]
        if "export_packs.py" in s.get("run", "") and " --push " in s.get("run", "")
    )
    assert "--governance-signoff CORE-1502" in push["run"]
    assert "--packs-manifest" in push["run"]
    assert (
        push["env"]["LEGESHER_HF_PUSH_APPROVED"]
        == "${{ vars.LEGESHER_HF_PUSH_APPROVED }}"
    )
    text = WORKFLOW.read_text(encoding="utf-8")
    assert "LEGESHER_HF_PUSH_APPROVED=1" not in text
    assert (
        "LEGESHER_HF_PUSH_APPROVED: 1" not in text
        and "LEGESHER_HF_PUSH_APPROVED: '1'" not in text
    )


def test_no_job_restores_a_cache(workflow):
    for name, job in workflow["jobs"].items():
        for step in job["steps"]:
            if "setup-uv" in str(step.get("uses", "")):
                assert step["with"]["enable-cache"] is False, name


def test_the_release_is_announced_only_after_the_install_checks_out(workflow):
    announce = workflow["jobs"]["announce"]
    assert announce["needs"] == ["plan", "verify"]
    assert "needs.verify.result == 'success'" in announce["if"]
    assert "--latest=false" in announce["steps"][-1]["run"]


def test_the_push_is_checked_before_anything_is_tagged(workflow):
    """A run that tags and then cannot push would leave the release half done."""
    steps = workflow["jobs"]["release"]["steps"]
    names = [step.get("name", "") for step in steps]
    check = names.index("Check the dataset push can run")
    assert (
        check
        < names.index("Tag the release commit")
        < names.index("Push the dataset revision")
    )
    assert steps[check]["env"] == next(
        step["env"] for step in steps if step.get("name") == "Push the dataset revision"
    )


def test_the_plan_runs_the_keyless_push_refusals_before_the_upload(workflow):
    step = next(
        step
        for step in workflow["jobs"]["plan"]["steps"]
        if step.get("name") == "Export the dataset revision"
    )
    assert "--check-push" in step["run"]
    assert step["env"]["PUSH_DATASET"] == "${{ steps.plan.outputs.push_dataset }}"


# -- the token, checked before anything is tagged ---------------------------


def _whoami(role: str, scoped: list | None = None) -> dict:
    token: dict = {"role": role}
    if scoped is not None:
        token["fineGrained"] = {"scoped": scoped}
    return {"auth": {"accessToken": token}}


def _scope(name: str, *permissions: str) -> dict:
    return {"entity": {"name": name}, "permissions": list(permissions)}


KEYS = {"HF_TOKEN": "hf_x", "LEGESHER_HF_PUSH_APPROVED": "1"}


@pytest.mark.parametrize(
    "answer",
    [
        _whoami("write"),
        _whoami(
            "fineGrained", [_scope(rp.DATASET_REPO, "repo.content.read", "repo.write")]
        ),
        _whoami("fineGrained", [_scope(rp.DATASET_OWNER, "repo.write")]),
    ],
)
def test_a_token_that_can_write_the_dataset_passes(answer):
    rp.check_hub_token(KEYS, fetch=lambda: answer)


@pytest.mark.parametrize(
    "answer, problem",
    [
        (_whoami("read"), "read-only"),
        (
            _whoami("fineGrained", [_scope(rp.DATASET_REPO, "repo.content.read")]),
            "no write",
        ),
        (
            _whoami("fineGrained", [_scope("legesher/language-corpus", "repo.write")]),
            "no write",
        ),
        (_whoami("fineGrained", []), "no write"),
        (
            _whoami(
                "fineGrained",
                [_scope(rp.DATASET_REPO, "repo.content.read", "discussion.write")],
            ),
            "no write",
        ),
        (
            _whoami(
                "fineGrained", [_scope(rp.DATASET_OWNER, "inference.endpoints.write")]
            ),
            "no write",
        ),
    ],
)
def test_a_token_that_cannot_write_the_dataset_stops_the_run_before_tagging(
    answer, problem
):
    with pytest.raises(rp.ReleaseRefused, match=f"{problem}.*nothing was tagged"):
        rp.check_hub_token(KEYS, fetch=lambda: answer)


@pytest.mark.parametrize(
    "environ",
    [
        {"HF_TOKEN": "hf_x"},
        {"HF_TOKEN": "hf_x", "LEGESHER_HF_PUSH_APPROVED": "true"},
        {"HF_TOKEN": "", "LEGESHER_HF_PUSH_APPROVED": "1"},
    ],
)
def test_a_missing_key_stops_the_run_before_the_hub_is_asked(environ):
    with pytest.raises(rp.ReleaseRefused, match="no dataset token or no approval key"):
        rp.check_hub_token(environ, fetch=lambda: pytest.fail("the Hub was asked"))


def test_a_token_the_hub_refuses_stops_the_run():
    import urllib.error

    def refused():
        raise urllib.error.HTTPError("https://huggingface.co", 401, "no", {}, None)

    with pytest.raises(rp.ReleaseRefused, match="refused the token"):
        rp.check_hub_token(KEYS, fetch=refused)


def test_the_token_check_is_the_scripts_and_stops_the_job(workflow):
    step = next(
        step
        for step in workflow["jobs"]["release"]["steps"]
        if step.get("name") == "Check the dataset push can run"
    )
    assert step["run"].strip() == "python3 scripts/release_packs.py check-hub-token"
    assert "continue-on-error" not in step
    assert "HF_TOKEN" not in step["run"], "the token stays out of the command line"


@pytest.fixture
def tag_step(workflow, tmp_path):
    """The workflow's tag step, run in a repository made here.

    A stand-in ``git`` first on PATH records each push and passes every other
    command to the real one, so the step runs as written and pushes nothing.
    """
    script = next(
        step["run"]
        for step in workflow["jobs"]["release"]["steps"]
        if step.get("name") == "Tag the release commit"
    )
    real_git = shutil.which("git")
    if real_git is None or shutil.which("bash") is None:  # pragma: no cover
        pytest.skip("needs git and bash")
    repo = tmp_path / "repo"
    repo.mkdir()
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    pushed = tmp_path / "pushed"
    stand_in = bin_dir / "git"
    stand_in.write_text(
        "#!/bin/bash\n"
        f'if [ "$1" = push ]; then echo "$@" >> "{pushed}"; exit 0; fi\n'
        f'exec "{real_git}" "$@"\n',
        encoding="utf-8",
    )
    stand_in.chmod(0o755)

    def git(*args: str) -> str:
        return subprocess.run(
            [
                real_git,
                "-c",
                "user.name=t",
                "-c",
                "user.email=t@example.invalid",
                *args,
            ],
            cwd=repo,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()

    git("init", "-q")
    git("commit", "-q", "--allow-empty", "-m", "one")
    first = git("rev-parse", "HEAD")
    git("commit", "-q", "--allow-empty", "-m", "two")
    head = git("rev-parse", "HEAD")

    def run(tag_dataset: bool = True) -> tuple[int, list[str], str]:
        result = subprocess.run(
            ["bash", "-e", "-c", script],
            cwd=repo,
            capture_output=True,
            text=True,
            env={
                "PATH": f"{bin_dir}:/usr/bin:/bin",
                "HOME": str(tmp_path),
                "SHA": head,
                "TAG": "legesher-packs-v0.1.0",
                "TAG_PACKAGE": "true",
                "DATASET_TAG": "language-packs-v0.6.0",
                "TAG_DATASET": "true" if tag_dataset else "false",
                "RELEASE_TOKEN": "token",
                "REPOSITORY": "owner/repo",
            },
        )
        lines = pushed.read_text().splitlines() if pushed.exists() else []
        if pushed.exists():
            pushed.unlink()
        return result.returncode, lines, result.stdout + result.stderr

    return run, git, first, head


def test_the_tag_step_tags_the_commit_and_pushes_both_tags_at_once(tag_step):
    run, git, _, head = tag_step
    code, pushes, output = run()
    assert code == 0, output
    assert len(pushes) == 1 and "--atomic" in pushes[0]
    assert "refs/tags/legesher-packs-v0.1.0" in pushes[0]
    assert "refs/tags/language-packs-v0.6.0" in pushes[0]
    assert git("rev-parse", "legesher-packs-v0.1.0^{commit}") == head


def test_a_rerun_keeps_the_tags_already_on_the_commit(tag_step):
    run, git, _, head = tag_step
    git("tag", "legesher-packs-v0.1.0", head)
    code, pushes, output = run()
    assert code == 0, output
    assert pushes == [
        "push --atomic https://x-access-token:token@github.com/owner/repo.git "
        "refs/tags/language-packs-v0.6.0"
    ]
    # Both tags are on the commit now: a second re-run pushes nothing.
    code, pushes, output = run()
    assert code == 0 and pushes == [], output


def test_a_tag_on_another_commit_stops_the_step_and_pushes_nothing(tag_step):
    run, git, first, head = tag_step
    git("tag", "language-packs-v0.6.0", first)
    code, pushes, output = run()
    assert code == 1 and pushes == []
    assert f"language-packs-v0.6.0 already names {first}, not {head}" in output


# -- a re-run after a push that landed --------------------------------------


FILES = {"data/vocabulary.parquet": "1", "README.md": "2"}


@pytest.fixture
def pushed_work(tmp_path) -> Path:
    work = tmp_path / "work"
    (work / "export").mkdir(parents=True)
    _plan_file(work, version="0.1.0")
    (work / "manifest.json").write_text(
        json.dumps({"version": "0.1.0", "fingerprint": "sha256:f"}), encoding="utf-8"
    )
    (work / "export" / "manifest.json").write_text(
        json.dumps({"files": FILES}), encoding="utf-8"
    )
    return work


def _on_hub(**overrides) -> dict:
    revision = {
        "version": "0.6.0",
        "legesher_packs": {"version": "0.1.0", "fingerprint": "sha256:f"},
        "files": dict(FILES),
    }
    revision.update(overrides)
    return revision


def test_a_revision_the_hub_holds_for_this_build_is_not_pushed_again(pushed_work):
    net = FakeNet()
    assert rp.dataset_pushed(pushed_work, net) is False
    net.put_hub_tags({"language-packs-v0.6.0": "c" * 40})
    net.put_hub("language-packs-v0.6.0", _on_hub())
    assert rp.dataset_pushed(pushed_work, net) is True


@pytest.mark.parametrize(
    "revision, problem",
    [
        (_on_hub(version="0.5.0"), "states version 0.5.0, not DATASET_VERSION 0.6.0"),
        (
            _on_hub(legesher_packs={"version": "0.1.0", "fingerprint": "sha256:g"}),
            "pairs with",
        ),
        (
            _on_hub(files={**FILES, "data/vocabulary.parquet": "9"}),
            "holds other files than the planned export: data/vocabulary.parquet",
        ),
        (
            _on_hub(files={**FILES, "data/extra.parquet": "3"}),
            "holds other files than the planned export: data/extra.parquet",
        ),
    ],
)
def test_another_revision_under_the_tag_is_refused(pushed_work, revision, problem):
    net = FakeNet()
    net.put_hub_tags({"language-packs-v0.6.0": "c" * 40})
    net.put_hub("language-packs-v0.6.0", revision)
    with pytest.raises(rp.ReleaseRefused, match=re.escape(problem)):
        rp.dataset_pushed(pushed_work, net)


def test_a_record_without_the_planned_export_is_refused_by_name(pushed_work):
    (pushed_work / "export" / "manifest.json").unlink()
    net = FakeNet()
    net.put_hub_tags({"language-packs-v0.6.0": "c" * 40})
    net.put_hub("language-packs-v0.6.0", _on_hub())
    with pytest.raises(rp.ReleaseRefused, match="no planned export manifest"):
        rp.dataset_pushed(pushed_work, net)


def test_the_push_steps_wait_on_whether_the_hub_holds_the_revision(workflow):
    steps = workflow["jobs"]["release"]["steps"]
    names = [step.get("name", "") for step in steps]
    read = names.index("Read whether the Hub holds this revision")
    for name in (
        "Check the export equals the planned one",
        "Push the dataset revision",
    ):
        assert names.index(name) > read
        assert "steps.hub.outputs.pushed != 'true'" in steps[names.index(name)]["if"]


# -- verify, when the package was published by an earlier run ---------------


@needs_clean_tree
@pytest.mark.parametrize("tag_package, refused", [(True, True), (False, False)])
def test_a_published_package_is_compared_by_what_the_release_shares(
    work, installed, tag_package, refused
):
    """A resumed release must be this build; a dataset-only one, these files."""
    _plan_file(
        work,
        sha=_head(),
        version=HOOK_VERSION,
        publish_package=False,
        tag_package=tag_package,
    )
    fingerprint = json.loads((work / "manifest.json").read_text())["fingerprint"]
    manifest = json.loads((installed / "manifest.json").read_text())
    manifest["dataset_revision"] = "language-packs-v0.5.0"
    (installed / "manifest.json").write_text(json.dumps(manifest))
    net = FakeNet()
    net.put_hub(
        "language-packs-v0.6.0",
        {
            "version": "0.6.0",
            "legesher_packs": {"version": HOOK_VERSION, "fingerprint": fingerprint},
        },
    )
    net.put_hub_tags({"language-packs-v0.6.0": "c" * 40})
    if refused:
        with pytest.raises(rp.ReleaseRefused, match="states another dataset_revision"):
            rp.verify(work, installed, net)
    else:
        rp.verify(work, installed, net)
