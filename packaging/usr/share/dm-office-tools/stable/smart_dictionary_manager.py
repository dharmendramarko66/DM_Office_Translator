#!/usr/bin/env python3
"""DM Office Translator — Smart Dictionary Manager (Modern Light/Dark UI + Live App-Sync).

v3.14.0 — Modern UI & Live App-Sync upgrade:
  * Unified modern Light & Dark theme matching DM Office Translator
  * 100% controlled by the main app (live Theme + Language sync via
    direct API and Gio.FileMonitor on ~/.dm_office_tools/ui_theme & ui_language)
  * Clean card layout, segmented controls, modern Gtk.Switch, flat/outline buttons
  * Automatic monochrome SVG/PNG icon loading with Light/Dark switching
  * Full backward compatibility with all v3.1–v3.13 helpers, backups, categories,
    bulk add, duplicate review, undo, and dict_block tombstones
"""

import io
import os
import re
import shutil
import tempfile
import zipfile
from datetime import datetime

try:
    import dict_block
except ImportError:  # pragma: no cover
    dict_block = None

try:
    from soht_version import APP_VERSION
except ImportError:  # direct execution from anywhere
    APP_VERSION = "3.13.4"

E2H_FILENAME = "english_to_hindi_dictionary.txt"
H2E_FILENAME = "hindi_to_english_dictionary.txt"
CATEGORY_FILENAME = "categories.txt"
BLOCKED_FILENAME = "blocked_words.txt"

DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
LATIN_RE = re.compile(r"[A-Za-z]")

# v3.8.59 — सात स्पष्ट श्रेणियाँ (द्विभाषी)
CATEGORIES = [
    "सामान्य शब्द (General Words)",
    "पद और उपाधियां (Designations)",
    "कार्यालय और विभाग (Offices & Departments)",
    "स्थान और पते (Places & Addresses)",
    "व्यक्तिगत नाम और उपनाम (Names & Surnames)",
    "संस्थाएं और बैंक (Institutions & Banks)",
    "संक्षिप्त रूप (Abbreviations/Acronyms)",
]

# पुरानी श्रेणियाँ → नई श्रेणियाँ (पुराने data को बिना नुकसान मिलाने के लिए)
CATEGORY_ALIASES = {
    "General / सामान्य": CATEGORIES[0],
    "Court / न्यायालय": CATEGORIES[2],
    "Police / पुलिस": CATEGORIES[2],
    "Revenue / राजस्व": CATEGORIES[2],
    "Office / कार्यालय": CATEGORIES[2],
    "Village / गाँव": CATEGORIES[3],
    "Names / नाम": CATEGORIES[4],
}

MAX_KEY_LEN = 80
MAX_VALUE_LEN = 120
UNDO_LIMIT = 25
BACKUP_KEEP = 40
PRE_CHANGE_THROTTLE_MINUTES = 5

USER_DATA_DIR = os.path.expanduser("~/.dm_office_tools")
LANG_FILE = os.path.join(USER_DATA_DIR, "ui_language")
THEME_FILE = os.path.join(USER_DATA_DIR, "ui_theme")


# =====================================================================
# Pure helpers — no GTK, so they can be tested on their own
# =====================================================================

def is_devanagari(text):
    """क्या text में देवनागरी अक्षर हैं?"""
    return bool(DEVANAGARI_RE.search(text or ""))


def has_latin(text):
    """क्या text में अंग्रेज़ी (Latin) अक्षर हैं?"""
    return bool(LATIN_RE.search(text or ""))


def detect_direction(key):
    """की के script से dictionary की दिशा तय करें।

    देवनागरी → H2E (Hindi → English)
    Latin    → E2H (English → Hindi)
    दोनों    → None (ambiguous)
    """
    key = (key or "").strip()
    if not key:
        return None

    hindi = is_devanagari(key)
    latin = has_latin(key)

    if hindi and latin:
        return None
    if hindi:
        return "H2E"
    if latin:
        return "E2H"
    return None


def load_pairs(path):
    """`key=value` फ़ाइल पढ़ें (कई encodings आज़माकर)।"""
    if not os.path.exists(path):
        return {}

    encodings = ("utf-8-sig", "utf-8", "utf-16", "latin-1")
    lines = None

    for encoding in encodings:
        try:
            with io.open(path, "r", encoding=encoding) as fh:
                lines = fh.readlines()
            break
        except (UnicodeError, OSError):
            continue

    if lines is None:
        raise IOError(f"फ़ाइल पढ़ी नहीं जा सकी: {path}")

    data = {}
    for line in lines:
        # v3.14.15 — '#' से शुरू होने वाली टिप्पणी पंक्तियाँ छोड़ें (दोनों इंजन जैसा व्यवहार)
        if line.lstrip().startswith("#"):
            continue
        line = line.rstrip("\n")
        if not line.strip() or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if key:
            data[key] = value.strip()
    return data


def write_pairs(path, mapping):
    """Atomically `key=value` फ़ाइल लिखें और replace से पहले read-back से जाँचें।"""
    cleaned = {}
    for raw_key, raw_value in mapping.items():
        key = str(raw_key).replace("\r", " ").replace("\n", " ").strip()
        value = str(raw_value).replace("\r", " ").replace("\n", " ").strip()
        if not key:
            raise ValueError("खाली key सहेजी नहीं जा सकती।")
        if "=" in key:
            raise ValueError(f"Key में '=' चिह्न अनुमत नहीं है: {key}")
        cleaned[key] = value

    directory = os.path.dirname(path) or "."
    os.makedirs(directory, exist_ok=True)
    fd, temp_path = tempfile.mkstemp(
        prefix=".soht_dictionary_", suffix=".tmp",
        dir=directory, text=True,
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as fh:
            for key, value in cleaned.items():
                fh.write(f"{key}={value}\n")
            fh.flush()
            os.fsync(fh.fileno())

        # v3.13.3 — असली फ़ाइल बदलने से पहले अस्थायी फ़ाइल का सत्यापन
        verify = load_pairs(temp_path)
        if len(verify) != len(cleaned):
            raise IOError(
                f"सत्यापन विफल: अपेक्षित {len(cleaned)}, मिला {len(verify)}"
            )

        os.replace(temp_path, path)
        temp_path = None
        return True
    except Exception:
        if temp_path and os.path.exists(temp_path):
            try:
                os.unlink(temp_path)
            except OSError:
                pass
        raise


def find_case_insensitive(dictionary, key):
    """Case की परवाह किए बिना मौजूदा key लौटाएँ (न मिले तो None)।"""
    key = (key or "").strip()
    if not key:
        return None
    if key in dictionary:
        return key
    lowered = key.casefold()
    for existing in dictionary:
        if existing.casefold() == lowered:
            return existing
    return None


def validate_entry(key, value, direction):
    """एक entry की जाँच — समस्याओं की सूची लौटाता है (खाली = ठीक)।"""
    problems = []
    key = (key or "").strip()
    value = (value or "").strip()

    if not key:
        problems.append("Word खाली है।")
    if not value:
        problems.append("Meaning/Translation खाली है।")

    if key and value and key.casefold() == value.casefold():
        problems.append("Word और Meaning एक जैसे हैं — अनुवाद गायब लगता है।")

    if len(key) > MAX_KEY_LEN:
        problems.append(f"Word बहुत लंबा है ({len(key)} अक्षर, अधिकतम {MAX_KEY_LEN})।")
    if len(value) > MAX_VALUE_LEN:
        problems.append(f"Meaning बहुत लंबा है ({len(value)} अक्षर, अधिकतम {MAX_VALUE_LEN})।")

    if direction == "H2E":
        if key and not is_devanagari(key):
            problems.append("Hindi → English dictionary में Word हिन्दी में होना चाहिए।")
        if value and is_devanagari(value):
            problems.append("Hindi → English dictionary में Meaning अंग्रेज़ी में होना चाहिए।")
    elif direction == "E2H":
        if key and is_devanagari(key):
            problems.append("English → Hindi dictionary में Word अंग्रेज़ी में होना चाहिए।")
        if value and not is_devanagari(value):
            problems.append("English → Hindi dictionary में Meaning हिन्दी में होना चाहिए।")

    return problems


def detect_bulk_direction(text):
    """v3.8.97 — एक साथ चिपकाए पाठ की भाषा देखकर दिशा बताएँ।

    शब्द (key) देवनागरी में हों → H2E, लैटिन में हों → E2H, मिले-जुले हों → None।
    """
    devanagari = 0
    latin = 0

    for raw in (text or "").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue

        key = line
        for separator in ("=", "\t", ","):
            if separator in line:
                key = line.split(separator, 1)[0]
                break

        for ch in key:
            if "\u0900" <= ch <= "\u097F":
                devanagari += 1
            elif ch.isalpha():
                latin += 1

    total = devanagari + latin
    if total < 2:
        return None
    if devanagari / total >= 0.6:
        return "H2E"
    if latin / total >= 0.6:
        return "E2H"
    return None


def parse_bulk_text(text, direction):
    """एक साथ कई entries पढ़ें।

    हर पंक्ति: `word=meaning`, `word<TAB>meaning` या `word,meaning`।
    लौटाता है: (pairs, errors) — pairs = [(key, value)], errors = [(line_no, line, कारण)]
    """
    pairs = []
    errors = []

    for number, raw in enumerate((text or "").splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue

        separator = None
        for candidate in ("=", "\t", ","):
            if candidate in line:
                separator = candidate
                break

        if separator is None:
            errors.append((number, raw, "separator (=, Tab या comma) नहीं मिला"))
            continue

        key, value = line.split(separator, 1)
        key, value = key.strip(), value.strip()

        problems = validate_entry(key, value, direction)
        if problems:
            errors.append((number, raw, "; ".join(problems)))
            continue

        pairs.append((key, value))

    return pairs, errors


# ---------------------------------------------------------------
# Categories
# ---------------------------------------------------------------

def categories_path(dict_dir):
    return os.path.join(dict_dir, CATEGORY_FILENAME)


def load_categories(dict_dir):
    """`direction<TAB>key<TAB>category` फ़ाइल पढ़ें → {(direction, key): category}"""
    path = categories_path(dict_dir)
    data = {}
    if not os.path.exists(path):
        return data
    try:
        with io.open(path, "r", encoding="utf-8") as fh:
            for line in fh:
                parts = line.rstrip("\n").split("\t")
                if len(parts) == 3 and parts[1].strip():
                    stored = parts[2].strip()
                    stored = CATEGORY_ALIASES.get(stored, stored)
                    data[(parts[0].strip(), parts[1].strip())] = stored
    except (OSError, UnicodeError):
        pass
    return data


def save_categories(dict_dir, data):
    path = categories_path(dict_dir)
    os.makedirs(dict_dir, exist_ok=True)
    fd, temp_path = tempfile.mkstemp(
        prefix=".soht_categories_", suffix=".tmp", dir=dict_dir, text=True
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as fh:
            for (direction, key), category in sorted(data.items()):
                if category:
                    fh.write(f"{direction}\t{key}\t{category}\n")
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(temp_path, path)
        temp_path = None
    finally:
        if temp_path and os.path.exists(temp_path):
            try:
                os.unlink(temp_path)
            except OSError:
                pass


# ---------------------------------------------------------------
# Backups
# ---------------------------------------------------------------

def backups_dir(data_dir):
    path = os.path.join(data_dir, "backups")
    os.makedirs(path, exist_ok=True)
    return path


def create_backup(dict_dir, data_dir, tag="manual"):
    """दोनों dictionaries (और categories) की एक ZIP backup बनाएँ।"""
    target_dir = backups_dir(data_dir)
    stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    path = os.path.join(target_dir, f"dictionary-backup_{stamp}_{tag}.zip")

    files = [
        os.path.join(dict_dir, E2H_FILENAME),
        os.path.join(dict_dir, H2E_FILENAME),
        categories_path(dict_dir),
        os.path.join(dict_dir, BLOCKED_FILENAME),
    ]

    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for file_path in files:
            if os.path.exists(file_path):
                archive.write(file_path, arcname=os.path.basename(file_path))

    prune_backups(target_dir)
    return path


def prune_backups(target_dir, keep=BACKUP_KEEP):
    backups = sorted(
        (os.path.join(target_dir, name) for name in os.listdir(target_dir)
         if name.startswith("dictionary-backup_") and name.endswith(".zip")),
        key=os.path.getmtime,
    )
    for old in backups[:-keep]:
        try:
            os.remove(old)
        except OSError:
            pass


def list_backups(data_dir):
    target_dir = backups_dir(data_dir)
    items = []
    for name in os.listdir(target_dir):
        if not (name.startswith("dictionary-backup_") and name.endswith(".zip")):
            continue
        path = os.path.join(target_dir, name)
        items.append({
            "path": path,
            "name": name,
            "mtime": os.path.getmtime(path),
            "size": os.path.getsize(path),
        })
    return sorted(items, key=lambda item: item["mtime"], reverse=True)


def restore_backup(zip_path, dict_dir):
    """Backup ZIP से dictionaries, categories और blocked_words atomically वापस लाएँ।"""
    restored = []
    allowed = (E2H_FILENAME, H2E_FILENAME, CATEGORY_FILENAME, BLOCKED_FILENAME)
    os.makedirs(dict_dir, exist_ok=True)
    with zipfile.ZipFile(zip_path) as archive:
        for member in archive.namelist():
            base = os.path.basename(member)
            if base in allowed:
                target = os.path.join(dict_dir, base)
                fd, temp_path = tempfile.mkstemp(
                    prefix=".soht_restore_", suffix=".tmp", dir=dict_dir
                )
                try:
                    with archive.open(member) as src, os.fdopen(fd, "wb") as dst:
                        shutil.copyfileobj(src, dst)
                        dst.flush()
                        os.fsync(dst.fileno())
                    os.replace(temp_path, target)
                    temp_path = None
                finally:
                    if temp_path and os.path.exists(temp_path):
                        try:
                            os.unlink(temp_path)
                        except OSError:
                            pass
                restored.append(base)
    return restored


def export_zip(zip_path, dict_dir):
    """चालू dictionaries को किसी भी जगह ZIP में export करें।"""
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as archive:
        for name in (E2H_FILENAME, H2E_FILENAME, CATEGORY_FILENAME, BLOCKED_FILENAME):
            path = os.path.join(dict_dir, name)
            if os.path.exists(path):
                archive.write(path, arcname=name)
    return zip_path


def last_backup_time(data_dir, tag=None):
    items = list_backups(data_dir)
    for item in items:
        if tag is None or item["name"].endswith(f"_{tag}.zip"):
            return item["mtime"]
    return 0


def daily_backup_if_needed(dict_dir, data_dir):
    """दिन में एक बार अपने आप backup। बनाया गया path या None लौटाएँ।"""
    items = list_backups(data_dir)
    today = datetime.now().strftime("%Y-%m-%d")
    for item in items:
        if f"_{today}_" in item["name"] and item["name"].endswith("_daily.zip"):
            return None
    return create_backup(dict_dir, data_dir, tag=f"{today}_daily")


def import_file(path, dict_dir, direction):
    """txt/csv/zip से entries import करें।

    लौटाता है: (added, updated, skipped, errors)
    """
    texts = []

    if zipfile.is_zipfile(path):
        # v3.14.15 — सिर्फ़ चुनी हुई दिशा की फ़ाइल पढ़ें
        # (विपरीत दिशा और categories.txt कभी parse_bulk_text में न जाएँ)
        wanted = H2E_FILENAME if direction == "H2E" else E2H_FILENAME
        with zipfile.ZipFile(path) as archive:
            for member in archive.namelist():
                if os.path.basename(member) != wanted:
                    continue
                with archive.open(member) as fh:
                    texts.append(fh.read().decode("utf-8", errors="replace"))
    else:
        with io.open(path, "r", encoding="utf-8", errors="replace") as fh:
            texts.append(fh.read())

    target_file = os.path.join(
        dict_dir, H2E_FILENAME if direction == "H2E" else E2H_FILENAME
    )
    dictionary = load_pairs(target_file)

    added = updated = skipped = 0
    errors = []

    for text in texts:
        pairs, problems = parse_bulk_text(text, direction)
        for line_no, line, reason in problems:
            errors.append(f"पंक्ति {line_no}: {reason}")
        for key, value in pairs:
            existing = find_case_insensitive(dictionary, key)
            if existing is None:
                dictionary[key] = value
                added += 1
            elif dictionary[existing] == value:
                skipped += 1
            else:
                dictionary[existing] = value
                updated += 1

            # v3.14.15 — import किया शब्द फिर से चालू हो (blocked list से हटे)
            if dict_block is not None:
                try:
                    dict_block.unblock(direction, existing or key)
                except Exception:
                    pass

    write_pairs(target_file, dictionary)
    return added, updated, skipped, errors


# ---------------------------------------------------------
# App-Sync: Language & Theme readers (pure helpers)
# ---------------------------------------------------------

def current_ui_language():
    """ऐप की चुनी हुई भाषा (hi/en)।"""
    try:
        with io.open(LANG_FILE, encoding="utf-8") as fh:
            code = fh.read().strip().lower()
        if code in ("hi", "en"):
            return code
    except OSError:
        pass
    return "hi"


def current_ui_theme():
    """ऐप की चुनी हुई थीम (light/dark)।"""
    try:
        with io.open(THEME_FILE, encoding="utf-8") as fh:
            mode = fh.read().strip().lower()
        if mode in ("light", "dark"):
            return mode
        if mode == "system":
            try:
                settings = Gtk.Settings.get_default()
                if settings and settings.get_property("gtk-application-prefer-dark-theme"):
                    return "dark"
            except Exception:
                pass
    except OSError:
        pass
    return "light"


def find_assets_dir():
    """assets/ फोल्डर खोजें (स्क्रिप्ट के साथ या ~/.dm_office_tools/assets/)।"""
    script_dir = os.path.dirname(os.path.abspath(__file__))
    candidates = [
        os.path.join(script_dir, "assets"),
        os.path.join(script_dir, "DM_Office_Dictionary_Icons", "assets"),
        os.path.join(USER_DATA_DIR, "assets"),
    ]
    for path in candidates:
        if os.path.isdir(path):
            return path
    return None


# हिन्दी पाठ → अंग्रेज़ी पाठ (भाषा अंग्रेज़ी होने पर यही दिखेगा)
EN_TEXT = {
    "भाषा दिशा": "Language Direction",
    "Auto भाषा पहचान": "Auto-Detect Language",
    "खोज और मोड": "Search & Navigation",
    "नया शब्द जोड़ें": "Add New Word",
    "सुधारें / खोजें / हटाएँ": "Edit / Search / Delete",
    "शब्द खोजें…": "Search word…",
    "श्रेणी:": "Category:",
    "सभी श्रेणियाँ": "All Categories",
    "शब्द विवरण": "Word Details",
    "English Word / Phrase": "English Word / Phrase",
    "Hindi Meaning / Translation": "Hindi Meaning / Translation",
    "Hindi Word / Phrase": "Hindi Word / Phrase",
    "English Meaning / Translation": "English Meaning / Translation",
    "श्रेणी / Category": "Category",
    "जोड़ें / सहेजें": "Add / Save",
    "हटाएँ": "Delete",
    "साफ़ करें": "Clear",
    "डेटा & प्रबंधन": "Data & Management",
    "एक साथ कई शब्द": "Bulk Add",
    "श्रेणी बाँटें": "Auto-Classify",
    "तैयार": "Connected • Ready",
    "शब्द सुधारें / खोजें": "Edit / Search Word",
    "शब्द लिखना शुरू करें — सुझाव अपने आप दिखेंगे":
        "Start typing — suggestions appear automatically",
    "कोई शब्द नहीं मिला": "No word found",
    "Entry ठीक नहीं है": "Entry is not valid",
    "Duplicate शब्द": "Duplicate word",
    "शब्द सुधार दिया गया": "Word updated",
    "शब्द जोड़ दिया गया": "Word added",
    "कोई record नहीं चुना": "No record selected",
    "पहले खोज से कोई शब्द चुनें।": "Choose a word from the search first.",
    "शब्द हटाएँ": "Delete word",
    "शब्द हटा दिया गया": "Word deleted",
    "एक साथ कई शब्द जोड़ें": "Add many words at once",
    "रद्द करें": "Cancel",
    "जोड़ें": "Add",
    "श्रेणी (Category):": "Category:",
    "कुछ जोड़ने को नहीं मिला": "Nothing to add",
    "कोई valid पंक्ति नहीं मिली।": "No valid line found.",
    "श्रेणी बाँटना": "Classify categories",
    "श्रेणी सहेजी नहीं जा सकी": "Category could not be saved",
    "श्रेणी बाँट दी गई": "Categories assigned",
    "शब्द पहले से मौजूद है": "Word already exists",
    "स्किप करें": "Skip",
    "ओवरराइट करें": "Overwrite",
    "सभी स्किप": "Skip all",
    "सभी ओवरराइट": "Overwrite all",
    "Dictionary Import करें": "Import dictionary",
    "Import पूरा": "Import complete",
    "Dictionary Export करें": "Export dictionary",
    "Export पूरा": "Export complete",
    "Backups — देखें / Restore करें": "Backups — view / restore",
    "बंद करें": "Close",
    "चुना Backup Restore करें": "Restore selected backup",
    "अभी Backup बनाएँ": "Create backup now",
    "आकार": "Size",
    "कोई Backup नहीं चुना": "No backup selected",
    "पहले सूची से कोई backup चुनें।": "Choose a backup from the list first.",
    "Restore करें?": "Restore?",
    "Restore पूरा": "Restore complete",
    "Dictionaries वापस लौटा दी गईं।": "Dictionaries have been restored.",
    "आज का automatic backup बन गया": "Today's automatic backup created",
    "Undo के लिए कुछ नहीं है।": "Nothing to undo.",
    "पिछला बदलाव वापस (Undo)": "Last change undone",
    "नया शब्द जुड़ गया": "New word added",
    "मौजूदा entry बदल दी गई": "Existing entry updated",
    "कुल entries": "Total Entries",
    # v3.18.0 — खोजें/बदलें, रीडू, आँकड़े, CSV
    "खोजें और बदलें": "Find & Replace",
    "Redo के लिए कुछ नहीं है।": "Nothing to redo.",
    "बदलाव फिर लागू (Redo)": "Change re-applied (Redo)",
    "क्या खोजें…": "Find what…",
    "इससे बदलें (खाली = हटाएँ)": "Replace with (blank = remove)",
    "दोनों में": "Both",
    "सिर्फ़ शब्द में": "Key only",
    "सिर्फ़ अर्थ में": "Meaning only",
    "छोटे/बड़े अक्षर का ध्यान रखें": "Match case",
    "कुछ नहीं मिला": "Nothing found",
    "बदलने के लिए कुछ नहीं मिला": "Nothing to replace",
    "बदलें": "Replace",
    "आँकड़े": "Statistics",
    "डिक्शनरी के आँकड़े": "Dictionary Statistics",
    "कुल प्रविष्टियाँ": "Total entries",
    "खाली अर्थ": "Empty meanings",
    "दोहरे अर्थ (समूह)": "Duplicate meanings (groups)",
    "दोहरे अर्थ (शब्द)": "Duplicate meanings (words)",
    "सबसे लंबा शब्द": "Longest word",
    "औसत लंबाई": "Average length",
    "रोके गए शब्द": "Blocked words",
    "श्रेणी के अनुसार": "By category",
    "CSV में निर्यात करें": "Export to CSV",
}


# =====================================================================
# GUI (GTK 3)
# =====================================================================

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk, Pango  # noqa: E402

# v3.18.0 — खोज/बदलें, आँकड़े और CSV निर्यात (GTK से अलग, testable)
try:
    import dict_tools
except ImportError:  # pragma: no cover
    dict_tools = None


# Scoped CSS — never overrides the main Dashboard window's styles!
MODERN_CSS = b"""
/* ===================== LIGHT THEME ===================== */
window.dm-dict-window.dm-light,
.dm-dict-root.dm-light {
    background-color: #f1f5f9;
    color: #0f172a;
}

.dm-dict-root.dm-light .dm-header {
    background-color: #1b2a59;
    border-radius: 12px;
    padding: 12px 16px;
}
.dm-dict-root.dm-light .dm-header-title {
    color: #ffffff;
    font-size: 18px;
    font-weight: 700;
}
.dm-dict-root.dm-light .dm-header-sub {
    color: #cbd5e1;
    font-size: 11px;
}
.dm-dict-root.dm-light .dm-sync-badge {
    background-color: rgba(255, 255, 255, 0.12);
    border: 1px solid rgba(255, 255, 255, 0.22);
    border-radius: 999px;
    padding: 4px 12px;
}
.dm-dict-root.dm-light .dm-sync-text {
    color: #86efac;
    font-size: 11px;
    font-weight: 600;
}

.dm-dict-root.dm-light .dm-card {
    background-color: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 12px;
    padding: 14px 16px;
}
.dm-dict-root.dm-light .dm-section-title {
    color: #0f172a;
    font-size: 13.5px;
    font-weight: 700;
}
.dm-dict-root.dm-light .dm-field-label {
    color: #334155;
    font-size: 12px;
    font-weight: 600;
}
.dm-dict-root.dm-light .dm-hint {
    color: #64748b;
    font-size: 11px;
}
.dm-dict-root.dm-light .dm-stats-label {
    color: #475569;
    font-size: 11.5px;
    font-weight: 500;
}

/* Segmented Pill Toggle (Language Direction) */
.dm-dict-root.dm-light .dm-seg-box {
    background-color: #f1f5f9;
    border: 1px solid #cbd5e1;
    border-radius: 999px;
    padding: 3px;
}
.dm-dict-root.dm-light .dm-seg-btn {
    background-image: none;
    background-color: transparent;
    border: none;
    border-radius: 999px;
    padding: 6px 14px;
    color: #334155;
    font-weight: 600;
    font-size: 12.5px;
    box-shadow: none;
}
.dm-dict-root.dm-light .dm-seg-btn:checked {
    background-color: #1b2a59;
    color: #ffffff;
}

/* 2-Tab Mode Switcher */
.dm-dict-root.dm-light .dm-tab-box {
    background-color: #f1f5f9;
    border: 1px solid #e2e8f0;
    border-radius: 10px;
    padding: 3px;
}
.dm-dict-root.dm-light .dm-tab-btn {
    background-image: none;
    background-color: transparent;
    border: none;
    border-bottom: 2px solid transparent;
    border-radius: 8px;
    padding: 8px 12px;
    color: #475569;
    font-weight: 600;
    font-size: 12.5px;
    box-shadow: none;
}
.dm-dict-root.dm-light .dm-tab-btn:checked {
    background-color: #ffffff;
    border-bottom: 2px solid #1b2a59;
    color: #0f172a;
}

/* Inputs & Dropdowns */
.dm-dict-root.dm-light entry {
    background-image: none;
    background-color: #ffffff;
    color: #0f172a;
    border: 1px solid #cbd5e1;
    border-radius: 8px;
    padding: 8px 11px;
    font-size: 13px;
    caret-color: #1b2a59;
}
.dm-dict-root.dm-light entry:focus {
    border-color: #2563eb;
    box-shadow: 0 0 0 2px rgba(37, 99, 235, 0.15);
}
.dm-dict-root.dm-light combobox button.combo {
    background-image: none;
    background-color: #ffffff;
    color: #0f172a;
    border: 1px solid #cbd5e1;
    border-radius: 8px;
    padding: 7px 10px;
    font-weight: 500;
}

/* Buttons */
.dm-dict-root.dm-light button.dm-btn-primary {
    background-image: none;
    background-color: #1b2a59;
    color: #ffffff;
    border: 1px solid #1b2a59;
    border-radius: 8px;
    padding: 8px 14px;
    font-weight: 600;
    font-size: 12.5px;
    box-shadow: none;
}
.dm-dict-root.dm-light button.dm-btn-primary:hover {
    background-color: #263b7a;
}

.dm-dict-root.dm-light button.dm-btn-outline {
    background-image: none;
    background-color: #ffffff;
    color: #1e293b;
    border: 1px solid #cbd5e1;
    border-radius: 8px;
    padding: 8px 12px;
    font-weight: 600;
    font-size: 12.5px;
    box-shadow: none;
}
.dm-dict-root.dm-light button.dm-btn-outline:hover {
    background-color: #f8fafc;
    border-color: #94a3b8;
}

.dm-dict-root.dm-light button.dm-btn-danger {
    background-image: none;
    background-color: #ffffff;
    color: #dc2626;
    border: 1px solid #fca5a5;
    border-radius: 8px;
    padding: 8px 12px;
    font-weight: 600;
    font-size: 12.5px;
    box-shadow: none;
}
.dm-dict-root.dm-light button.dm-btn-danger:hover {
    background-color: #fef2f2;
    border-color: #ef4444;
}
.dm-dict-root.dm-light button.dm-btn-danger:disabled {
    opacity: 0.45;
}

/* Switch */
.dm-dict-root.dm-light switch {
    background-color: #cbd5e1;
    border: none;
    border-radius: 999px;
}
.dm-dict-root.dm-light switch:checked {
    background-color: #2563eb;
}

/* Footer */
.dm-dict-root.dm-light .dm-footer {
    background-color: #152246;
    border-radius: 10px;
    padding: 8px 14px;
}
.dm-dict-root.dm-light .dm-footer-label {
    color: #e2e8f0;
    font-size: 11.5px;
}

/* ===================== DARK THEME ===================== */
window.dm-dict-window.dm-dark,
.dm-dict-root.dm-dark {
    background-color: #0b1120;
    color: #f8fafc;
}

.dm-dict-root.dm-dark .dm-header {
    background-color: #0f172a;
    border: 1px solid #1e293b;
    border-radius: 12px;
    padding: 12px 16px;
}
.dm-dict-root.dm-dark .dm-header-title {
    color: #ffffff;
    font-size: 18px;
    font-weight: 700;
}
.dm-dict-root.dm-dark .dm-header-sub {
    color: #94a3b8;
    font-size: 11px;
}
.dm-dict-root.dm-dark .dm-sync-badge {
    background-color: rgba(34, 197, 94, 0.12);
    border: 1px solid rgba(34, 197, 94, 0.35);
    border-radius: 999px;
    padding: 4px 12px;
}
.dm-dict-root.dm-dark .dm-sync-text {
    color: #4ade80;
    font-size: 11px;
    font-weight: 600;
}

.dm-dict-root.dm-dark .dm-card {
    background-color: #131c31;
    border: 1px solid #23304a;
    border-radius: 12px;
    padding: 14px 16px;
}
.dm-dict-root.dm-dark .dm-section-title {
    color: #f8fafc;
    font-size: 13.5px;
    font-weight: 700;
}
.dm-dict-root.dm-dark .dm-field-label {
    color: #cbd5e1;
    font-size: 12px;
    font-weight: 600;
}
.dm-dict-root.dm-dark .dm-hint {
    color: #94a3b8;
    font-size: 11px;
}
.dm-dict-root.dm-dark .dm-stats-label {
    color: #94a3b8;
    font-size: 11.5px;
    font-weight: 500;
}

/* Segmented Pill Toggle */
.dm-dict-root.dm-dark .dm-seg-box {
    background-color: #0f172a;
    border: 1px solid #334155;
    border-radius: 999px;
    padding: 3px;
}
.dm-dict-root.dm-dark .dm-seg-btn {
    background-image: none;
    background-color: transparent;
    border: none;
    border-radius: 999px;
    padding: 6px 14px;
    color: #94a3b8;
    font-weight: 600;
    font-size: 12.5px;
    box-shadow: none;
}
.dm-dict-root.dm-dark .dm-seg-btn:checked {
    background-color: #2563eb;
    color: #ffffff;
}

/* 2-Tab Mode Switcher */
.dm-dict-root.dm-dark .dm-tab-box {
    background-color: #0f172a;
    border: 1px solid #23304a;
    border-radius: 10px;
    padding: 3px;
}
.dm-dict-root.dm-dark .dm-tab-btn {
    background-image: none;
    background-color: transparent;
    border: none;
    border-bottom: 2px solid transparent;
    border-radius: 8px;
    padding: 8px 12px;
    color: #94a3b8;
    font-weight: 600;
    font-size: 12.5px;
    box-shadow: none;
}
.dm-dict-root.dm-dark .dm-tab-btn:checked {
    background-color: #1e293b;
    border-bottom: 2px solid #3b82f6;
    color: #ffffff;
}

/* Inputs & Dropdowns */
.dm-dict-root.dm-dark entry {
    background-image: none;
    background-color: #0f172a;
    color: #f8fafc;
    border: 1px solid #334155;
    border-radius: 8px;
    padding: 8px 11px;
    font-size: 13px;
    caret-color: #60a5fa;
}
.dm-dict-root.dm-dark entry:focus {
    border-color: #3b82f6;
    box-shadow: 0 0 0 2px rgba(59, 130, 246, 0.22);
}
.dm-dict-root.dm-dark combobox button.combo {
    background-image: none;
    background-color: #0f172a;
    color: #f8fafc;
    border: 1px solid #334155;
    border-radius: 8px;
    padding: 7px 10px;
    font-weight: 500;
}

/* Buttons */
.dm-dict-root.dm-dark button.dm-btn-primary {
    background-image: none;
    background-color: #2563eb;
    color: #ffffff;
    border: 1px solid #2563eb;
    border-radius: 8px;
    padding: 8px 14px;
    font-weight: 600;
    font-size: 12.5px;
    box-shadow: none;
}
.dm-dict-root.dm-dark button.dm-btn-primary:hover {
    background-color: #3b82f6;
}

.dm-dict-root.dm-dark button.dm-btn-outline {
    background-image: none;
    background-color: #1e293b;
    color: #e2e8f0;
    border: 1px solid #334155;
    border-radius: 8px;
    padding: 8px 12px;
    font-weight: 600;
    font-size: 12.5px;
    box-shadow: none;
}
.dm-dict-root.dm-dark button.dm-btn-outline:hover {
    background-color: #273549;
    border-color: #475569;
}

.dm-dict-root.dm-dark button.dm-btn-danger {
    background-image: none;
    background-color: #1e293b;
    color: #f87171;
    border: 1px solid #991b1b;
    border-radius: 8px;
    padding: 8px 12px;
    font-weight: 600;
    font-size: 12.5px;
    box-shadow: none;
}
.dm-dict-root.dm-dark button.dm-btn-danger:hover {
    background-color: #3b1820;
    border-color: #ef4444;
}
.dm-dict-root.dm-dark button.dm-btn-danger:disabled {
    opacity: 0.4;
}

/* Switch */
.dm-dict-root.dm-dark switch {
    background-color: #334155;
    border: none;
    border-radius: 999px;
}
.dm-dict-root.dm-dark switch:checked {
    background-color: #3b82f6;
}

/* Footer */
.dm-dict-root.dm-dark .dm-footer {
    background-color: #090e1a;
    border: 1px solid #1e293b;
    border-radius: 10px;
    padding: 8px 14px;
}
.dm-dict-root.dm-dark .dm-footer-label {
    color: #cbd5e1;
    font-size: 11.5px;
}

/* v3.17.2 - Devanagari font first (same stack as Dashboard), so mixed
   Hindi + English lines do not look blurry. ASCII only: this is bytes. */
.dm-dict-window,
.dm-dict-root {
    font-family: "Noto Sans Devanagari", "Noto Sans", "Lohit Devanagari",
                 "Mangal", "Inter", "DejaVu Sans", sans-serif;
}
"""


class DictionaryPanel(Gtk.Box):
    """Dictionary Manager का आधुनिक UI हिस्सा — किसी भी window में लगाया जा सकता है।

    मुख्य ऐप इसे सीधे कंट्रोल कर सकता है:
      panel.apply_theme("dark" | "light")
      panel.apply_language("hi" | "en")
      panel.sync_from_app()
    """

    def __init__(self, theme=None, lang=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=10)

        self.user_data_dir = USER_DATA_DIR
        self.dict_dir = os.path.join(self.user_data_dir, "dictionary")
        self.assets_dir = find_assets_dir()

        self.e2h_dict_file = os.path.join(self.dict_dir, E2H_FILENAME)
        self.h2e_dict_file = os.path.join(self.dict_dir, H2E_FILENAME)
        self.legacy_e2h_dict_file = os.path.join(self.dict_dir, "dictionary.txt")

        self.lang = lang if lang in ("hi", "en") else current_ui_language()
        self.theme = theme if theme in ("light", "dark") else current_ui_theme()

        self.current_mode = "E2H"
        self.dictionary = {}
        self.original_key = None
        self.undo_stack = []
        self.redo_stack = []          # v3.18.0
        self.categories = {}

        # Dynamic icon registry: list of (Gtk.Image, icon_name, variant_mode, size)
        self._icon_refs = []
        self._file_monitor = None
        self._sync_timeout_id = None

        os.makedirs(self.dict_dir, exist_ok=True)
        self.categories = load_categories(self.dict_dir)

        self.get_style_context().add_class("dm-dict-root")
        self.apply_css()
        self.create_ui()
        self.apply_theme(self.theme)
        self.apply_language(self.lang)
        self._setup_app_sync_monitor()

        self.connect("destroy", self._on_destroy)
        GLib.idle_add(self._deferred_start)

    # ------------------------------------------------------------
    # Live App-Sync (Theme + Language controlled by main app)
    # ------------------------------------------------------------
    def _setup_app_sync_monitor(self):
        """~/.dm_office_tools/ पर नज़र रखें — मुख्य ऐप में भाषा/थीम बदलते ही लाइव अपडेट।"""
        try:
            os.makedirs(self.user_data_dir, exist_ok=True)
            gfile = Gio.File.new_for_path(self.user_data_dir)
            monitor = gfile.monitor_directory(Gio.FileMonitorFlags.NONE, None)
            monitor.connect("changed", self._on_sync_dir_changed)
            self._file_monitor = monitor
        except Exception:
            self._file_monitor = None

    def _on_sync_dir_changed(self, _monitor, file_obj, _other_file, _event_type):
        try:
            name = file_obj.get_basename() if file_obj else ""
        except Exception:
            name = ""
        if name not in ("ui_language", "ui_theme"):
            return
        if self._sync_timeout_id:
            try:
                GLib.source_remove(self._sync_timeout_id)
            except Exception:
                pass
        self._sync_timeout_id = GLib.timeout_add(80, self._debounced_sync)

    def _debounced_sync(self):
        self._sync_timeout_id = None
        self.sync_from_app()
        return False

    def sync_from_app(self, theme=None, lang=None):
        """मुख्य ऐप की वर्तमान थीम और भाषा तुरंत लागू करें।"""
        new_theme = theme if theme in ("light", "dark") else current_ui_theme()
        new_lang = lang if lang in ("hi", "en") else current_ui_language()
        if new_theme != self.theme:
            self.apply_theme(new_theme)
        if new_lang != self.lang:
            self.apply_language(new_lang)

    def _on_destroy(self, _widget):
        if self._sync_timeout_id:
            try:
                GLib.source_remove(self._sync_timeout_id)
            except Exception:
                pass
            self._sync_timeout_id = None
        if self._file_monitor:
            try:
                self._file_monitor.cancel()
            except Exception:
                pass
            self._file_monitor = None

    # ------------------------------------------------------------
    # Asset / Icon helpers
    # ------------------------------------------------------------
    def _load_pixbuf(self, rel_paths, size):
        if not self.assets_dir:
            return None
        for rel in rel_paths:
            full = os.path.join(self.assets_dir, rel)
            if os.path.isfile(full):
                try:
                    return GdkPixbuf.Pixbuf.new_from_file_at_scale(full, size, size, True)
                except Exception:
                    continue
        return None

    def _resolve_icon_paths(self, icon_name, variant_mode):
        if variant_mode == "white":
            folder = "white"
            fname = icon_name
        elif variant_mode == "danger":
            folder = "danger"
            fname = f"{icon_name}_{self.theme}"
        else:
            folder = "dark" if self.theme == "dark" else "light"
            fname = icon_name
        return [
            os.path.join("icons", folder, f"{fname}.svg"),
            os.path.join("icons", folder, f"{fname}.png"),
        ]

    def make_icon(self, icon_name, variant_mode="auto", size=16):
        img = Gtk.Image()
        self._icon_refs.append((img, icon_name, variant_mode, size))
        self._update_single_icon(img, icon_name, variant_mode, size)
        return img

    def _update_single_icon(self, img, icon_name, variant_mode, size):
        pb = self._load_pixbuf(self._resolve_icon_paths(icon_name, variant_mode), size)
        if pb is not None:
            img.set_from_pixbuf(pb)
            img.show()
        else:
            img.clear()
            img.hide()

    def _refresh_all_icons(self):
        for img, icon_name, variant_mode, size in self._icon_refs:
            self._update_single_icon(img, icon_name, variant_mode, size)

    def load_logo_pixbuf(self, size=48):
        return self._load_pixbuf(
            [
                os.path.join("logo", f"dm_logo_{size}.png"),
                os.path.join("logo", "dm_logo_64.png"),
                os.path.join("logo", "dm_logo_256.png"),
                os.path.join("logo", "dm_logo_512.png"),
            ],
            size,
        )

    # ------------------------------------------------------------
    # Theme & Language application (Live)
    # ------------------------------------------------------------
    def apply_theme(self, theme):
        theme = "dark" if str(theme).lower() == "dark" else "light"
        self.theme = theme

        ctx = self.get_style_context()
        ctx.remove_class("dm-light")
        ctx.remove_class("dm-dark")
        ctx.add_class(f"dm-{theme}")

        # यदि स्वतंत्र विंडो में हैं, तो विंडो पर भी क्लास लगाएँ
        toplevel = self.get_toplevel()
        if isinstance(toplevel, Gtk.Window):
            wctx = toplevel.get_style_context()
            wctx.remove_class("dm-light")
            wctx.remove_class("dm-dark")
            wctx.add_class(f"dm-{theme}")

        self._refresh_all_icons()
        self._update_sync_badge()

    def apply_language(self, lang):
        lang = "en" if str(lang).lower() == "en" else "hi"
        self.lang = lang

        # Section headings
        self.lbl_sec_direction.set_text(self.t("भाषा दिशा"))
        self.lbl_auto_detect.set_text(self.t("Auto भाषा पहचान"))
        self.lbl_sec_search.set_text(self.t("खोज और मोड"))
        self.lbl_sec_details.set_text(self.t("शब्द विवरण"))
        self.lbl_sec_tools.set_text(self.t("डेटा & प्रबंधन"))

        # Tabs & Search
        self.lbl_tab_new.set_text(self.t("नया शब्द जोड़ें"))
        self.lbl_tab_update.set_text(self.t("सुधारें / खोजें / हटाएँ"))
        self.search_entry.set_placeholder_text(self.t("शब्द खोजें…"))
        self.lbl_filter_cat.set_text(self.t("श्रेणी:"))

        # Update first item of search_category ("सभी श्रेणियाँ" / "All Categories")
        active_cat = self.search_category.get_active()
        self.search_category.remove(0)
        self.search_category.prepend_text(self.t("सभी श्रेणियाँ"))
        self.search_category.set_active(active_cat if active_cat >= 0 else 0)

        # Form labels & buttons
        self.apply_mode_labels()
        self.lbl_category.set_text(self.t("श्रेणी / Category"))
        self.lbl_btn_submit.set_text(self.t("जोड़ें / सहेजें"))
        self.lbl_btn_clear.set_text(self.t("साफ़ करें"))
        self.lbl_btn_delete.set_text(self.t("हटाएँ"))

        # Data & Management buttons
        self.lbl_btn_bulk.set_text(self.t("एक साथ कई शब्द"))
        self.lbl_btn_classify.set_text(self.t("श्रेणी बाँटें"))

        # Hint & Footer
        if not self.search_query():
            self.match_label.set_text(self.t("शब्द लिखना शुरू करें — सुझाव अपने आप दिखेंगे"))
        self.update_total_label()
        self._update_sync_badge()

    def _update_sync_badge(self):
        if not hasattr(self, "sync_badge_label"):
            return
        theme_txt = "Dark" if self.theme == "dark" else "Light"
        lang_txt = "हिन्दी" if self.lang == "hi" else "English"
        self.sync_badge_label.set_text(f"● Synced: {theme_txt} • {lang_txt}")

    # ------------------------------------------------------------
    # Paths / migration / backup
    # ------------------------------------------------------------
    def _deferred_start(self):
        """खिड़की दिखने के बाद भारी काम (dictionary + backup)।"""
        try:
            self.load_dictionary()
            self.auto_daily_backup()
        except Exception:
            pass
        return False

    def dialog_parent(self):
        """v3.10.7 — खिड़की दिख रही हो तो ही parent बनाएँ (छिपी खिड़की पर डायलॉग न छिपे)।"""
        try:
            parent = self.get_toplevel()
            if parent is not None and parent.get_visible():
                return parent
        except Exception:
            pass
        return None

    def t(self, text):
        """ऐप की भाषा के अनुसार पाठ (हिन्दी ही कुंजी है)।"""
        if getattr(self, "lang", "hi") == "hi":
            return text
        return EN_TEXT.get(text, text)

    def current_dict_file(self):
        if self.current_mode == "H2E":
            return self.h2e_dict_file
        return self.e2h_dict_file

    def _set_status(self, text, color="#86efac"):
        self.status_label.set_markup(
            f"<span weight='bold' foreground='{color}'>{GLib.markup_escape_text(text)}</span>"
        )

    def migrate_legacy_e2h_if_needed(self):
        if (
            not os.path.exists(self.e2h_dict_file)
            and os.path.isfile(self.legacy_e2h_dict_file)
            and os.path.getsize(self.legacy_e2h_dict_file) > 0
        ):
            try:
                shutil.copy2(self.legacy_e2h_dict_file, self.e2h_dict_file)
            except Exception as exc:
                self.show_message(
                    Gtk.MessageType.ERROR,
                    "Dictionary Migration Error",
                    "पुरानी E2H dictionary को नए नाम में migrate नहीं किया जा सका।\n\n"
                    f"{exc}",
                )

    def auto_daily_backup(self):
        try:
            created = daily_backup_if_needed(self.dict_dir, self.user_data_dir)
        except Exception:
            created = None
        if created:
            self._set_status(self.t("आज का automatic backup बन गया"), "#93c5fd")

    def backup_before_change(self):
        """हर बदलाव से पहले backup (5 मिनट के भीतर दोहराया नहीं जाता)।"""
        try:
            last = last_backup_time(self.user_data_dir, tag="pre-change")
            if last and (datetime.now().timestamp() - last) < PRE_CHANGE_THROTTLE_MINUTES * 60:
                return
            create_backup(self.dict_dir, self.user_data_dir, tag="pre-change")
        except Exception:
            pass

    def push_undo(self):
        self.undo_stack.append(
            (self.current_dict_file(), dict(self.dictionary))
        )
        if len(self.undo_stack) > UNDO_LIMIT:
            self.undo_stack.pop(0)
        # नया बदलाव → रीडू की कतार खाली (v3.18.0)
        self.redo_stack = []

    def on_undo(self, _widget=None):
        if not self.undo_stack:
            self.show_message(
                Gtk.MessageType.INFO,
                "Undo",
                self.t("Undo के लिए कुछ नहीं है।"),
            )
            return

        path, snapshot = self.undo_stack.pop()
        try:
            # वर्तमान स्थिति रीडू के लिए सहेजें (v3.18.0)
            self.redo_stack.append((path, dict(load_pairs(path))))
            if len(self.redo_stack) > UNDO_LIMIT:
                self.redo_stack.pop(0)
            write_pairs(path, snapshot)
        except Exception as exc:
            self.show_message(
                Gtk.MessageType.ERROR, "Undo Error",
                f"Undo लागू नहीं हो सका:\n\n{exc}",
            )
            return

        self.load_dictionary()
        self.clear_fields()
        self._set_status(f"↩ {self.t('पिछला बदलाव वापस (Undo)')}", "#86efac")

    # ------------------------------------------------------------
    # v3.18.0 — Redo, खोजें और बदलें, आँकड़े, CSV निर्यात
    # ------------------------------------------------------------
    def on_redo(self, _widget=None):
        if not getattr(self, "redo_stack", None):
            self.show_message(
                Gtk.MessageType.INFO, "Redo",
                self.t("Redo के लिए कुछ नहीं है।"),
            )
            return

        path, snapshot = self.redo_stack.pop()
        try:
            self.undo_stack.append((path, dict(load_pairs(path))))
            write_pairs(path, snapshot)
        except Exception as exc:
            self.show_message(
                Gtk.MessageType.ERROR, "Redo Error",
                f"Redo लागू नहीं हो सका:\n\n{exc}",
            )
            return

        self.load_dictionary()
        self.clear_fields()
        self._set_status(f"↪ {self.t('बदलाव फिर लागू (Redo)')}", "#86efac")

    def on_find_replace(self, _widget=None):
        """एक साथ कई प्रविष्टियों में खोजें और बदलें।"""
        if dict_tools is None:
            self.show_message(
                Gtk.MessageType.ERROR, "Find & Replace",
                "dict_tools module नहीं मिला।",
            )
            return

        dialog = Gtk.Dialog(
            title=self.t("खोजें और बदलें"),
            transient_for=self.dialog_parent(), modal=True,
        )
        dialog.add_buttons(
            self.t("रद्द करें"), Gtk.ResponseType.CANCEL,
            self.t("बदलें"), Gtk.ResponseType.OK,
        )
        dialog.set_default_size(460, -1)
        box = dialog.get_content_area()
        box.set_spacing(8)
        box.set_border_width(12)

        find_entry = Gtk.Entry()
        find_entry.set_placeholder_text(self.t("क्या खोजें…"))
        replace_entry = Gtk.Entry()
        replace_entry.set_placeholder_text(self.t("इससे बदलें (खाली = हटाएँ)"))

        field_combo = Gtk.ComboBoxText()
        field_combo.append("both", self.t("दोनों में"))
        field_combo.append("key", self.t("सिर्फ़ शब्द में"))
        field_combo.append("value", self.t("सिर्फ़ अर्थ में"))
        field_combo.set_active(0)

        case_check = Gtk.CheckButton(label=self.t("छोटे/बड़े अक्षर का ध्यान रखें"))
        preview_label = Gtk.Label(label="")
        preview_label.set_xalign(0)
        preview_label.set_line_wrap(True)

        def update_preview(*_args):
            query = find_entry.get_text().strip()
            if not query:
                preview_label.set_text("")
                return
            count = dict_tools.preview_replace(
                self.dictionary, query, replace_entry.get_text(),
                field=field_combo.get_active_id() or "both",
                case_sensitive=case_check.get_active(),
            )
            preview_label.set_text(
                f"{count} प्रविष्टियाँ बदलेंगी" if count
                else self.t("कुछ नहीं मिला")
            )

        find_entry.connect("changed", update_preview)
        replace_entry.connect("changed", update_preview)
        field_combo.connect("changed", update_preview)
        case_check.connect("toggled", update_preview)

        for widget in (find_entry, replace_entry, field_combo, case_check, preview_label):
            box.pack_start(widget, False, False, 0)

        dialog.show_all()
        response = dialog.run()
        query = find_entry.get_text().strip()
        replacement = replace_entry.get_text()
        field = field_combo.get_active_id() or "both"
        case_sensitive = case_check.get_active()
        dialog.destroy()

        if response != Gtk.ResponseType.OK or not query:
            return

        updated, changes = dict_tools.replace_in_entries(
            self.dictionary, query, replacement,
            field=field, case_sensitive=case_sensitive,
        )
        if not changes:
            self._set_status(self.t("बदलने के लिए कुछ नहीं मिला"), "#fca5a5")
            return

        self.push_undo()
        self.dictionary = updated
        if self.save_dictionary():
            self._set_status(f"✓ {len(changes)} प्रविष्टियाँ बदलीं", "#86efac")

    def on_statistics(self, _widget=None):
        if dict_tools is None:
            return
        blocked = ()
        if dict_block is not None:
            try:
                blocked = dict_block.blocked_keys(self.current_mode)
            except Exception:
                blocked = ()

        stats = dict_tools.statistics(
            self.dictionary, categories=self.categories, blocked=blocked
        )
        lines = [
            f"{self.t('कुल प्रविष्टियाँ')}: {stats['total']}",
            f"{self.t('खाली अर्थ')}: {stats['empty_values']}",
            f"{self.t('दोहरे अर्थ (समूह)')}: {stats['duplicate_groups']}",
            f"{self.t('दोहरे अर्थ (शब्द)')}: {stats['duplicate_words']}",
            f"{self.t('सबसे लंबा शब्द')}: {stats['longest_key']} ({stats['longest_length']})",
            f"{self.t('औसत लंबाई')}: {stats['average_length']}",
            f"{self.t('रोके गए शब्द')}: {stats['blocked']}",
            "",
            self.t("श्रेणी के अनुसार") + ":",
        ]
        for category, count in stats["by_category"].items():
            lines.append(f"  • {category}: {count}")

        self.show_message(
            Gtk.MessageType.INFO, self.t("डिक्शनरी के आँकड़े"), "\n".join(lines)
        )

    def on_export_csv(self, _widget=None):
        """Excel में खुलने वाली सादी CSV — पूरी dictionary।"""
        if dict_tools is None:
            return
        chooser = Gtk.FileChooserDialog(
            title=self.t("CSV में निर्यात करें"),
            transient_for=self.dialog_parent(),
            action=Gtk.FileChooserAction.SAVE,
        )
        chooser.add_buttons(
            self.t("रद्द करें"), Gtk.ResponseType.CANCEL,
            "CSV", Gtk.ResponseType.OK,
        )
        chooser.set_current_name(f"dm-dictionary-{self.current_mode.lower()}.csv")
        chooser.set_do_overwrite_confirmation(True)
        response = chooser.run()
        path = chooser.get_filename()
        chooser.destroy()

        if response != Gtk.ResponseType.OK or not path:
            return
        if not path.lower().endswith(".csv"):
            path += ".csv"

        try:
            dict_tools.export_csv(self.dictionary, path, self.current_mode)
        except Exception as exc:
            self.show_message(
                Gtk.MessageType.ERROR, "CSV Export",
                f"CSV नहीं बन सकी:\n\n{exc}",
            )
            return
        self._set_status(f"✓ CSV बन गई: {os.path.basename(path)}", "#86efac")

    # ------------------------------------------------------------
    # Dictionary I/O
    # ------------------------------------------------------------
    def load_dictionary(self):
        self.dictionary = {}
        self.original_key = None

        if self.current_mode == "E2H":
            self.migrate_legacy_e2h_if_needed()

        try:
            self.dictionary = load_pairs(self.current_dict_file())

            # v3.10.1 — खाली अर्थ वाली पंक्तियाँ (tombstone) सूची में न दिखें
            self.dictionary = {
                key: value for key, value in self.dictionary.items() if value
            }

            # v3.9.9 — हटाए गए शब्द दोबारा न दिखें
            if dict_block is not None:
                for blocked in dict_block.blocked_keys(self.current_mode):
                    self.dictionary.pop(blocked, None)
        except Exception as exc:
            self.show_message(
                Gtk.MessageType.ERROR, "Dictionary Load Error",
                f"Dictionary file पढ़ी नहीं जा सकी:\n\n{exc}",
            )
            self.dictionary = {}

        self.refresh_completion_model()
        self.update_total_label()

    def save_dictionary(self):
        try:
            write_pairs(self.current_dict_file(), self.dictionary)
            self._completion_signature = self.completion_signature()
            self.update_total_label()
            return True
        except Exception as exc:
            self.show_message(
                Gtk.MessageType.ERROR, "Dictionary Save Error",
                f"Dictionary save नहीं हो सकी:\n\n{exc}",
            )
            return False

    # ------------------------------------------------------------
    # UI Construction
    # ------------------------------------------------------------
    def apply_css(self):
        provider = Gtk.CssProvider()
        provider.load_from_data(MODERN_CSS)
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(), provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION - 1,
        )

    def make_card(self, title_text=None, icon_name=None):
        """आधुनिक गोल कार्ड, ऊपर साफ आइकन + हेडिंग।"""
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        card.get_style_context().add_class("dm-card")
        title_label = None
        if title_text:
            head_row = Gtk.Box(spacing=8)
            if icon_name:
                head_row.pack_start(self.make_icon(icon_name, "auto", 16), False, False, 0)
            title_label = Gtk.Label(label=title_text)
            title_label.set_xalign(0)
            title_label.get_style_context().add_class("dm-section-title")
            head_row.pack_start(title_label, False, False, 0)
            card.pack_start(head_row, False, False, 0)
        return card, title_label

    def make_icon_button(self, text, name, callback, css_class, icon_name, icon_variant="auto"):
        button = Gtk.Button()
        button.set_name(name)
        button.get_style_context().add_class(css_class)
        box = Gtk.Box(spacing=6)
        box.set_halign(Gtk.Align.CENTER)
        icon = self.make_icon(icon_name, icon_variant, 15)
        lbl = Gtk.Label(label=text)
        box.pack_start(icon, False, False, 0)
        box.pack_start(lbl, False, False, 0)
        button.add(box)
        button.connect("clicked", callback)
        return button, lbl

    def create_ui(self):
        self.set_border_width(12)

        # ---------- 1. Compact Navy Header ----------
        header = Gtk.Box(spacing=12)
        header.get_style_context().add_class("dm-header")

        logo_pb = self.load_logo_pixbuf(44)
        if logo_pb is not None:
            logo_img = Gtk.Image.new_from_pixbuf(logo_pb)
            header.pack_start(logo_img, False, False, 0)

        title_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        title_box.set_valign(Gtk.Align.CENTER)
        title = Gtk.Label(label="Dictionary Manager")
        title.set_xalign(0)
        title.get_style_context().add_class("dm-header-title")
        subtitle = Gtk.Label(label=f"DM Office Translator • v{APP_VERSION}")
        subtitle.set_xalign(0)
        subtitle.get_style_context().add_class("dm-header-sub")
        title_box.pack_start(title, False, False, 0)
        title_box.pack_start(subtitle, False, False, 0)
        header.pack_start(title_box, True, True, 0)

        sync_pill = Gtk.Box()
        sync_pill.set_valign(Gtk.Align.CENTER)
        sync_pill.get_style_context().add_class("dm-sync-badge")
        self.sync_badge_label = Gtk.Label()
        self.sync_badge_label.get_style_context().add_class("dm-sync-text")
        sync_pill.pack_start(self.sync_badge_label, False, False, 0)
        header.pack_end(sync_pill, False, False, 0)

        self.pack_start(header, False, False, 0)

        # ---------- 2. Language Direction Card ----------
        lang_card, self.lbl_sec_direction = self.make_card(self.t("भाषा दिशा"), "translate")
        lang_row = Gtk.Box(spacing=12)

        seg_box = Gtk.Box(spacing=4)
        seg_box.get_style_context().add_class("dm-seg-box")
        self.rb_e2h = Gtk.RadioButton.new_with_label_from_widget(None, "English → Hindi")
        self.rb_h2e = Gtk.RadioButton.new_with_label_from_widget(self.rb_e2h, "Hindi → English")
        for rb in (self.rb_e2h, self.rb_h2e):
            rb.set_mode(False)
            rb.get_style_context().add_class("dm-seg-btn")
            rb.connect("toggled", self.on_dictionary_mode_changed)
            seg_box.pack_start(rb, False, False, 0)
        lang_row.pack_start(seg_box, False, False, 0)

        auto_box = Gtk.Box(spacing=8)
        auto_box.set_valign(Gtk.Align.CENTER)
        self.lbl_auto_detect = Gtk.Label(label=self.t("Auto भाषा पहचान"))
        self.lbl_auto_detect.get_style_context().add_class("dm-field-label")
        self.chk_auto = Gtk.Switch()
        self.chk_auto.set_active(True)
        self.chk_auto.set_valign(Gtk.Align.CENTER)
        auto_box.pack_start(self.lbl_auto_detect, False, False, 0)
        auto_box.pack_start(self.chk_auto, False, False, 0)
        lang_row.pack_end(auto_box, False, False, 0)

        lang_card.pack_start(lang_row, False, False, 0)
        self.pack_start(lang_card, False, False, 0)

        # ---------- 3. Search & Navigation Card ----------
        action_card, self.lbl_sec_search = self.make_card(self.t("खोज और मोड"), "search")
        tab_box = Gtk.Box(spacing=6, homogeneous=True)
        tab_box.get_style_context().add_class("dm-tab-box")

        self.rb_new = Gtk.RadioButton.new_from_widget(None)
        self.rb_new.set_mode(False)
        self.rb_new.get_style_context().add_class("dm-tab-btn")
        new_inner = Gtk.Box(spacing=6)
        new_inner.set_halign(Gtk.Align.CENTER)
        new_inner.pack_start(self.make_icon("add", "auto", 14), False, False, 0)
        self.lbl_tab_new = Gtk.Label(label=self.t("नया शब्द जोड़ें"))
        new_inner.pack_start(self.lbl_tab_new, False, False, 0)
        self.rb_new.add(new_inner)

        self.rb_update = Gtk.RadioButton.new_from_widget(self.rb_new)
        self.rb_update.set_mode(False)
        self.rb_update.get_style_context().add_class("dm-tab-btn")
        upd_inner = Gtk.Box(spacing=6)
        upd_inner.set_halign(Gtk.Align.CENTER)
        upd_inner.pack_start(self.make_icon("edit", "auto", 14), False, False, 0)
        self.lbl_tab_update = Gtk.Label(label=self.t("सुधारें / खोजें / हटाएँ"))
        upd_inner.pack_start(self.lbl_tab_update, False, False, 0)
        self.rb_update.add(upd_inner)

        self.rb_new.connect("toggled", self.on_mode_changed)
        self.rb_update.connect("toggled", self.on_mode_changed)
        tab_box.pack_start(self.rb_new, True, True, 0)
        tab_box.pack_start(self.rb_update, True, True, 0)
        action_card.pack_start(tab_box, False, False, 0)

        # Search frame (shown in Edit/Search mode)
        self.search_frame = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.search_entry = Gtk.Entry()
        self.search_entry.set_placeholder_text(self.t("शब्द खोजें…"))
        self.search_entry.set_icon_from_icon_name(Gtk.EntryIconPosition.PRIMARY, "edit-find-symbolic")
        self.search_entry.connect("changed", self.on_search_changed)
        self.search_entry.connect("preedit-changed", self.on_search_preedit)
        self.search_entry.connect("activate", self.on_search_activate)
        self.search_frame.pack_start(self.search_entry, False, False, 0)

        filter_row = Gtk.Box(spacing=8)
        self.lbl_filter_cat = Gtk.Label(label=self.t("श्रेणी:"))
        self.lbl_filter_cat.get_style_context().add_class("dm-field-label")
        filter_row.pack_start(self.lbl_filter_cat, False, False, 0)

        self.search_category = Gtk.ComboBoxText()
        self.search_category.append_text(self.t("सभी श्रेणियाँ"))
        for category in CATEGORIES:
            self.search_category.append_text(category)
        self.search_category.set_active(0)
        self.search_category.set_hexpand(True)
        self.search_category.connect("changed", self.on_search_changed)
        filter_row.pack_start(self.search_category, True, True, 0)
        self.search_frame.pack_start(filter_row, False, False, 0)

        self.suggestion_store = Gtk.ListStore(str)
        self.completion = Gtk.EntryCompletion()
        self.completion.set_model(self.suggestion_store)
        self.completion.set_text_column(0)
        self.completion.set_minimum_key_length(1)
        self.completion.set_popup_completion(True)
        self.completion.set_inline_completion(False)
        self.completion.set_popup_single_match(True)
        self.completion.set_match_func(self.completion_match)
        self.completion.connect("match-selected", self.on_completion_selected)
        self.search_entry.set_completion(self.completion)

        self.match_label = Gtk.Label(label=self.t("शब्द लिखना शुरू करें — सुझाव अपने आप दिखेंगे"))
        self.match_label.set_xalign(0)
        self.match_label.get_style_context().add_class("dm-hint")
        self.search_frame.pack_start(self.match_label, False, False, 0)
        action_card.pack_start(self.search_frame, False, False, 0)
        self.pack_start(action_card, False, False, 0)

        # ---------- 4. Word Details Card + Primary Action Buttons ----------
        details_card, self.lbl_sec_details = self.make_card(self.t("शब्द विवरण"), "tag")

        self.lbl_first = Gtk.Label(label="English Word / Phrase")
        self.lbl_first.set_xalign(0)
        self.lbl_first.get_style_context().add_class("dm-field-label")
        self.first_entry = Gtk.Entry()
        self.first_entry.set_hexpand(True)
        self.first_entry.connect("changed", self.on_key_typed)

        self.lbl_second = Gtk.Label(label="Hindi Meaning / Translation")
        self.lbl_second.set_xalign(0)
        self.lbl_second.get_style_context().add_class("dm-field-label")
        self.second_entry = Gtk.Entry()
        self.second_entry.set_hexpand(True)

        self.lbl_category = Gtk.Label(label=self.t("श्रेणी / Category"))
        self.lbl_category.set_xalign(0)
        self.lbl_category.get_style_context().add_class("dm-field-label")
        self.category_combo = Gtk.ComboBoxText()
        self.category_combo.set_hexpand(True)
        for category in CATEGORIES:
            self.category_combo.append_text(category)
        self.category_combo.set_active(0)

        field_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        field_box.pack_start(self.lbl_first, False, False, 0)
        field_box.pack_start(self.first_entry, False, False, 0)
        field_box.pack_start(self.lbl_second, False, False, 2)
        field_box.pack_start(self.second_entry, False, False, 0)
        field_box.pack_start(self.lbl_category, False, False, 2)
        field_box.pack_start(self.category_combo, False, False, 0)
        details_card.pack_start(field_box, False, False, 0)

        # Action Buttons row inside Word Details card
        buttons = Gtk.Box(spacing=8)
        buttons.set_margin_top(4)
        self.btn_submit, self.lbl_btn_submit = self.make_icon_button(
            self.t("जोड़ें / सहेजें"), "submit", self.on_submit, "dm-btn-primary", "check", "white"
        )
        self.btn_undo, _ = self.make_icon_button(
            "Undo", "undo", self.on_undo, "dm-btn-outline", "undo", "auto"
        )
        self.btn_clear, self.lbl_btn_clear = self.make_icon_button(
            self.t("साफ़ करें"), "clear", lambda *_: self.clear_fields(), "dm-btn-outline", "clear", "auto"
        )
        self.btn_delete, self.lbl_btn_delete = self.make_icon_button(
            self.t("हटाएँ"), "delete", self.on_delete, "dm-btn-danger", "delete", "danger"
        )
        for btn in (self.btn_submit, self.btn_undo, self.btn_clear, self.btn_delete):
            buttons.pack_start(btn, True, True, 0)
        details_card.pack_start(buttons, False, False, 0)
        self.pack_start(details_card, False, False, 0)

        # ---------- 5. Data & Management Card ----------
        tools_card, self.lbl_sec_tools = self.make_card(self.t("डेटा & प्रबंधन"), "database")
        tools = Gtk.Box(spacing=8)
        self.btn_bulk, self.lbl_btn_bulk = self.make_icon_button(
            self.t("एक साथ कई शब्द"), "bulk", self.on_bulk_add, "dm-btn-outline", "bulk_add", "auto"
        )
        self.btn_import, _ = self.make_icon_button(
            "Import", "import", self.on_import, "dm-btn-outline", "import", "auto"
        )
        self.btn_export, _ = self.make_icon_button(
            "Export", "export", self.on_export, "dm-btn-outline", "export", "auto"
        )
        self.btn_backup, _ = self.make_icon_button(
            "Backups", "backup", self.on_backups, "dm-btn-outline", "backups", "auto"
        )
        self.btn_classify, self.lbl_btn_classify = self.make_icon_button(
            self.t("श्रेणी बाँटें"), "classify", self.on_classify_all, "dm-btn-outline", "classify", "auto"
        )
        for btn in (self.btn_bulk, self.btn_import, self.btn_export, self.btn_backup, self.btn_classify):
            tools.pack_start(btn, True, True, 0)
        tools_card.pack_start(tools, False, False, 0)

        # v3.18.0 — दूसरी पंक्ति: खोजें/बदलें, रीडू, आँकड़े, CSV
        tools_row2 = Gtk.Box(spacing=8)
        tools_row2.set_margin_top(4)
        self.btn_find_replace, self.lbl_btn_find_replace = self.make_icon_button(
            self.t("खोजें और बदलें"), "find_replace", self.on_find_replace,
            "dm-btn-outline", "search", "auto",
        )
        self.btn_redo, _ = self.make_icon_button(
            "Redo", "redo", self.on_redo, "dm-btn-outline", "swap", "auto",
        )
        self.btn_stats, self.lbl_btn_stats = self.make_icon_button(
            self.t("आँकड़े"), "stats", self.on_statistics,
            "dm-btn-outline", "dictionary", "auto",
        )
        self.btn_csv, self.lbl_btn_csv = self.make_icon_button(
            "CSV", "csv", self.on_export_csv, "dm-btn-outline", "save", "auto",
        )
        for btn in (self.btn_find_replace, self.btn_redo, self.btn_stats, self.btn_csv):
            tools_row2.pack_start(btn, True, True, 0)
        tools_card.pack_start(tools_row2, False, False, 0)

        self.stats_summary_label = Gtk.Label()
        self.stats_summary_label.set_xalign(0)
        self.stats_summary_label.get_style_context().add_class("dm-stats-label")
        tools_card.pack_start(self.stats_summary_label, False, False, 2)
        self.pack_start(tools_card, False, False, 0)

        # ---------- 6. Slim Status Footer ----------
        footer = Gtk.Box(spacing=10)
        footer.get_style_context().add_class("dm-footer")
        self.status_label = Gtk.Label()
        self.status_label.set_xalign(0)
        self.status_label.get_style_context().add_class("dm-footer-label")
        self._set_status(f"✓ {self.t('तैयार')}", "#86efac")
        self.total_label = Gtk.Label()
        self.total_label.set_xalign(1)
        self.total_label.get_style_context().add_class("dm-footer-label")
        footer.pack_start(self.status_label, True, True, 0)
        footer.pack_end(self.total_label, False, False, 0)
        self.pack_end(footer, False, False, 0)

        self.update_action_state()

    def _count_dict_entries(self, path, mode):
        try:
            data = {k: v for k, v in load_pairs(path).items() if v}
            if dict_block is not None:
                for b in dict_block.blocked_keys(mode):
                    data.pop(b, None)
            return len(data)
        except Exception:
            return 0

    def update_total_label(self):
        filename = os.path.basename(self.current_dict_file())
        count = len(self.dictionary)
        self.total_label.set_markup(
            f"<span size='small'>{self.t('कुल entries')}: "
            f"<b>{count:,}</b> • {filename}</span>"
        )
        # Update combined summary line inside Data & Management card
        if hasattr(self, "stats_summary_label"):
            e2h_cnt = count if self.current_mode == "E2H" else self._count_dict_entries(self.e2h_dict_file, "E2H")
            h2e_cnt = count if self.current_mode == "H2E" else self._count_dict_entries(self.h2e_dict_file, "H2E")
            total = e2h_cnt + h2e_cnt
            self.stats_summary_label.set_text(
                f"English-Hindi: {e2h_cnt:,}  •  Hindi-English: {h2e_cnt:,}  •  "
                f"{self.t('कुल entries')}: {total:,}"
            )

    def update_action_state(self):
        updating = self.rb_update.get_active()
        self.btn_delete.set_sensitive(updating)
        if updating:
            self.search_frame.show_all()
        else:
            self.search_frame.hide()

    # ------------------------------------------------------------
    # Mode handling
    # ------------------------------------------------------------
    def on_dictionary_mode_changed(self, widget):
        if not widget.get_active():
            return

        new_mode = "H2E" if self.rb_h2e.get_active() else "E2H"
        if new_mode == self.current_mode and self.dictionary:
            return

        self.current_mode = new_mode
        self.apply_mode_labels()
        self.load_dictionary()
        self.clear_fields()
        self._set_status(f"✓ Dictionary: {os.path.basename(self.current_dict_file())}", "#86efac")

    def apply_mode_labels(self):
        if self.current_mode == "H2E":
            self.lbl_first.set_text(self.t("Hindi Word / Phrase"))
            self.lbl_second.set_text(self.t("English Meaning / Translation"))
        else:
            self.lbl_first.set_text(self.t("English Word / Phrase"))
            self.lbl_second.set_text(self.t("Hindi Meaning / Translation"))

    def on_key_typed(self, widget):
        """टाइप करते ही भाषा पहचानें और सही dictionary चुनें।"""
        if not self.chk_auto.get_active():
            return

        key = widget.get_text().strip()
        direction = detect_direction(key)
        if direction is None or direction == self.current_mode:
            return

        if direction == "H2E":
            self.rb_h2e.set_active(True)
        else:
            self.rb_e2h.set_active(True)

        self._set_status(
            f"Auto-Detected → {os.path.basename(self.current_dict_file())}", "#93c5fd"
        )

    def on_mode_changed(self, widget):
        if not widget.get_active():
            return
        self.clear_fields()
        self.update_action_state()
        if self.rb_new.get_active():
            self._set_status(f"✓ {self.t('नया शब्द जोड़ें')}", "#86efac")
        else:
            self._set_status(f"🔍 {self.t('शब्द खोजें…')}", "#fcd34d")
            self.update_suggestions()

    # ------------------------------------------------------------
    # Search
    # ------------------------------------------------------------
    def on_search_preedit(self, _entry, preedit):
        """IME की अधूरी अवस्था में भी खोज चले।"""
        self._preedit = preedit or ""
        self.on_search_changed(None)

    def search_query(self):
        """entry का पाठ; खाली हो तो IME का preedit।"""
        text = self.search_entry.get_text().strip()
        if not text:
            text = getattr(self, "_preedit", "").strip()
        return text

    def on_search_changed(self, _widget):
        """v3.8.86 — हर अक्षर पर नहीं; 120ms रुकने पर एक बार।"""
        source = getattr(self, "_search_source", None)
        if source:
            try:
                GLib.source_remove(source)
            except Exception:
                pass
        self._search_source = GLib.timeout_add(120, self._run_search)

    def _run_search(self):
        self._search_source = None
        self.update_suggestions()
        try:
            if (
                self.search_query()
                and self.search_entry.is_focus()
                and len(self.suggestion_store) > 0
            ):
                self.completion.complete()
        except Exception:
            pass
        return False

    def completion_signature(self):
        """दोनों dictionary फ़ाइलों की mtime+size — बदलाव जाँचने के लिए।"""
        parts = []
        paths = [self.e2h_dict_file, self.h2e_dict_file]
        if dict_block is not None:
            paths.append(dict_block.BLOCK_FILE)

        for path in paths:
            try:
                stat = os.stat(path)
                parts.append((path, int(stat.st_mtime), stat.st_size))
            except OSError:
                parts.append((path, 0, 0))
        return tuple(parts)

    def note_key(self, key):
        """v3.8.59 — नया शब्द जोड़ने पर पूरा model दोबारा न बनाएँ।"""
        if not key:
            return
        if dict_block is not None:
            try:
                dict_block.unblock(self.current_mode, key)
            except OSError:
                pass
        key_mode = getattr(self, "key_mode", None)
        if key_mode is None or key in key_mode:
            return
        key_mode[key] = self.current_mode
        keys = getattr(self, "all_keys", [])
        keys.append(key)
        keys.sort()
        self.all_keys = keys
        self._lower_keys = [(k, k.casefold()) for k in self.all_keys]

    def forget_key(self, key):
        """v3.9.7 — हटाया/बदला हुआ शब्द सुझाव-सूची से भी हटे।"""
        if not key:
            return
        key_mode = getattr(self, "key_mode", None)
        if key_mode is not None:
            key_mode.pop(key, None)
        keys = getattr(self, "all_keys", None)
        if keys is not None:
            self.all_keys = [k for k in keys if k != key]
        lower_keys = getattr(self, "_lower_keys", None)
        if lower_keys is not None:
            self._lower_keys = [(k, low) for k, low in lower_keys if k != key]

    def refresh_completion_model(self):
        """दोनों dictionary के शब्द याद रखें (v3.8.42)।"""
        signature = self.completion_signature()
        if (
            getattr(self, "_completion_signature", None) == signature
            and getattr(self, "key_mode", None) is not None
        ):
            self.suggestion_store.clear()
            return

        key_mode = {}
        for mode, path in (("E2H", self.e2h_dict_file), ("H2E", self.h2e_dict_file)):
            try:
                for key in load_pairs(path):
                    key_mode.setdefault(key, mode)
            except Exception:
                continue

        if not key_mode:
            key_mode = {key: self.current_mode for key in self.dictionary}

        self.key_mode = key_mode
        self.all_keys = sorted(key_mode)
        self._lower_keys = [(k, k.casefold()) for k in self.all_keys]
        self._completion_signature = signature
        self.suggestion_store.clear()

    def completion_match(self, _completion, _key, _tree_iter, _data=None):
        return True

    def on_completion_selected(self, _completion, model, tree_iter):
        key = model[tree_iter][0]
        self.load_record(key)
        return True

    def on_search_activate(self, _entry):
        query = self.search_query().casefold()
        if not query:
            return
        for key in getattr(self, "all_keys", []):
            if query in key.casefold():
                self.load_record(key)
                return

    def load_record(self, key):
        """चुने गए शब्द को form में भरें (दूसरी dictionary का हो तो mode बदलें)।"""
        mode = getattr(self, "key_mode", {}).get(key)
        if mode and mode != self.current_mode:
            if mode == "H2E":
                self.rb_h2e.set_active(True)
            else:
                self.rb_e2h.set_active(True)

        self.original_key = key
        self.first_entry.set_text(key)
        self.second_entry.set_text(self.dictionary.get(key, ""))

        stored = self.categories.get((self.current_mode, key), "")
        if stored in CATEGORIES:
            self.category_combo.set_active(CATEGORIES.index(stored))
        else:
            self.category_combo.set_active(0)

        self._set_status(f"✓ Selected: {key}", "#86efac")

    def update_suggestions(self):
        if not hasattr(self, "suggestion_store"):
            return

        self.suggestion_store.clear()
        if not self.rb_update.get_active():
            return

        query = self.search_query().casefold()
        chosen_index = 0
        if getattr(self, "search_category", None) is not None:
            chosen_index = self.search_category.get_active()
        chosen_category = CATEGORIES[chosen_index - 1] if chosen_index > 0 else None

        def in_category(key):
            if chosen_category is None:
                return True
            return self.categories.get((self.current_mode, key)) == chosen_category

        accent = "#60a5fa" if self.theme == "dark" else "#2563eb"
        err_col = "#f87171" if self.theme == "dark" else "#dc2626"

        if not query:
            if chosen_category is None:
                self.match_label.set_text(self.t("शब्द लिखना शुरू करें — सुझाव अपने आप दिखेंगे"))
                return

            matches = [key for key in getattr(self, "all_keys", []) if in_category(key)]
            if not matches:
                self.match_label.set_markup(
                    f"<span size='small' foreground='{err_col}'>"
                    f"{self.t('कोई शब्द नहीं मिला')}</span>"
                )
                return

            for key in matches[:50]:
                self.suggestion_store.append([key])

            self.match_label.set_markup(
                f"<span size='small' foreground='{accent}'>"
                f"{GLib.markup_escape_text(chosen_category.split(' (')[0])}: "
                f"{len(matches)}{'' if len(matches) <= 50 else ' (top 50)'}</span>"
            )
            return

        lower_keys = getattr(self, "_lower_keys", None)
        if lower_keys is None:
            lower_keys = [(k, k.casefold()) for k in getattr(self, "all_keys", [])]
            self._lower_keys = lower_keys

        starts, contains = [], []
        for key, lowered in lower_keys:
            if query in lowered and in_category(key):
                if lowered.startswith(query):
                    starts.append(key)
                else:
                    contains.append(key)

        matches = starts + contains
        if not matches:
            self.match_label.set_markup(
                f"<span size='small' foreground='{err_col}'>{self.t('कोई शब्द नहीं मिला')}</span>"
            )
            return

        for key in matches[:50]:
            self.suggestion_store.append([key])

        preview = GLib.markup_escape_text(" · ".join(matches[:5]))
        self.match_label.set_markup(
            f"<span size='small' foreground='{accent}'>"
            f"{len(matches)} matches — {preview}</span>"
        )

        if len(matches) == 1 and len(query) >= 2:
            self.load_record(matches[0])

    def get_entry_values(self):
        return (
            self.first_entry.get_text().strip(),
            self.second_entry.get_text().strip(),
        )

    def store_category(self, key):
        category = self.category_combo.get_active_text() or CATEGORIES[0]
        if category == CATEGORIES[0]:
            self.categories.pop((self.current_mode, key), None)
        else:
            self.categories[(self.current_mode, key)] = category
        try:
            save_categories(self.dict_dir, self.categories)
        except OSError:
            pass

    def clear_fields(self):
        self.first_entry.set_text("")
        self.second_entry.set_text("")
        self.original_key = None
        self.category_combo.set_active(0)
        self._set_status(f"✓ {self.t('तैयार')}", "#86efac")

    # ------------------------------------------------------------
    # Add / update / delete
    # ------------------------------------------------------------
    def on_submit(self, _widget):
        first, second = self.get_entry_values()
        filename = os.path.basename(self.current_dict_file())

        problems = validate_entry(first, second, self.current_mode)
        if problems:
            self.show_message(
                Gtk.MessageType.WARNING, self.t("Entry ठीक नहीं है"),
                "\n".join(f"• {problem}" for problem in problems),
            )
            return

        duplicate = find_case_insensitive(self.dictionary, first)

        # ---- new entry ----
        if self.rb_new.get_active():
            if duplicate is not None:
                existing_value = self.dictionary[duplicate]
                if not self.confirm(
                    self.t("Duplicate शब्द"),
                    f"यह शब्द पहले से मौजूद है (case की परवाह नहीं):\n\n"
                    f"{duplicate} = {existing_value}\n\n"
                    f"इसे {first} = {second} से बदल दें?",
                ):
                    return
                self.push_undo()
                self.backup_before_change()
                self.dictionary[duplicate] = second
                if not self.save_dictionary():
                    return
                self.store_category(duplicate)
                self.clear_fields()
                self._set_status(f"✓ {self.t('मौजूदा entry बदल दी गई')}", "#86efac")
                self.show_message(
                    Gtk.MessageType.INFO,
                    self.t("शब्द सुधार दिया गया"),
                    f"{duplicate} = {second}\nDictionary: {filename}",
                )
                return

            self.push_undo()
            self.backup_before_change()
            self.dictionary[first] = second
            if not self.save_dictionary():
                self.dictionary.pop(first, None)
                return

            self.store_category(first)
            self.note_key(first)
            self.clear_fields()
            self._set_status(f"✓ {self.t('नया शब्द जुड़ गया')}", "#86efac")
            self.show_message(
                Gtk.MessageType.INFO,
                self.t("शब्द जोड़ दिया गया"),
                f"{first} = {second}\nDictionary: {filename}",
            )
            return

        # ---- update selected ----
        if self.original_key is None:
            self.show_message(
                Gtk.MessageType.WARNING, self.t("कोई record नहीं चुना"),
                self.t("पहले खोज से कोई शब्द चुनें।"),
            )
            return

        old_key = self.original_key
        old_value = self.dictionary.get(old_key)

        if first != old_key and duplicate is not None:
            self.show_message(
                Gtk.MessageType.ERROR, self.t("Duplicate शब्द"),
                f"यह शब्द पहले से मौजूद है: {duplicate} = {self.dictionary[duplicate]}",
            )
            return

        self.push_undo()
        self.backup_before_change()

        if first != old_key:
            del self.dictionary[old_key]
            self.categories.pop((self.current_mode, old_key), None)

        self.dictionary[first] = second

        if not self.save_dictionary():
            self.dictionary.pop(first, None)
            self.dictionary[old_key] = old_value
            return

        self.store_category(first)
        self.note_key(first)
        if old_key and old_key != first:
            self.forget_key(old_key)
        self.original_key = None
        self.clear_fields()
        self.update_suggestions()
        self._set_status(f"✓ {self.t('शब्द सुधार दिया गया')}", "#86efac")
        self.show_message(
            Gtk.MessageType.INFO,
            self.t("शब्द सुधार दिया गया"),
            f"{first} = {second}\nDictionary: {filename}",
        )

    def on_delete(self, _widget):
        if self.original_key is None:
            self.show_message(
                Gtk.MessageType.WARNING, self.t("कोई record नहीं चुना"),
                self.t("पहले खोज से कोई शब्द चुनें।"),
            )
            return

        key = self.original_key
        if not self.confirm(
            self.t("शब्द हटाएँ"), f"{key} = {self.dictionary.get(key, '')}\n\nइसे हटाना है?"
        ):
            return

        self.push_undo()
        self.backup_before_change()

        # v3.10.1 — user dictionary में खाली अर्थ वाली पंक्ति लिखें (tombstone)
        value = self.dictionary.pop(key, None)
        self.dictionary[key] = ""
        saved = self.save_dictionary()
        self.dictionary.pop(key, None)

        if not saved:
            if value is not None:
                self.dictionary[key] = value
            return

        self.categories.pop((self.current_mode, key), None)
        try:
            save_categories(self.dict_dir, self.categories)
        except OSError:
            pass

        if dict_block is not None:
            try:
                dict_block.block(self.current_mode, key)
            except OSError:
                pass

        self.forget_key(key)
        self.clear_fields()
        self.update_suggestions()
        self._set_status(f"✓ {self.t('शब्द हटा दिया गया')}", "#86efac")
        self.show_message(
            Gtk.MessageType.INFO,
            self.t("शब्द हटा दिया गया"),
            f"{key}\nDictionary: {os.path.basename(self.current_dict_file())}",
        )

    # ------------------------------------------------------------
    # Bulk add / import / export / backups / classify
    # ------------------------------------------------------------
    def on_bulk_add(self, _widget):
        if not getattr(self, "dictionary", None):
            self.load_dictionary()

        dialog = Gtk.Dialog(
            title=self.t("एक साथ कई शब्द जोड़ें"),
            transient_for=self.dialog_parent(),
            modal=True,
        )
        dialog.set_default_size(560, 420)
        dialog.add_button(self.t("रद्द करें"), Gtk.ResponseType.CANCEL)
        dialog.add_button(self.t("जोड़ें"), Gtk.ResponseType.OK)

        box = dialog.get_content_area()
        box.set_border_width(12)
        target_label = Gtk.Label()
        target_label.set_markup(
            "<b>भाषा अपने आप पहचानी जाएगी</b> — जोड़ते समय बताया जाएगा कि "
            "कौन-सी dictionary में जुड़ रहे हैं।"
        )
        target_label.set_xalign(0)
        target_label.set_line_wrap(True)
        box.pack_start(target_label, False, False, 6)

        hint = Gtk.Label()
        hint.set_markup(
            "<span size='small'>हर पंक्ति में एक शब्द — <b>word=meaning</b>, "
            "या Tab/comma से अलग। खाली पंक्तियाँ और # से शुरू पंक्तियाँ छोड़ दी जाती हैं।</span>"
        )
        hint.set_xalign(0)
        hint.set_line_wrap(True)
        box.pack_start(hint, False, False, 4)

        cat_row = Gtk.Box(spacing=8)
        cat_label = Gtk.Label(label=self.t("श्रेणी (Category):"))
        cat_row.pack_start(cat_label, False, False, 0)

        bulk_category = Gtk.ComboBoxText()
        for category in CATEGORIES:
            bulk_category.append_text(category)
        bulk_category.set_active(0)
        bulk_category.set_hexpand(True)
        cat_row.pack_start(bulk_category, True, True, 0)
        box.pack_start(cat_row, False, False, 6)

        scroller = Gtk.ScrolledWindow()
        scroller.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        view = Gtk.TextView()
        view.set_wrap_mode(Gtk.WrapMode.WORD)
        scroller.add(view)
        box.pack_start(scroller, True, True, 0)

        dialog.show_all()
        response = dialog.run()
        chosen_category = bulk_category.get_active_text() or CATEGORIES[0]
        buf = view.get_buffer()
        text = buf.get_text(buf.get_start_iter(), buf.get_end_iter(), True)
        dialog.destroy()

        if response != Gtk.ResponseType.OK:
            return

        detected = detect_bulk_direction(text)
        if detected and detected != self.current_mode:
            if detected == "H2E":
                self.rb_h2e.set_active(True)
            else:
                self.rb_e2h.set_active(True)
            self.current_mode = detected
            self.load_dictionary()
            self._set_status(
                "✓ " + ("हिन्दी → अंग्रेज़ी" if detected == "H2E" else "अंग्रेज़ी → हिन्दी"),
                "#86efac",
            )

        pairs, errors = parse_bulk_text(text, self.current_mode)
        if not pairs:
            self.show_message(
                Gtk.MessageType.WARNING, self.t("कुछ जोड़ने को नहीं मिला"),
                "\n".join(errors[:15]) or self.t("कोई valid पंक्ति नहीं मिली।"),
            )
            return

        self.push_undo()
        self.backup_before_change()

        def apply_bulk_category(key):
            if not key:
                return
            if chosen_category == CATEGORIES[0]:
                self.categories.pop((self.current_mode, key), None)
            else:
                self.categories[(self.current_mode, key)] = chosen_category

        added = unchanged = 0
        duplicates = []

        for key, value in pairs:
            existing = find_case_insensitive(self.dictionary, key)
            if existing is None:
                self.dictionary[key] = value
                apply_bulk_category(key)
                added += 1
            elif self.dictionary[existing] == value:
                unchanged += 1
                continue
            else:
                duplicates.append((existing, value, False))

        overwritten = skipped = 0
        if duplicates:
            chosen = self.ask_duplicates_list(duplicates)
            if chosen is None:
                return
            for item in duplicates:
                key, value = item[0], item[1]
                if key in chosen:
                    self.dictionary[key] = value
                    apply_bulk_category(key)
                    overwritten += 1
                else:
                    skipped += 1

        if not self.save_dictionary():
            return

        try:
            save_categories(self.dict_dir, self.categories)
        except OSError:
            pass

        total_valid = added + unchanged + overwritten + skipped
        message = (
            f"{added} नए शब्द जोड़े गए।\n"
            f"{overwritten} मौजूदा शब्द ओवरराइट किए।\n"
            f"{skipped} मौजूदा शब्द स्किप किए (आपने चुना)।\n"
            f"{unchanged} शब्द पहले से वही थे (अपने आप छोड़े गए)।\n\n"
            f"कुल valid पंक्तियाँ: {total_valid}"
        )
        if errors:
            message += f"\n\n{len(errors)} पंक्तियाँ अमान्य थीं:\n" + "\n".join(errors[:12])
        self.show_message(Gtk.MessageType.INFO, "Bulk Add", message)
        self.load_dictionary()

    def other_dictionary(self):
        path = self.h2e_dict_file if self.current_mode == "E2H" else self.e2h_dict_file
        if (
            getattr(self, "_other_cache_path", None) == path
            and getattr(self, "_other_cache", None) is not None
        ):
            return self._other_cache
        try:
            data = load_pairs(path)
        except Exception:
            data = {}
        self._other_cache_path = path
        self._other_cache = data
        return data

    def is_abbreviation(self, key):
        k = key.strip()
        if not k:
            return False
        if len(k) <= 12 and ("." in k or "/" in k):
            return True
        if re.fullmatch(r"[A-Z0-9]{2,8}", k):
            return True
        return False

    def guess_category(self, key, value):
        key_text = key.strip()
        value_text = (value or "").strip()
        blob = f"{key_text} {value_text}".lower()

        if self.is_abbreviation(key_text):
            return CATEGORIES[6]

        designations = (
            "officer", "clerk", "judge", "tehsildar", "patwari", "inspector",
            "constable", "peon", "driver", "guard", "manager", "director",
            "secretary", "superintendent", "munshi", "sipahi", "daroga",
            "adhyaksh", "sachiv", "adhikari", "अधिकारी", "क्लर्क", "न्यायाधीश",
            "तहसीलदार", "पटवारी", "निरीक्षक", "आरक्षक", "चपरासी", "चालक",
            "प्रबंधक", "निदेशक", "सचिव", "अध्यक्ष", "अभियंता", "शिक्षक", "मुंशी",
        )
        if any(word in blob for word in designations):
            return CATEGORIES[1]

        offices = (
            "office", "department", "vibhag", "karyalay", "collectorate",
            "court", "thana", "tehsil", "municipal", "panchayat", "division",
            "zone", "कार्यालय", "विभाग", "कलेक्ट्रेट", "न्यायालय", "थाना",
            "तहसील", "नगर पालिका", "पंचायत", "अनुभाग", "संभाग",
        )
        if any(word in blob for word in offices):
            return CATEGORIES[2]

        places = (
            "village", "nagar", "ward", "colony", "road", "marg", "gali",
            "mohalla", "post", "district", "zilla", "jila", "gram", "tola",
            "basti", "chowk", "square", "park", "bagh",
            "गाँव", "गांव", "नगर", "वार्ड", "कालोनी", "रोड", "मार्ग", "गली",
            "मोहल्ला", "डाक", "जिला", "ग्राम", "टोला", "बस्ती", "चौक", "बाग",
            "पुरा", "खेड़ा", "खुर्द", "कलां",
        )
        if any(word in blob for word in places):
            return CATEGORIES[3]

        institutions = (
            "bank", "ltd", "limited", "company", "corporation", "society",
            "institute", "university", "college", "school", "trust",
            "cooperative", "sahakari", "बैंक", "कंपनी", "निगम", "समिति",
            "संस्थान", "विश्वविद्यालय", "महाविद्यालय", "स्कूल", "न्यास", "सहकारी",
        )
        if any(word in blob for word in institutions):
            return CATEGORIES[5]

        if " " not in key_text and len(key_text) >= 3:
            other = self.other_dictionary()
            if key_text.isalpha() and key_text[:1].isupper() and value_text not in other:
                return CATEGORIES[4]

        return CATEGORIES[0]

    def on_classify_all(self, _widget=None):
        pending = [
            key for key in self.dictionary
            if (self.current_mode, key) not in self.categories
        ]
        if not pending:
            self.show_message(
                Gtk.MessageType.INFO, self.t("श्रेणी बाँटना"),
                "इस dictionary के सभी शब्दों की श्रेणी पहले से तय है।",
            )
            return

        if not self.confirm(
            self.t("श्रेणी बाँटें"),
            f"इस dictionary के {len(pending)} शब्दों को श्रेणी में बाँटा जाएगा।\n\n"
            "जिन शब्दों की श्रेणी पहले से तय है, वे नहीं बदलेंगे।",
        ):
            return

        counts = {}
        for key in pending:
            category = self.guess_category(key, self.dictionary.get(key, ""))
            self.categories[(self.current_mode, key)] = category
            counts[category] = counts.get(category, 0) + 1

        try:
            save_categories(self.dict_dir, self.categories)
        except OSError as exc:
            self.show_message(
                Gtk.MessageType.ERROR, self.t("श्रेणी सहेजी नहीं जा सकी"), str(exc)
            )
            return

        lines = [f"• {name}: {count}" for name, count in sorted(counts.items(), key=lambda x: -x[1])]
        self.show_message(
            Gtk.MessageType.INFO,
            self.t("श्रेणी बाँट दी गई"),
            f"{len(pending)} शब्दों की श्रेणी तय हुई:\n\n" + "\n".join(lines),
        )
        self.update_suggestions()

    def ask_duplicates_list(self, duplicates):
        dialog = Gtk.Dialog(
            title="पहले से मौजूद शब्द",
            transient_for=self.dialog_parent(),
            modal=True,
        )
        dialog.set_default_size(700, 440)
        dialog.add_button(self.t("रद्द करें"), Gtk.ResponseType.CANCEL)
        dialog.add_button("लागू करें", Gtk.ResponseType.OK)
        dialog.set_default_response(Gtk.ResponseType.OK)

        box = dialog.get_content_area()
        box.set_border_width(12)

        head = Gtk.Label()
        head.set_xalign(0)
        head.set_line_wrap(True)
        head.set_markup(
            f"<b>{len(duplicates)}</b> शब्द पहले से dictionary में मौजूद हैं।\n"
            "जिन शब्दों का अर्थ <b>बदलना</b> है, उन पर टिक लगाइए; "
            "बाकी पुराने अर्थ वैसे ही रहेंगे।"
        )
        box.pack_start(head, False, False, 6)

        tools = Gtk.Box(spacing=8)
        all_button = Gtk.Button(label="सभी चुनें")
        none_button = Gtk.Button(label="कोई नहीं")
        tools.pack_start(all_button, False, False, 0)
        tools.pack_start(none_button, False, False, 0)
        box.pack_start(tools, False, False, 4)

        scroller = Gtk.ScrolledWindow()
        scroller.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        inner.set_border_width(6)

        checks = {}
        for item in duplicates:
            key, value = item[0], item[1]
            old_value = self.dictionary.get(key, "")

            row = Gtk.Box(spacing=8)
            check = Gtk.CheckButton()
            checks[key] = check
            row.pack_start(check, False, False, 0)

            label = Gtk.Label()
            label.set_xalign(0)
            label.set_line_wrap(True)
            label.set_markup(
                f"<b>{GLib.markup_escape_text(key)}</b> — "
                f"पुराना: {GLib.markup_escape_text(old_value or '—')}  →  "
                f"नया: <b>{GLib.markup_escape_text(value or '—')}</b>"
            )
            row.pack_start(label, True, True, 0)
            inner.pack_start(row, False, False, 0)

        scroller.add(inner)
        box.pack_start(scroller, True, True, 0)

        def set_all(_widget, state):
            for check in checks.values():
                check.set_active(state)

        all_button.connect("clicked", set_all, True)
        none_button.connect("clicked", set_all, False)

        dialog.show_all()
        response = dialog.run()
        selected = {key for key, check in checks.items() if check.get_active()}
        dialog.destroy()

        if response != Gtk.ResponseType.OK:
            return None
        return selected

    def ask_duplicate_action(self, key, old_value, new_value, same_value=False):
        dialog = Gtk.Dialog(
            title=self.t("शब्द पहले से मौजूद है"),
            transient_for=self.dialog_parent(),
            modal=True,
        )
        dialog.set_default_size(640, 300)
        dialog.add_button(self.t("स्किप करें"), Gtk.ResponseType.NO)
        dialog.add_button(self.t("ओवरराइट करें"), Gtk.ResponseType.YES)
        dialog.add_button(self.t("सभी स्किप"), 100)
        dialog.add_button(self.t("सभी ओवरराइट"), 101)

        box = dialog.get_content_area()
        box.set_border_width(16)

        label = Gtk.Label()
        label.set_xalign(0)
        label.set_yalign(0)
        label.set_line_wrap(True)
        label.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        label.set_max_width_chars(64)
        label.set_width_chars(56)
        extra = "यह शब्द पहले से इसी meaning के साथ मौजूद है।\n\n" if same_value else ""
        direction_text = "हिन्दी → अंग्रेज़ी" if self.current_mode == "H2E" else "अंग्रेज़ी → हिन्दी"
        dict_name = os.path.basename(self.current_dict_file())

        label.set_markup(
            f"<b>{GLib.markup_escape_text(key)}</b> पहले से इस dictionary में मौजूद है:\n"
            f"<span size='small' foreground='#64748b'>{direction_text} — {dict_name}</span>\n\n"
            f"{extra}"
            f"पुराना अर्थ:  <b>{GLib.markup_escape_text(old_value or '—')}</b>\n"
            f"नया अर्थ:     <b>{GLib.markup_escape_text(new_value or '—')}</b>\n\n"
            "क्या करना है?\n"
            "• <b>स्किप</b> — पुराना अर्थ वैसा ही रहेगा\n"
            "• <b>ओवरराइट</b> — नया अर्थ लिख दिया जाएगा"
        )
        box.pack_start(label, False, False, 14)

        dialog.show_all()
        response = dialog.run()
        dialog.destroy()

        return {
            Gtk.ResponseType.YES: "overwrite",
            Gtk.ResponseType.NO: "skip",
            100: "skip_all",
            101: "overwrite_all",
        }.get(response, "skip")

    def on_import(self, _widget):
        chooser = Gtk.FileChooserDialog(
            title=self.t("Dictionary Import करें"),
            transient_for=self.dialog_parent(),
            action=Gtk.FileChooserAction.OPEN,
        )
        chooser.add_buttons(
            self.t("रद्द करें"), Gtk.ResponseType.CANCEL,
            "Import", Gtk.ResponseType.OK,
        )
        filter_text = Gtk.FileFilter()
        filter_text.set_name("Dictionary files (txt, csv, zip)")
        for pattern in ("*.txt", "*.csv", "*.zip"):
            filter_text.add_pattern(pattern)
        chooser.add_filter(filter_text)

        response = chooser.run()
        path = chooser.get_filename()
        chooser.destroy()

        if response != Gtk.ResponseType.OK or not path:
            return

        try:
            added, updated, skipped, errors = import_file(path, self.dict_dir, self.current_mode)
        except Exception as exc:
            self.show_message(
                Gtk.MessageType.ERROR, "Import Error", f"Import नहीं हो सका:\n\n{exc}"
            )
            return

        self.load_dictionary()
        message = f"जोड़े गए: {added}\nबदले गए: {updated}\nपहले से मौजूद: {skipped}"
        if errors:
            message += f"\n\nछोड़ी गई पंक्तियाँ: {len(errors)}"
        self.show_message(Gtk.MessageType.INFO, self.t("Import पूरा"), message)

    def on_export(self, _widget):
        chooser = Gtk.FileChooserDialog(
            title=self.t("Dictionary Export करें"),
            transient_for=self.dialog_parent(),
            action=Gtk.FileChooserAction.SAVE,
        )
        chooser.add_buttons(
            self.t("रद्द करें"), Gtk.ResponseType.CANCEL,
            "Export", Gtk.ResponseType.OK,
        )
        chooser.set_current_name("dm-office-dictionary-export.zip")
        chooser.set_do_overwrite_confirmation(True)

        response = chooser.run()
        path = chooser.get_filename()
        chooser.destroy()

        if response != Gtk.ResponseType.OK or not path:
            return
        if not path.endswith(".zip"):
            path += ".zip"

        try:
            export_zip(path, self.dict_dir)
        except Exception as exc:
            self.show_message(
                Gtk.MessageType.ERROR, "Export Error", f"Export नहीं हो सका:\n\n{exc}"
            )
            return

        self.show_message(Gtk.MessageType.INFO, self.t("Export पूरा"), f"सहेजा गया:\n{path}")

    def on_backups(self, _widget):
        dialog = Gtk.Dialog(
            title=self.t("Backups — देखें / Restore करें"),
            transient_for=self.dialog_parent(),
            modal=True,
        )
        dialog.set_default_size(620, 420)
        dialog.add_button(self.t("बंद करें"), Gtk.ResponseType.CLOSE)
        dialog.add_button(self.t("चुना Backup Restore करें"), Gtk.ResponseType.OK)
        dialog.add_button(self.t("अभी Backup बनाएँ"), Gtk.ResponseType.APPLY)

        box = dialog.get_content_area()
        store = Gtk.ListStore(str, str)
        view = Gtk.TreeView(model=store)
        for index, title_text in ((0, "Backup"), (1, self.t("आकार"))):
            renderer = Gtk.CellRendererText()
            column = Gtk.TreeViewColumn(title_text, renderer, text=index)
            view.append_column(column)

        scroller = Gtk.ScrolledWindow()
        scroller.add(view)
        box.pack_start(scroller, True, True, 0)

        def reload_backups():
            store.clear()
            for item in list_backups(self.user_data_dir):
                stamp = datetime.fromtimestamp(item["mtime"]).strftime("%Y-%m-%d %H:%M")
                size = f"{item['size'] / 1024:.0f} KB"
                store.append([f"{stamp} — {item['name'].split('_')[-1].replace('.zip', '')}", size])

        reload_backups()
        dialog.show_all()

        while True:
            response = dialog.run()
            if response == Gtk.ResponseType.APPLY:
                try:
                    create_backup(self.dict_dir, self.user_data_dir, tag="manual")
                except Exception as exc:
                    self.show_message(
                        Gtk.MessageType.ERROR, "Backup Error", f"Backup नहीं बन सका:\n\n{exc}"
                    )
                reload_backups()
                continue

            if response == Gtk.ResponseType.OK:
                selection = view.get_selection()
                model, active = selection.get_selected()
                if active is None:
                    self.show_message(
                        Gtk.MessageType.WARNING, self.t("कोई Backup नहीं चुना"),
                        self.t("पहले सूची से कोई backup चुनें।"),
                    )
                    continue

                backups = list_backups(self.user_data_dir)
                row = model.get_path(active).get_indices()[0]
                if row >= len(backups):
                    continue

                backup = backups[row]
                if not self.confirm(
                    self.t("Restore करें?"),
                    f"{backup['name']}\n\nइससे चालू dictionaries उस backup से बदल जाएँगी।",
                ):
                    continue

                try:
                    create_backup(self.dict_dir, self.user_data_dir, tag="before-restore")
                    restore_backup(backup["path"], self.dict_dir)
                except Exception as exc:
                    self.show_message(
                        Gtk.MessageType.ERROR, "Restore Error", f"Restore नहीं हो सका:\n\n{exc}"
                    )
                    continue

                self.categories = load_categories(self.dict_dir)
                self.load_dictionary()
                self.clear_fields()
                self.show_message(
                    Gtk.MessageType.INFO, self.t("Restore पूरा"),
                    self.t("Dictionaries वापस लौटा दी गईं।"),
                )
                break
            break

        dialog.destroy()

    # ------------------------------------------------------------
    # Dialogs
    # ------------------------------------------------------------
    def confirm(self, title, text):
        dialog = Gtk.MessageDialog(
            transient_for=self.dialog_parent(), modal=True,
            message_type=Gtk.MessageType.QUESTION,
            buttons=Gtk.ButtonsType.OK_CANCEL, text=title,
        )
        dialog.format_secondary_text(text)
        response = dialog.run()
        dialog.destroy()
        return response == Gtk.ResponseType.OK

    def show_message(self, message_type, title, text):
        dialog = Gtk.MessageDialog(
            transient_for=self.dialog_parent(), modal=True,
            message_type=message_type,
            buttons=Gtk.ButtonsType.OK, text=title,
        )
        dialog.format_secondary_text(text)
        dialog.run()
        dialog.destroy()


class DictionaryApp(Gtk.Window):
    """स्वतंत्र Dictionary Manager window (dm-office-tools-dictionary)।"""

    def __init__(self, theme=None, lang=None):
        super().__init__(title="DM Office Translator — Dictionary Manager")
        self.set_default_size(640, 840)
        self.set_resizable(True)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.get_style_context().add_class("dm-dict-window")

        self.panel = DictionaryPanel(theme=theme, lang=lang)
        self.add(self.panel)

        # Window icon from assets/logo
        icon_pb = self.panel.load_logo_pixbuf(256)
        if icon_pb is not None:
            self.set_icon(icon_pb)

        # Apply initial theme class to window too
        self.panel.apply_theme(self.panel.theme)

    def apply_theme(self, theme):
        self.panel.apply_theme(theme)

    def apply_language(self, lang):
        self.panel.apply_language(lang)

    def sync_from_app(self, theme=None, lang=None):
        self.panel.sync_from_app(theme=theme, lang=lang)


def main():
    app = DictionaryApp()
    app.connect("destroy", Gtk.main_quit)
    app.show_all()
    app.panel.update_action_state()
    Gtk.main()


if __name__ == "__main__":
    main()
