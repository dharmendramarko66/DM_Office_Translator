"""v3.8.72 — लाल (unknown) शब्दों की पहचान की जाँच, बिना display के।"""

import io
import os
import re

APP_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "stable",
    "dm_office_app.py",
)


def find_spans(text, unknown_words):
    """dm_office_app.find_unknown_spans जैसा ही तर्क (GTK के बिना)।"""
    if not text or not unknown_words:
        return []
    lowered = {w.strip().lower() for w in unknown_words if w and w.strip()}
    spans = []
    for match in re.finditer(r"[^\s]+", text):
        clean = match.group(0).strip(".,;:!?()[]\"'।").lower()
        if clean and clean in lowered:
            spans.append((match.start(), match.end()))
    return spans


def test_method_exists_in_app():
    source = io.open(APP_PATH, encoding="utf-8").read()
    assert "def find_unknown_spans" in source
    assert "buffer.get_tag_table().lookup" in source


def test_devanagari_words_are_found():
    text = "राम कसम दिल्ली सरकर"
    spans = find_spans(text, ["कसम", "सरकर"])
    found = [text[a:b] for a, b in spans]
    assert found == ["कसम", "सरकर"]


def test_capitalised_words_match():
    text = "Ram Kasam Delhi"
    assert [text[a:b] for a, b in find_spans(text, ["kasam"])] == ["Kasam"]


def test_punctuation_is_ignored():
    text = "कसम, सरकर।"
    found = [text[a:b] for a, b in find_spans(text, ["कसम", "सरकर"])]
    assert found == ["कसम,", "सरकर।"]
