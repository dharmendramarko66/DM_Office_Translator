#!/usr/bin/env python3
# =========================================================
# DM Office Translator — History & Favourites (v3.17.0)
#
# हर सफल अनुवाद यहाँ सहेजा जाता है (सिर्फ़ इस मशीन पर, कोई network नहीं):
#   ~/.dm_office_tools/history.json
#
#   • नई प्रविष्टि सबसे ऊपर
#   • पुरानी प्रविष्टियाँ अपने आप हटती हैं (HISTORY_LIMIT)
#   • ★ लगाई गई (favourite) प्रविष्टियाँ कभी नहीं हटतीं
#   • लिखते समय temp फ़ाइल + os.replace — बीच में बिजली जाए तो भी
#     history खराब नहीं होती
# =========================================================

import hashlib
import io
import json
import os
import tempfile
from datetime import datetime

__all__ = [
    "HISTORY_LIMIT",
    "add_entry",
    "clear",
    "entry_id",
    "favourites",
    "history_path",
    "load_entries",
    "prune",
    "search",
    "stats",
    "toggle_favourite",
]

HISTORY_LIMIT = 300
MAX_TEXT_CHARS = 4000


def _default_dir():
    return os.path.join(os.path.expanduser("~"), ".dm_office_tools")


def history_path(data_dir=None):
    return os.path.join(data_dir or _default_dir(), "history.json")


def entry_id(source, result, timestamp=None):
    """एक ही अनुवाद दो बार सहेजा न जाए — इसलिए स्थिर id।"""
    stamp = timestamp or ""
    raw = f"{stamp}|{source}|{result}".encode("utf-8")
    return hashlib.sha1(raw).hexdigest()[:16]


def _read(data_dir=None):
    path = history_path(data_dir)
    if not os.path.isfile(path):
        return []
    try:
        with io.open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (ValueError, OSError):
        # खराब फ़ाइल — खाली सूची से शुरू करें, पर उसे मिटाएँ नहीं
        return []
    if isinstance(data, dict):
        data = data.get("entries", [])
    if not isinstance(data, list):
        return []
    return [entry for entry in data if isinstance(entry, dict)]


def _write(entries, data_dir=None):
    path = history_path(data_dir)
    directory = os.path.dirname(path)
    os.makedirs(directory, exist_ok=True)
    handle = tempfile.NamedTemporaryFile(
        "w", encoding="utf-8", dir=directory, prefix=".history_", suffix=".tmp",
        delete=False,
    )
    try:
        with handle as stream:
            json.dump(entries, stream, ensure_ascii=False, indent=1)
        os.replace(handle.name, path)
    except Exception:
        try:
            os.unlink(handle.name)
        except OSError:
            pass
        raise
    return path


def prune(entries, limit=HISTORY_LIMIT):
    """पुरानी गैर-पसंदीदा प्रविष्टियाँ हटाएँ; ★ वाली हमेशा बचें।"""
    if limit <= 0:
        return [entry for entry in entries if entry.get("fav")]
    kept = []
    ordinary = 0
    for entry in entries:          # नई पहले
        if entry.get("fav"):
            kept.append(entry)
            continue
        ordinary += 1
        if ordinary <= limit:
            kept.append(entry)
    return kept


def add_entry(source, result, direction="E2H", data_dir=None,
              limit=HISTORY_LIMIT, when=None):
    """नया अनुवाद सहेजें; वही जोड़ा दोबारा आए तो तारीख़ अपडेट हो जाए।"""
    source = (source or "").strip()
    result = (result or "").strip()
    if not source or not result or source == result:
        return None

    stamp = when or datetime.now().isoformat(timespec="seconds")
    entry = {
        "id": entry_id(source[:MAX_TEXT_CHARS], result[:MAX_TEXT_CHARS], stamp),
        "ts": stamp,
        "dir": "H2E" if str(direction).upper() == "H2E" else "E2H",
        "src": source[:MAX_TEXT_CHARS],
        "dst": result[:MAX_TEXT_CHARS],
        "fav": False,
    }

    entries = _read(data_dir)
    # वही जोड़ा पहले से है → उसे ऊपर लाएँ, fav बना रहे
    for existing in entries:
        if existing.get("src") == entry["src"] and existing.get("dst") == entry["dst"] \
                and existing.get("dir") == entry["dir"]:
            entry["fav"] = bool(existing.get("fav"))
            entry["id"] = existing.get("id") or entry["id"]
            entries.remove(existing)
            break

    entries.insert(0, entry)
    entries = prune(entries, limit)
    _write(entries, data_dir)
    return entry


def load_entries(data_dir=None, limit=None, direction=None, only_favourites=False):
    """नई पहले; छाँटने के विकल्प साथ।"""
    entries = _read(data_dir)
    if direction:
        wanted = str(direction).upper()
        entries = [entry for entry in entries if entry.get("dir") == wanted]
    if only_favourites:
        entries = [entry for entry in entries if entry.get("fav")]
    if limit is not None:
        entries = entries[:limit]
    return entries


def favourites(data_dir=None):
    return load_entries(data_dir, only_favourites=True)


def toggle_favourite(item_id, data_dir=None):
    """★ चालू/बंद; नई स्थिति (True/False) या None लौटाता है।"""
    entries = _read(data_dir)
    for entry in entries:
        if entry.get("id") == item_id:
            entry["fav"] = not bool(entry.get("fav"))
            _write(entries, data_dir)
            return entry["fav"]
    return None


def search(query, data_dir=None, limit=50):
    """src/dst में केस-रहित खोज।"""
    query = (query or "").strip().lower()
    if not query:
        return load_entries(data_dir, limit=limit)
    found = []
    for entry in _read(data_dir):
        if query in str(entry.get("src", "")).lower() \
                or query in str(entry.get("dst", "")).lower():
            found.append(entry)
            if len(found) >= limit:
                break
    return found


def clear(data_dir=None, keep_favourites=True):
    """history खाली करें; ★ वाली रखें (या keep_favourites=False से सब)।"""
    entries = _read(data_dir)
    if keep_favourites:
        entries = [entry for entry in entries if entry.get("fav")]
    else:
        entries = []
    _write(entries, data_dir)
    return len(entries)


def stats(data_dir=None):
    entries = _read(data_dir)
    counts = {"E2H": 0, "H2E": 0}
    for entry in entries:
        counts[entry.get("dir", "E2H")] = counts.get(entry.get("dir", "E2H"), 0) + 1
    return {
        "total": len(entries),
        "e2h": counts.get("E2H", 0),
        "h2e": counts.get("H2E", 0),
        "favourites": sum(1 for entry in entries if entry.get("fav")),
        "newest": entries[0]["ts"] if entries else None,
    }
