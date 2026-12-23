"""Dictionary tools के tests (v3.18.0) — खोज, बदलें, आँकड़े, CSV।"""

import csv
import io
import sys

from conftest import STABLE_DIR

sys.path.insert(0, str(STABLE_DIR))

import dict_tools as dt  # noqa: E402

SAMPLE = {
    "Court": "न्यायालय",
    "District Court": "जिला न्यायालय",
    "Tehsil": "तहसील",
    "Empty": "",
    "Office": "कार्यालय",
}


# ---------------------------------------------------------
# खोज
# ---------------------------------------------------------
def test_find_in_key():
    found = dt.find_entries(SAMPLE, "court", field="key")
    assert [key for key, _ in found] == ["Court", "District Court"]


def test_find_in_value():
    found = dt.find_entries(SAMPLE, "न्यायालय", field="value")
    assert len(found) == 2


def test_find_both_and_empty_query():
    assert len(dt.find_entries(SAMPLE, "कार्यालय", field="both")) == 1
    assert dt.find_entries(SAMPLE, "   ") == []


def test_find_case_sensitive_option():
    assert dt.find_entries(SAMPLE, "court", case_sensitive=True) == []


# ---------------------------------------------------------
# खोजें और बदलें
# ---------------------------------------------------------
def test_preview_replace_counts_without_change():
    count = dt.preview_replace(SAMPLE, "Court", "Adalat", field="key")
    assert count == 2
    assert SAMPLE["Court"] == "न्यायालय"          # मूल नहीं बदली


def test_replace_in_values():
    updated, changes = dt.replace_in_entries(SAMPLE, "न्यायालय", "अदालत", field="value")
    assert updated["Court"] == "अदालत"
    assert updated["District Court"] == "जिला अदालत"
    assert len(changes) == 2
    assert SAMPLE["Court"] == "न्यायालय"          # मूल dict अछूती


def test_replace_in_keys():
    updated, changes = dt.replace_in_entries(SAMPLE, "Court", "Adalat", field="key")
    assert "Adalat" in updated and "District Adalat" in updated
    assert "Court" not in updated
    assert len(changes) == 2


def test_replace_case_insensitive_keeps_other_letters():
    updated, _ = dt.replace_in_entries(
        {"District COURT": "जिला"}, "court", "Adalat", field="key", case_sensitive=False
    )
    assert updated["District Adalat"] == "जिला"


def test_replace_nothing_found_returns_copy():
    updated, changes = dt.replace_in_entries(SAMPLE, "zzz", "yyy")
    assert changes == []
    assert updated == SAMPLE and updated is not SAMPLE


def test_replace_with_empty_string():
    updated, _ = dt.replace_in_entries({"Court": "न्यायालय"}, "Court", "", field="key")
    assert updated == {"": "न्यायालय"}


# ---------------------------------------------------------
# दोहरे अर्थ
# ---------------------------------------------------------
def test_duplicates_by_value():
    dupes = dt.duplicates_by_value({"A": "एक", "B": "एक", "C": "दो", "D": ""})
    assert dupes == {"एक": ["A", "B"]}


# ---------------------------------------------------------
# आँकड़े
# ---------------------------------------------------------
def test_statistics_basics():
    stats = dt.statistics(SAMPLE, categories={"Court": "न्याय", "Tehsil": "प्रशासन"})
    assert stats["total"] == 5
    assert stats["empty_values"] == 1
    assert stats["longest_key"] == "District Court"
    assert stats["longest_length"] == 14
    assert stats["by_category"]["अन्य"] == 3
    assert stats["blocked"] == 0


def test_statistics_ignores_blocked():
    stats = dt.statistics(SAMPLE, blocked={"Court"})
    assert stats["total"] == 4
    assert stats["blocked"] == 1


def test_statistics_duplicates_and_empty_dict():
    stats = dt.statistics({"A": "एक", "B": "एक"})
    assert stats["duplicate_groups"] == 1
    assert stats["duplicate_words"] == 2

    empty = dt.statistics({})
    assert empty["total"] == 0 and empty["average_length"] == 0


# ---------------------------------------------------------
# CSV निर्यात
# ---------------------------------------------------------
def test_export_csv_utf8_sig_and_sorted(tmp_path):
    path = tmp_path / "dict.csv"
    dt.export_csv({"Tehsil": "तहसील", "Court": "न्यायालय"}, str(path), "E2H")

    assert path.read_bytes().startswith(b"\xef\xbb\xbf")
    with io.open(str(path), encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.reader(handle))
    assert rows[0] == ["English", "Hindi"]
    assert rows[1] == ["Court", "न्यायालय"]
    assert rows[2] == ["Tehsil", "तहसील"]


def test_export_csv_h2e_headers(tmp_path):
    path = tmp_path / "dict.csv"
    dt.export_csv({"न्यायालय": "Court"}, str(path), "H2E")
    with io.open(str(path), encoding="utf-8-sig", newline="") as handle:
        assert next(csv.reader(handle)) == ["Hindi", "English"]
