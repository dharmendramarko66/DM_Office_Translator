"""History और favourites के tests (v3.17.0)।"""

import io
import json
import sys

from conftest import STABLE_DIR

sys.path.insert(0, str(STABLE_DIR))

import translation_history as th  # noqa: E402


def test_add_and_load_newest_first(tmp_path):
    th.add_entry("Ram", "राम", "E2H", data_dir=str(tmp_path), when="2026-12-17T10:00:00")
    th.add_entry("Sita", "सीता", "E2H", data_dir=str(tmp_path), when="2026-12-17T10:01:00")

    entries = th.load_entries(str(tmp_path))
    assert [entry["src"] for entry in entries] == ["Sita", "Ram"]


def test_same_pair_moves_to_top_without_duplicate(tmp_path):
    th.add_entry("Ram", "राम", "E2H", data_dir=str(tmp_path), when="1")
    th.add_entry("Sita", "सीता", "E2H", data_dir=str(tmp_path), when="2")
    th.add_entry("Ram", "राम", "E2H", data_dir=str(tmp_path), when="3")

    entries = th.load_entries(str(tmp_path))
    assert len(entries) == 2
    assert entries[0]["src"] == "Ram"


def test_empty_or_identical_translation_not_saved(tmp_path):
    assert th.add_entry("", "राम", data_dir=str(tmp_path)) is None
    assert th.add_entry("Ram", "Ram", data_dir=str(tmp_path)) is None
    assert th.load_entries(str(tmp_path)) == []


def test_prune_keeps_limit_and_favourites(tmp_path):
    for index in range(5):
        th.add_entry(f"w{index}", f"अ{index}", data_dir=str(tmp_path),
                     when=str(index), limit=100)

    favourite = th.load_entries(str(tmp_path))[-1]
    th.toggle_favourite(favourite["id"], str(tmp_path))

    for index in range(5, 12):
        th.add_entry(f"w{index}", f"अ{index}", data_dir=str(tmp_path),
                     when=str(index), limit=3)

    entries = th.load_entries(str(tmp_path))
    ordinary = [entry for entry in entries if not entry.get("fav")]
    assert len(ordinary) == 3
    assert any(entry["id"] == favourite["id"] for entry in entries)


def test_toggle_favourite_twice(tmp_path):
    entry = th.add_entry("Ram", "राम", data_dir=str(tmp_path), when="1")
    assert th.toggle_favourite(entry["id"], str(tmp_path)) is True
    assert len(th.favourites(str(tmp_path))) == 1
    assert th.toggle_favourite(entry["id"], str(tmp_path)) is False
    assert th.favourites(str(tmp_path)) == []
    assert th.toggle_favourite("missing-id", str(tmp_path)) is None


def test_search_both_sides(tmp_path):
    th.add_entry("District Court", "जिला न्यायालय", data_dir=str(tmp_path), when="1")
    th.add_entry("Tehsil", "तहसील", data_dir=str(tmp_path), when="2")

    assert len(th.search("court", str(tmp_path))) == 1
    assert len(th.search("तहसील", str(tmp_path))) == 1
    assert len(th.search("", str(tmp_path))) == 2
    assert th.search("zzz", str(tmp_path)) == []


def test_clear_keeps_favourites(tmp_path):
    one = th.add_entry("Ram", "राम", data_dir=str(tmp_path), when="1")
    th.add_entry("Sita", "सीता", data_dir=str(tmp_path), when="2")
    th.toggle_favourite(one["id"], str(tmp_path))

    kept = th.clear(str(tmp_path))
    assert kept == 1
    assert th.load_entries(str(tmp_path))[0]["src"] == "Ram"

    assert th.clear(str(tmp_path), keep_favourites=False) == 0
    assert th.load_entries(str(tmp_path)) == []


def test_stats_counts_directions(tmp_path):
    th.add_entry("Ram", "राम", "E2H", data_dir=str(tmp_path), when="1")
    th.add_entry("सीता", "Sita", "H2E", data_dir=str(tmp_path), when="2")
    one = th.add_entry("Gaya", "गया", "E2H", data_dir=str(tmp_path), when="3")
    th.toggle_favourite(one["id"], str(tmp_path))

    stats = th.stats(str(tmp_path))
    assert stats["total"] == 3
    assert stats["e2h"] == 2 and stats["h2e"] == 1
    assert stats["favourites"] == 1


def test_corrupt_file_returns_empty_without_deleting(tmp_path):
    path = th.history_path(str(tmp_path))
    with io.open(path, "w", encoding="utf-8") as handle:
        handle.write("{not json")
    assert th.load_entries(str(tmp_path)) == []
    assert io.open(path, encoding="utf-8").read() == "{not json"


def test_file_is_valid_json_list(tmp_path):
    th.add_entry("Ram", "राम", data_dir=str(tmp_path), when="1")
    with io.open(th.history_path(str(tmp_path)), encoding="utf-8") as handle:
        data = json.load(handle)
    assert isinstance(data, list) and data[0]["src"] == "Ram"
