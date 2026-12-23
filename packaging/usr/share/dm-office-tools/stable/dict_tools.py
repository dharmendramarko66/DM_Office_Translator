#!/usr/bin/env python3
# =========================================================
# DM Office Translator — Dictionary tools (v3.18.0)
#
# Dictionary Manager के वे काम जो GTK से अलग, सीधे test किए जा सकते हैं:
#   • खोज (key / value / दोनों में)
#   • खोजें और बदलें (एक साथ कई प्रविष्टियों में)
#   • आँकड़े (कुल, खाली अर्थ, दोहरे अर्थ, सबसे लंबा शब्द…)
#   • CSV में निर्यात (Excel में देवनागरी ठीक दिखे — utf-8-sig)
#
# `dictionary` हमेशा {key: value} dict होती है।
# =========================================================

import csv
import io
import os

__all__ = [
    "duplicates_by_value",
    "export_csv",
    "find_entries",
    "preview_replace",
    "replace_in_entries",
    "statistics",
]


def _matches(haystack, needle, case_sensitive):
    if not case_sensitive:
        return needle.lower() in str(haystack).lower()
    return needle in str(haystack)


def find_entries(dictionary, query, field="both", case_sensitive=False, limit=200):
    """dictionary में खोजें — [(key, value), …]"""
    query = (query or "").strip()
    if not query:
        return []

    found = []
    for key, value in dictionary.items():
        hit = False
        if field in ("key", "both") and _matches(key, query, case_sensitive):
            hit = True
        elif field in ("value", "both") and _matches(value, query, case_sensitive):
            hit = True
        if hit:
            found.append((key, value))
            if len(found) >= limit:
                break
    return found


def preview_replace(dictionary, query, replacement, field="value",
                    case_sensitive=False):
    """कितनी प्रविष्टियाँ बदलेंगी — बिना कुछ बदले।"""
    return len(_collect_changes(dictionary, query, replacement, field, case_sensitive))


def _collect_changes(dictionary, query, replacement, field, case_sensitive):
    query = (query or "").strip()
    if not query:
        return []
    replacement = replacement if replacement is not None else ""

    changes = []
    for key, value in dictionary.items():
        new_key, new_value = key, value
        if field in ("key", "both") and _matches(key, query, case_sensitive):
            new_key = _sub(key, query, replacement, case_sensitive)
        if field in ("value", "both") and _matches(value, query, case_sensitive):
            new_value = _sub(value, query, replacement, case_sensitive)
        if (new_key, new_value) != (key, value):
            changes.append((key, new_key, value, new_value))
    return changes


def _sub(text, query, replacement, case_sensitive):
    if not case_sensitive:
        # केस-रहित बदलाव, पर बाकी अक्षर जैसे थे वैसे
        result = []
        source = str(text)
        low_source, low_query = source.lower(), query.lower()
        index = 0
        while True:
            found = low_source.find(low_query, index)
            if found < 0:
                result.append(source[index:])
                break
            result.append(source[index:found])
            result.append(replacement)
            index = found + len(low_query)
        return "".join(result)
    return str(text).replace(query, replacement)


def replace_in_entries(dictionary, query, replacement, field="value",
                       case_sensitive=False):
    """खोजें और बदलें — (नई dictionary, बदलावों की सूची)।

    बदलाव: [(पुरानी key, नई key, पुराना अर्थ, नया अर्थ), …]
    """
    changes = _collect_changes(dictionary, query, replacement, field, case_sensitive)
    if not changes:
        return dict(dictionary), []

    updated = dict(dictionary)
    for old_key, new_key, _old_value, new_value in changes:
        if new_key != old_key:
            updated.pop(old_key, None)
        updated[new_key] = new_value
    return updated, changes


def duplicates_by_value(dictionary):
    """एक ही अर्थ पर टिके कई शब्द — {अर्थ: [key, key…]}"""
    grouped = {}
    for key, value in dictionary.items():
        value = str(value).strip()
        if not value:
            continue
        grouped.setdefault(value, []).append(key)
    return {value: keys for value, keys in grouped.items() if len(keys) > 1}


def statistics(dictionary, categories=None, blocked=()):
    """Manager की "आँकड़े" विंडो के लिए सारांश।"""
    blocked = set(blocked or ())
    entries = {k: v for k, v in dictionary.items() if k not in blocked}

    empty_values = [key for key, value in entries.items() if not str(value).strip()]
    lengths = [len(key) for key in entries]
    duplicates = duplicates_by_value(entries)

    by_category = {}
    for key in entries:
        category = (categories or {}).get(key) or "अन्य"
        by_category[category] = by_category.get(category, 0) + 1

    longest = max(entries, key=len) if entries else ""

    return {
        "total": len(entries),
        "empty_values": len(empty_values),
        "empty_keys": empty_values[:20],
        "duplicate_groups": len(duplicates),
        "duplicate_words": sum(len(keys) for keys in duplicates.values()),
        "longest_key": longest,
        "longest_length": len(longest),
        "average_length": round(sum(lengths) / len(lengths), 1) if lengths else 0,
        "by_category": dict(sorted(by_category.items(), key=lambda item: -item[1])),
        "blocked": len(blocked),
    }


def export_csv(dictionary, path, direction="E2H", header=True):
    """dictionary को CSV में लिखें; पहला कॉलम मूल शब्द, दूसरा अर्थ।"""
    parent = os.path.dirname(os.path.abspath(path))
    if parent:
        os.makedirs(parent, exist_ok=True)

    first = "English" if str(direction).upper() != "H2E" else "Hindi"
    second = "Hindi" if str(direction).upper() != "H2E" else "English"

    with io.open(path, "w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        if header:
            writer.writerow([first, second])
        for key in sorted(dictionary, key=lambda item: str(item).lower()):
            writer.writerow([key, dictionary[key]])
    return path
