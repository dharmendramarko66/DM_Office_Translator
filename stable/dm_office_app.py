#!/usr/bin/env python3
"""DM Office Translator — Modern Dashboard UI (v3.14.0).

एक ही आधुनिक window में:
  * कॉम्पैक्ट इंडिगो header — लोगो, शीर्षक, नाम/संस्करण बैज, Feedback, Settings, Help, Language और Dark Mode स्विच
  * आधुनिक सेगमेंटेड मोड पट्टी — दिशा, Online/Hybrid/Offline मोड और डिक्शनरी स्टेटस चिप
  * तीन साफ कार्ड पैनल — Input Text, Translation/Result (बीच में गोल Swap बटन) और Dictionary Manager
  * नीचे 5 सॉफ्ट पेस्टल डिक्शनरी कैटेगरी कार्ड और मिनिमल स्टेटस बार
  * Settings पॉप-अप में Auto-Detect, Auto Capitalisation, Remove Extra Spaces, Theme और Font Size

टर्मिनल में:  dm-office-tools
"""

import datetime
import errno
import io
import os
import re
import sys
import threading

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk, Pango, PangoCairo  # noqa: E402

try:
    from soht_version import APP_VERSION
except ImportError:
    APP_VERSION = "3.14.0"

import english_to_hindi_hybrid as e2h_engine
import hindi_to_english_hybrid as h2e_engine
import smart_dictionary_manager as sdm

try:
    import text_options
except ImportError:  # pragma: no cover
    text_options = None

# v3.16.0–3.18.0 — बैच फ़ाइल अनुवाद और history
for _optional in ("batch_translate", "translation_history"):
    try:
        __import__(_optional)
    except ImportError:  # pragma: no cover
        pass
try:
    import batch_translate
except ImportError:  # pragma: no cover
    batch_translate = None
try:
    import translation_history
except ImportError:  # pragma: no cover
    translation_history = None

USER_DATA_DIR = os.path.expanduser("~/.dm_office_tools")
DICT_DIR = os.path.join(USER_DATA_DIR, "dictionary")
ONLINE_MARKER = os.path.join(USER_DATA_DIR, "transliteration_mode")
OFFLINE_ONLY_MARKER = os.path.join(USER_DATA_DIR, "offline_mode")
DICT_ONLINE_MARKER = os.path.join(USER_DATA_DIR, "dict_online_mode")
AUTO_DETECT_OFF_MARKER = os.path.join(USER_DATA_DIR, "auto_detect_off")
CLIPBOARD_WATCH_MARKER = os.path.join(USER_DATA_DIR, "clipboard_watch")  # v3.17.0
ICON_PATH = "/usr/share/dm-office-tools/dm-office-translator.png"
GITHUB_URL = "https://github.com/dharmendramarko66/DM_Office_Translator"
GITHUB_ISSUES_URL = GITHUB_URL + "/issues"

PANEL_MIN_WIDTH = 300   # v3.14.14 — छोटी स्क्रीन (1366×768) पर भी सब फ़िट रहे
_BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# आइकन खोजने के संभावित फोल्डर (ZIP पैक और सिस्टम पैकेज दोनों का समर्थन)
ICON_SEARCH_ROOTS = (
    "/usr/share/dm-office-tools/icons",
    "/usr/share/dm-office-tools/DM_Office_Translator_Icons",
    os.path.join(_BASE_DIR, "icons"),
    os.path.join(_BASE_DIR, "DM_Office_Translator_Icons"),
    os.path.join(_BASE_DIR, "..", "icons"),
    os.path.join(_BASE_DIR, "..", "DM_Office_Translator_Icons"),
)

FONT_SIZE_MAP = {
    "small": 16,
    "medium": 19,
    "large": 23,
}


def find_icon_file(name, variant="light"):
    """आधुनिक आइकन पैक से SVG या PNG फ़ाइल ढूँढें।

    variant: 'light', 'dark', 'white', 'category_light', 'category_dark', 'logo'
    """
    if variant == "logo":
        candidates = (
            "logo/dm_logo_128.png",
            "logo/dm_logo_256.png",
            "logo/dm_logo.svg",
            "dm_logo_128.png",
            "dm_logo.png",
        )
        for root in ICON_SEARCH_ROOTS:
            for rel in candidates:
                path = os.path.join(root, rel)
                if os.path.exists(path):
                    return path
        if os.path.exists(ICON_PATH):
            return ICON_PATH
        return None

    if variant in ("category_light", "category_dark"):
        suffix = "dark" if variant == "category_dark" else "light"
        rels = (
            f"png_categories/{name}_{suffix}.png",
            f"svg_categories/{name}_{suffix}.svg",
            f"{name}_{suffix}.png",
        )
    else:
        rels = (
            f"png_{variant}/{name}.png",
            f"svg_{variant}/{name}.svg",
            f"{name}.png",
            f"{name}.svg",
        )

    for root in ICON_SEARCH_ROOTS:
        for rel in rels:
            path = os.path.join(root, rel)
            if os.path.exists(path):
                return path
    return None


def load_icon_image(name, variant="light", size=18, fallback_glyph=""):
    """आइकन फ़ाइल से Gtk.Image बनाएँ; फ़ाइल न मिले तो साफ टेक्स्ट आइकन लौटाएँ।"""
    path = find_icon_file(name, variant=variant)
    if path:
        try:
            pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(path, size, size, True)
            img = Gtk.Image.new_from_pixbuf(pixbuf)
            return img
        except Exception:
            pass
    if fallback_glyph:
        lbl = Gtk.Label(label=fallback_glyph)
        return lbl
    return None


STRINGS = {
    "app_sub": {
        "hi": "स्मार्ट अनुवाद — स्मार्ट गवर्नेंस के लिए",
        "en": "Smart Translation for Smart Governance",
    },
    "mode": {"hi": "अनुवाद मोड :", "en": "Translation Mode :"},
    "dir_e2h": {"hi": "English → Hindi", "en": "English → Hindi"},
    "dir_h2e": {"hi": "Hindi → English", "en": "Hindi → English"},
    "offline_only": {"hi": "ऑफलाइन-ओनली", "en": "Offline-only"},
    "mode_online": {"hi": "ऑनलाइन मोड", "en": "Online Mode"},
    "auto_detect": {"hi": "स्वतः भाषा पहचान", "en": "Auto-Detect"},
    "auto_detect_sub": {
        "hi": "इनपुट की भाषा अपने आप पहचानें",
        "en": "Automatically detect input language",
    },
    "mode_dict_online": {"hi": "डिक्शनरी + ऑनलाइन", "en": "Dictionary + Online"},
    "mode_dict_offline": {"hi": "डिक्शनरी + ऑफलाइन", "en": "Dictionary + Offline"},
    "chip_ready": {"hi": "✓ Offline Dictionary Ready", "en": "✓ Offline Dictionary Ready"},
    "chip_online": {"hi": "● Online Mode Active", "en": "● Online Mode Active"},
    "input_title": {"hi": "इनपुट पाठ (Input Text)", "en": "Input Text"},
    "output_title": {"hi": "अनुवाद परिणाम (Result)", "en": "Translation / Result"},
    "paste": {"hi": "Paste", "en": "Paste"},
    "clear": {"hi": "Clear", "en": "Clear"},
    "batch": {"hi": "फ़ाइल", "en": "File"},
    "batch_title": {"hi": "पूरी फ़ाइल का अनुवाद (Batch)", "en": "Batch File Translation"},
    "batch_hint": {
        "hi": "CSV / Excel / TXT / Word फ़ाइल चुनें — मूल फ़ाइल कभी नहीं बदलती।",
        "en": "Pick a CSV / Excel / TXT / Word file — the original is never changed.",
    },
    "batch_column": {"hi": "कॉलम (खाली = सारे सेल)", "en": "Column (blank = all cells)"},
    "batch_preview": {"hi": "पहले 5 दिखाएँ", "en": "Preview 5"},
    "batch_run": {"hi": "अनुवाद करें और सहेजें", "en": "Translate & Save"},
    "batch_pick": {"hi": "फ़ाइल चुनें", "en": "Choose File"},
    "history": {"hi": "हिस्ट्री", "en": "History"},
    "history_title": {"hi": "हाल के अनुवाद", "en": "Recent Translations"},
    "history_empty": {"hi": "अभी कोई अनुवाद सहेजा नहीं गया।", "en": "No translations saved yet."},
    "history_search": {"hi": "हिस्ट्री में खोजें…", "en": "Search history…"},
    "history_clear": {"hi": "हिस्ट्री खाली करें", "en": "Clear History"},
    "no_bold": {"hi": "मोटा पाठ हल्का करें", "en": "Lighter bold text"},
    "no_bold_sub": {
        "hi": "हिंदी अक्षर धुँधले दिखें तो इसे चालू करें (नक़ली bold बंद हो जाता है)।",
        "en": "Turn on if Hindi letters look blurry (stops synthetic bold).",
    },
    "clipboard_watch": {"hi": "क्लिपबोर्ड देखें", "en": "Clipboard Watch"},
    "clipboard_watch_sub": {
        "hi": "कहीं से भी कॉपी करते ही अपने आप अनुवाद हो जाए।",
        "en": "Translate automatically as soon as you copy something.",
    },
    "swap": {"hi": "Swap", "en": "Swap"},
    "copy": {"hi": "कॉपी करें", "en": "Copy"},
    "print": {"hi": "प्रिंट करें", "en": "Print"},
    "save": {"hi": "सहेजें", "en": "Save"},
    "dict_title": {"hi": "Dictionary Manager", "en": "Dictionary Manager"},
    "btn_new": {"hi": "नया शब्द जोड़ें", "en": "Add New Word"},
    "btn_edit": {"hi": "सुधारें / खोजें / हटाएँ", "en": "Edit / Search / Delete"},
    "btn_bulk_main": {"hi": "एक साथ कई शब्द जोड़ें", "en": "Bulk Add Words"},
    "entries": {"hi": "कुल प्रविष्टियाँ", "en": "Total Entries"},
    "dict_e2h": {"hi": "अंग्रेज़ी-हिन्दी डिक्शनरी", "en": "English-Hindi Dictionary"},
    "dict_h2e": {"hi": "हिन्दी-अंग्रेज़ी डिक्शनरी", "en": "Hindi-English Dictionary"},
    "tips_title": {"hi": "त्वरित सुझाव (Quick Tips)", "en": "Quick Tips"},
    "tip1": {
        "hi": "तेज़ अनुवाद के लिए शब्दकोश का उपयोग करें।",
        "en": "Use the dictionary for fast translation.",
    },
    "tip2": {
        "hi": "स्थानीय एवं सरकारी शब्दों के लिए हाइब्रिड डिक्शनरी देखें।",
        "en": "Check the hybrid dictionary for local and official words.",
    },
    "tip3": {
        "hi": "गलती होने पर शब्द सुधारें और पुनः अनुवाद करें।",
        "en": "If something is wrong, correct the word and translate again.",
    },
    "settings_title": {"hi": "सेटिंग्स एवं विकल्प", "en": "Settings & Options"},
    "opt_cap": {"hi": "स्वतः कैपिटलाइजेशन", "en": "Auto Capitalisation"},
    "opt_cap_sub": {
        "hi": "वाक्य और शब्दों का पहला अक्षर बड़ा करें",
        "en": "Capitalise sentence and word beginnings",
    },
    "opt_space": {"hi": "अतिरिक्त स्पेस हटाएँ", "en": "Remove Extra Spaces"},
    "opt_space_sub": {
        "hi": "अनावश्यक खाली स्थान साफ़ करें",
        "en": "Strip redundant spacing automatically",
    },
    "theme_label": {"hi": "थीम (Theme)", "en": "Theme"},
    "theme_light": {"hi": "Light", "en": "Light"},
    "theme_dark": {"hi": "Dark", "en": "Dark"},
    "theme_system": {"hi": "System", "en": "System"},
    "font_size_label": {"hi": "फ़ॉन्ट आकार", "en": "Font Size"},
    "font_small": {"hi": "छोटा (Small)", "en": "Small"},
    "font_medium": {"hi": "मध्यम (Medium)", "en": "Medium"},
    "font_large": {"hi": "बड़ा (Large)", "en": "Large"},
    "done_close": {"hi": "बंद करें", "en": "Done / Close"},
    "usage_title": {"hi": "उचित उपयोग (Proper Use)", "en": "Proper Use"},
    "usage_text": {
        "hi": "यह टूल विशेष रूप से निजी/शासकीय कार्यालयों में डेटा एंट्री के कार्य को "
              "सरल, सटीक और तेज़ बनाने के उद्देश्य से विकसित किया गया है।",
        "en": "This tool is developed to make data-entry work in private and government "
              "offices simple, accurate and fast.",
    },
    "ready": {"hi": "तैयार…", "en": "Ready…"},
    "btn_feedback": {"hi": "सुझाव", "en": "Feedback"},
    "btn_settings": {"hi": "सेटिंग्स", "en": "Settings"},
    "btn_help": {"hi": "सहायता", "en": "Help"},
    "btn_language": {"hi": "भाषा", "en": "Language"},
    "btn_dark": {"hi": "डार्क मोड", "en": "Dark Mode"},
    "office_default": {
        "hi": "निजी / सरकारी कार्यालय",
        "en": "Private / Government Office",
    },
    "placeholder": {
        "hi": "यहाँ अंग्रेज़ी या हिन्दी में कोई भी पाठ लिखें…",
        "en": "Type any text here in English or Hindi…",
    },
    "feat1": {"hi": "हाइब्रिड डिक्शनरी", "en": "Hybrid Dictionary"},
    "feat1s": {"hi": "~5,000 शब्द", "en": "~5,000 words"},
    "feat2": {"hi": "जिला / तहसील / थाना", "en": "District / Tehsil / Thana"},
    "feat2s": {"hi": "विशेष शब्दावली", "en": "Special vocabulary"},
    "feat3": {"hi": "कार्यालयीन शब्दावली", "en": "Office Vocabulary"},
    "feat3s": {"hi": "Court, Revenue etc.", "en": "Court, Revenue etc."},
    "feat4": {"hi": "नाम, पद एवं पदनाम", "en": "Names & Designations"},
    "feat4s": {"hi": "Officer / Rank", "en": "Officer / Rank"},
    "feat5": {"hi": "स्थानीय शब्द", "en": "Local Words"},
    "feat5s": {"hi": "क्षेत्रीय शब्दावली", "en": "Regional vocabulary"},
}


def _read_setting(filename, default=""):
    try:
        with io.open(os.path.join(USER_DATA_DIR, filename), encoding="utf-8") as fh:
            value = fh.read().strip()
        return value or default
    except OSError:
        return default


def _write_setting(filename, value):
    try:
        os.makedirs(USER_DATA_DIR, exist_ok=True)
        with io.open(os.path.join(USER_DATA_DIR, filename), "w", encoding="utf-8") as fh:
            fh.write(str(value))
        return True
    except OSError:
        return False


def current_language():
    val = _read_setting("ui_language", "hi").lower()
    return val if val in ("hi", "en") else "hi"


def save_language(lang):
    return _write_setting("ui_language", lang)


# v3.14.14 — ऐप के "Adwaita" सेट करने से पहले का असली थीम नाम
SAVED_SYSTEM_THEME = ""


def remember_system_theme():
    """सिस्टम की मूल GTK थीम का नाम याद रखें (एक ही बार)।"""
    global SAVED_SYSTEM_THEME
    if SAVED_SYSTEM_THEME:
        return SAVED_SYSTEM_THEME
    try:
        settings = Gtk.Settings.get_default()
        if settings is not None:
            SAVED_SYSTEM_THEME = settings.get_property("gtk-theme-name") or ""
    except Exception:
        SAVED_SYSTEM_THEME = ""
    return SAVED_SYSTEM_THEME


def gnome_interface_settings():
    """v3.14.12 — Gio की सेटिंग्स सिर्फ़ तब लौटाएँ जब ज़रूरी key मौजूद हो।

    गैर-मौजूद key पढ़ने पर GLib-GIO-ERROR प्रक्रिया को ही मार देता है (Python का
    try/except उसे नहीं पकड़ सकता) — इसीलिए पहले schema से जाँच ज़रूरी है।
    """
    try:
        from gi.repository import Gio

        schema_source = Gio.SettingsSchemaSource.get_default()
        schema = schema_source.lookup("org.gnome.desktop.interface", True)
        if schema is None or not schema.has_key("color-scheme"):
            return None
        return Gio.Settings.new("org.gnome.desktop.interface")
    except Exception:
        return None


def detect_system_dark():
    """v3.14.12 — सिस्टम की असली पसंद: GNOME का color-scheme, वरना थीम का नाम।"""
    try:
        source = gnome_interface_settings()
        scheme = ""
        if source is not None:
            scheme = (source.get_string("color-scheme") or "").strip().lower()
        if scheme == "prefer-dark":
            return True
        if scheme == "prefer-light":
            return False
        # v3.14.13 — यहाँ Gio से "gtk-theme-name" पढ़ना ही crash की जड़ था
        # (यह key org.gnome.desktop.interface में नहीं होती)। अब सिर्फ़ GTK से पूछते हैं।
    except Exception:
        pass

    try:
        settings = Gtk.Settings.get_default()
        if settings is not None:
            name = settings.get_property("gtk-theme-name") or ""
            # v3.14.14 — अगर हमने खुद "Adwaita" सेट किया है तो वह भरोसेमंद नहीं
            if name.strip().lower() in ("", "adwaita"):
                name = SAVED_SYSTEM_THEME or name
            return "dark" in name.lower()
    except Exception:
        pass
    return False


def current_theme():
    val = _read_setting("ui_theme", "light").lower()
    return val if val in ("light", "dark", "system") else "light"


def save_theme(theme):
    return _write_setting("ui_theme", theme)


# v3.17.2 — देवनागरी वाला फ़ॉन्ट सबसे पहले: हिंदी और अंग्रेज़ी एक ही
# family से बनें, वरना मिश्रित पंक्ति में दो फ़ॉन्ट मिलकर धुँधली लगती है।
FONT_STACK = (
    '"Noto Sans Devanagari", "Noto Sans", "Lohit Devanagari", "Mangal", '
    '"Inter", "DejaVu Sans", sans-serif'
)


def current_font_size():
    val = _read_setting("ui_font_size", "medium").lower()
    return val if val in FONT_SIZE_MAP else "medium"


def no_bold_enabled():
    """v3.17.2 — मोटे अक्षर बंद (धुँधलापन दूर करने का सीधा उपाय)।"""
    return _read_setting("ui_no_bold", "0").strip() in ("1", "true", "yes", "on")


def save_no_bold(enabled):
    return _write_setting("ui_no_bold", "1" if enabled else "0")


def save_font_size(size_key):
    return _write_setting("ui_font_size", size_key)


OFFICE_NAME = _read_setting("office_name")
USER_DISPLAY_NAME = _read_setting("user_name", "Dharmendra Marko")
MAX_CHARS = 5000


def apply_font_rendering():
    """v3.17.2 — देवनागरी साफ़ दिखे।

    कुछ सिस्टम पर hinting/antialiasing बंद रह जाता है, तब हिंदी के छोटे
    अक्षर धुँधले लगते हैं। यहाँ सिर्फ़ तब बदला जाता है जब वे बंद मिलें —
    उपयोगकर्ता की अपनी सेटिंग ज़बरदस्ती नहीं बदली जाती।
    """
    try:
        settings = Gtk.Settings.get_default()
        if settings is None:
            return

        def current(prop, default=None):
            try:
                return settings.get_property(prop)
            except Exception:
                return default

        if current("gtk-xft-antialias", 1) in (0, False):
            settings.set_property("gtk-xft-antialias", 1)
        if current("gtk-xft-hinting", 1) in (0, False):
            settings.set_property("gtk-xft-hinting", 1)
        hint_style = str(current("gtk-xft-hintstyle", "") or "")
        if hint_style in ("", "hintnone"):
            settings.set_property("gtk-xft-hintstyle", "hintslight")
    except Exception:
        pass


def build_css(dark=False, font_px=19, no_bold=False):
    """आधुनिक Light और Dark थीम के लिए GTK 3.0 CSS बनाएँ।"""
    if not dark:
        c = {
            "win_bg": "#F1F5F9",
            "text": "#1E293B",
            "muted": "#64748B",
            "header_bg": "linear-gradient(90deg, #162252, #1E2E6E)",
            "header_border": "#263882",
            "header_pill_bg": "rgba(255, 255, 255, 0.10)",
            "header_pill_border": "rgba(255, 255, 255, 0.22)",
            "header_hover": "rgba(255, 255, 255, 0.14)",
            "card_bg": "#FFFFFF",
            "card_border": "#E2E8F0",
            "subcard_bg": "#F8FAFC",
            "input_bg": "#FFFFFF",
            "input_border": "#CBD5E1",
            "input_focus": "#3B82F6",
            "seg_bg": "#F1F5F9",
            "seg_border": "#CBD5E1",
            "seg_text": "#334155",
            "seg_active_bg": "#1E2E6E",
            "seg_active_text": "#FFFFFF",
            "btn_bg": "#FFFFFF",
            "btn_text": "#1E293B",
            "btn_border": "#CBD5E1",
            "btn_hover": "#F1F5F9",
            "btn_primary_bg": "#1E2E6E",
            "btn_primary_hover": "#2B3F8F",
            "btn_primary_text": "#FFFFFF",
            "swap_bg": "#FFFFFF",
            "swap_border": "#93C5FD",
            "swap_text": "#1D4ED8",
            "swap_hover": "#EFF6FF",
            "chip_ok_bg": "#ECFDF5",
            "chip_ok_text": "#047857",
            "chip_ok_border": "#A7F3D0",
            "chip_warn_bg": "#FFFBEB",
            "chip_warn_text": "#B45309",
            "chip_warn_border": "#FDE68A",
            "footer_bg": "#0F172A",
            "footer_text": "#CBD5E1",
            "popover_bg": "#FFFFFF",
            "popover_border": "#CBD5E1",
            "divider": "#E2E8F0",
            "cat_title": "#0F172A",
            "cat_sub": "#64748B",
        }
    else:
        c = {
            "win_bg": "#0F172A",
            "text": "#F1F5F9",
            "muted": "#94A3B8",
            "header_bg": "linear-gradient(90deg, #0B1120, #172554)",
            "header_border": "#1E293B",
            "header_pill_bg": "rgba(255, 255, 255, 0.08)",
            "header_pill_border": "rgba(148, 163, 184, 0.28)",
            "header_hover": "rgba(255, 255, 255, 0.12)",
            "card_bg": "#1E293B",
            "card_border": "#334155",
            "subcard_bg": "#162032",
            "input_bg": "#162032",
            "input_border": "#334155",
            "input_focus": "#3B82F6",
            "seg_bg": "#162032",
            "seg_border": "#334155",
            "seg_text": "#CBD5E1",
            "seg_active_bg": "#2563EB",
            "seg_active_text": "#FFFFFF",
            "btn_bg": "#1E293B",
            "btn_text": "#E2E8F0",
            "btn_border": "#475569",
            "btn_hover": "#283548",
            "btn_primary_bg": "#2563EB",
            "btn_primary_hover": "#3B82F6",
            "btn_primary_text": "#FFFFFF",
            "swap_bg": "#1E293B",
            "swap_border": "#3B82F6",
            "swap_text": "#60A5FA",
            "swap_hover": "#283548",
            "chip_ok_bg": "#064E3B",
            "chip_ok_text": "#6EE7B7",
            "chip_ok_border": "#047857",
            "chip_warn_bg": "#451A03",
            "chip_warn_text": "#FCD34D",
            "chip_warn_border": "#B45309",
            "footer_bg": "#090E1A",
            "footer_text": "#94A3B8",
            "popover_bg": "#1E293B",
            "popover_border": "#475569",
            "divider": "#334155",
            "cat_title": "#F1F5F9",
            "cat_sub": "#94A3B8",
        }

    css = f"""
window {{
    background-color: {c["win_bg"]};
    color: {c["text"]};
    font-family: {FONT_STACK};
    font-size: 14px;
}}

/* ---- Top Header Banner ---- */
.banner {{
    background-image: {c["header_bg"]};
    border-bottom: 1px solid {c["header_border"]};
    padding: 10px 18px;
}}
.logo-dm {{
    color: #FDE047;
    font-size: 28px;   /* v3.14.8 — शीर्षक थोड़ा बड़ा */
    font-weight: 800;
}}
.logo-rest {{
    color: #FFFFFF;
    font-size: 28px;
    font-weight: 700;
}}
.banner-sub {{
    color: #93C5FD;
    font-size: 13px;
}}
.user-pill {{
    background-color: {c["header_pill_bg"]};
    border: 1px solid {c["header_pill_border"]};
    border-radius: 18px;
    padding: 5px 14px;
}}
.user-pill-label {{
    color: #E2E8F0;
    font-size: 12px;
    font-weight: 600;
}}
button.header-action {{
    background-image: none;
    background-color: transparent;
    color: #E2E8F0;
    border: 1px solid transparent;
    border-radius: 8px;
    padding: 4px 10px;
    box-shadow: none;
}}
button.header-action:hover {{
    background-color: {c["header_hover"]};
    border-color: {c["header_pill_border"]};
}}
.header-action-label {{
    color: #E2E8F0;
    font-size: 11px;
    font-weight: 500;
}}
button.winbtn {{
    background-image: none;
    background-color: transparent;
    color: #CBD5E1;
    border: none;
    border-radius: 6px;
    padding: 2px 8px;
    min-width: 26px;
    min-height: 24px;
    font-size: 12px;
    font-weight: bold;
    box-shadow: none;
}}
button.winbtn:hover {{
    background-color: rgba(255, 255, 255, 0.14);
    color: #FFFFFF;
}}
button.winbtn-close:hover {{
    background-color: #DC2626;
    color: #FFFFFF;
}}

/* ---- Mode Toolbar ---- */
.mode-bar {{
    background-color: {c["card_bg"]};
    border: 1px solid {c["card_border"]};
    border-radius: 12px;
    padding: 8px 14px;
}}
.mode-title {{
    color: {c["text"]};
    font-size: 13px;
    font-weight: 700;
}}
.seg-group {{
    background-color: {c["seg_bg"]};
    border: 1px solid {c["seg_border"]};
    border-radius: 9px;
    padding: 3px;
}}
radiobutton.seg-btn {{
    background-image: none;
    background-color: transparent;
    color: {c["seg_text"]};
    border: none;
    border-radius: 7px;
    padding: 5px 12px;
    font-size: 13px;
    font-weight: 500;
    box-shadow: none;
}}
radiobutton.seg-btn:hover {{
    background-color: {c["btn_hover"]};
}}
radiobutton.seg-btn:checked {{
    background-image: none;
    background-color: {c["seg_active_bg"]};
    color: {c["seg_active_text"]};
    border: 1px solid {c["seg_active_bg"]};
    font-weight: 700;
}}

/* v3.14.10 — चुने हुए विकल्प पर नीली रेखा, ताकि डार्क में भी साफ़ दिखे */
radiobutton.seg-btn:checked label {{
    color: {c["seg_active_text"]};
    font-weight: 700;
}}
.chip-ok {{
    background-color: {c["chip_ok_bg"]};
    color: {c["chip_ok_text"]};
    border: 1px solid {c["chip_ok_border"]};
    border-radius: 16px;
    padding: 5px 14px;
    font-size: 12px;
    font-weight: 700;
}}
.chip-warn {{
    background-color: {c["chip_warn_bg"]};
    color: {c["chip_warn_text"]};
    border: 1px solid {c["chip_warn_border"]};
    border-radius: 16px;
    padding: 5px 14px;
    font-size: 12px;
    font-weight: 700;
}}

/* ---- Clean Cards ---- */
.card {{
    background-color: {c["card_bg"]};
    border: 1px solid {c["card_border"]};
    border-radius: 14px;
}}
.card-header {{
    padding: 12px 16px 8px 16px;
}}
.card-title {{
    color: {c["text"]};
    font-size: 15px;
    font-weight: 700;
}}
.card-divider {{
    background-color: {c["divider"]};
    min-height: 1px;
}}
.subcard {{
    background-color: {c["subcard_bg"]};
    border: 1px solid {c["card_border"]};
    border-radius: 10px;
    padding: 12px;
}}

/* ---- TextViews ---- */
textview {{
    background-color: {c["input_bg"]};
    color: {c["text"]};
    border-radius: 10px;
    font-size: {font_px}px;
}}
textview text {{
    background-color: {c["input_bg"]};
    color: {c["text"]};
}}
scrolledwindow.editor-frame {{
    background-color: {c["input_bg"]};
    border: 1px solid {c["input_border"]};
    border-radius: 10px;
}}
/* ---- v3.14.5 — कीबोर्ड से टैब करने पर फ़ोकस साफ़ दिखे ---- */
/* v3.14.7 — यह सिर्फ़ कीबोर्ड (Tab) से चलने पर लगे, माउस क्लिक पर नहीं */
.kbd-nav button:focus,
.kbd-nav button:focus:hover,
.kbd-nav radiobutton:focus,
.kbd-nav switch:focus {{
    box-shadow: 0 0 0 3px #1D4ED8 inset, 0 0 0 2px #1D4ED8;
    border-color: #1D4ED8;
}}

/* लेबल भी सिर्फ़ कीबोर्ड मोड में */
.kbd-nav button:focus label,
.kbd-nav radiobutton:focus label {{
    font-weight: 700;
    color: #1D4ED8;
}}

scrolledwindow.editor-frame:focus-within {{
    border: 1px solid {c["input_focus"]};
}}
.counter-label {{
    color: {c["muted"]};
    font-size: 12px;
}}
.placeholder-text {{
    color: {c["muted"]};
    font-size: 15px;
}}

/* ---- Modern Flat Buttons ---- */
button.outline-btn {{
    background-image: none;
    background-color: {c["btn_bg"]};
    color: {c["btn_text"]};
    border: 1px solid {c["btn_border"]};
    border-radius: 9px;
    padding: 8px 14px;
    font-size: 13px;
    font-weight: 600;
    box-shadow: none;
}}
button.outline-btn:hover {{
    background-color: {c["btn_hover"]};
    border-color: {c["input_focus"]};
}}
button.primary-btn {{
    background-image: none;
    background-color: {c["btn_primary_bg"]};
    color: {c["btn_primary_text"]};
    border: 1px solid {c["btn_primary_bg"]};
    border-radius: 9px;
    padding: 8px 16px;
    font-size: 13px;
    font-weight: 700;
    box-shadow: none;
}}
button.primary-btn:hover {{
    background-color: {c["btn_primary_hover"]};
    border-color: {c["btn_primary_hover"]};
}}
button.swap-circle {{
    background-image: none;
    background-color: {c["swap_bg"]};
    color: {c["swap_text"]};
    border: 2px solid {c["swap_border"]};
    border-radius: 22px;
    min-width: 40px;
    min-height: 40px;
    padding: 0;
    font-size: 18px;
    font-weight: bold;
    box-shadow: none;
}}
button.swap-circle:hover {{
    background-color: {c["swap_hover"]};
}}

/* ---- Dictionary Stats ---- */
.stat-label {{
    color: {c["muted"]};
    font-size: 13px;
}}
.stat-value {{
    color: {c["text"]};
    font-size: 13px;
    font-weight: 700;
}}
.stat-total-label {{
    color: {c["text"]};
    font-size: 13px;
    font-weight: 700;
}}
.stat-total-value {{
    color: {c["text"]};
    font-size: 14px;
    font-weight: 800;
}}

/* ---- Bottom Category Strip ---- */
.cat-card {{
    background-color: {c["card_bg"]};
    border: 1px solid {c["card_border"]};
    border-radius: 12px;
    padding: 10px 12px;
}}
.cat-title {{
    color: {c["cat_title"]};
    font-size: 13px;
    font-weight: 700;
}}
.cat-sub {{
    color: {c["cat_sub"]};
    font-size: 11px;
}}

/* ---- Popover (Settings & Language) ---- */
popover {{
    background-color: {c["popover_bg"]};
    color: {c["text"]};
    border: 1px solid {c["popover_border"]};
    border-radius: 14px;
}}
.popover-title {{
    color: {c["text"]};
    font-size: 15px;
    font-weight: 700;
}}
.setting-title {{
    color: {c["text"]};
    font-size: 13px;
    font-weight: 600;
}}
.setting-sub {{
    color: {c["muted"]};
    font-size: 11px;
}}

/* ---- Footer Status Bar ---- */
.footer {{
    background-color: {c["footer_bg"]};
    padding: 7px 16px;
}}
.footer-label {{
    color: {c["footer_text"]};
    font-size: 12px;
}}
"""
    # v3.17.2 — "मोटा पाठ बंद" चालू हो तो सारे bold हल्के: जिन फ़ॉन्ट में
    # सच्चा bold नहीं होता (Lohit, Mangal), वहाँ GTK नक़ली bold बनाता है
    # और देवनागरी धुँधली दिखती है।
    if no_bold:
        css = re.sub(
            r"font-weight:\s*(?:700|800|900|bold);", "font-weight: 500;", css
        )
    return css.encode("utf-8")


class BatchDialog(Gtk.Dialog):
    """पूरी फ़ाइल का अनुवाद (v3.16.0)।

    CSV/Excel कॉलम, TXT और Word — layout वैसा ही रहता है और मूल फ़ाइल
    कभी नहीं बदलती; नतीजा नई फ़ाइल में सहेजा जाता है।
    """

    def __init__(self, parent, lang="hi", translator_for=None):
        super().__init__(
            title="पूरी फ़ाइल का अनुवाद (Batch)" if lang == "hi"
            else "Batch File Translation",
            transient_for=parent,
            modal=False,
        )
        self.lang = lang
        self.translator_for = translator_for or (lambda _direction: None)
        self.source_path = None
        self._busy = False

        self.set_default_size(680, 560)
        self.set_border_width(12)

        box = self.get_content_area()
        box.set_spacing(10)

        hint = Gtk.Label(
            label="CSV / Excel / TXT / Word / ODT / ODS फ़ाइल चुनें — मूल फ़ाइल कभी नहीं बदलती।"
            if lang == "hi" else
            "Pick a CSV / Excel / TXT / Word / ODT / ODS file — the original is never changed."
        )
        hint.set_xalign(0)
        hint.set_line_wrap(True)
        box.pack_start(hint, False, False, 0)

        row = Gtk.Box(spacing=8)
        self.file_label = Gtk.Label(label="—")
        self.file_label.set_xalign(0)
        self.file_label.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
        pick = Gtk.Button(label="फ़ाइल चुनें" if lang == "hi" else "Choose File")
        pick.connect("clicked", self.on_pick_file)
        row.pack_start(self.file_label, True, True, 0)
        row.pack_start(pick, False, False, 0)
        box.pack_start(row, False, False, 0)

        options = Gtk.Box(spacing=10)
        self.direction_combo = Gtk.ComboBoxText()
        self.direction_combo.append("E2H", "English → Hindi")
        self.direction_combo.append("H2E", "Hindi → English")
        self.direction_combo.set_active(0)

        self.column_entry = Gtk.Entry()
        self.column_entry.set_placeholder_text(
            "कॉलम का नाम या नंबर (खाली = सारे सेल)"
            if lang == "hi" else "Column name or number (blank = all cells)"
        )
        self.column_entry.set_hexpand(True)

        options.pack_start(self.direction_combo, False, False, 0)
        options.pack_start(self.column_entry, True, True, 0)
        box.pack_start(options, False, False, 0)

        # v3.17.1 — पुराने नॉन-यूनिकोड फ़ॉन्ट (Kruti Dev 010) वाली फ़ाइलें
        self.legacy_check = Gtk.CheckButton(
            label="पुराना फ़ॉन्ट (Kruti Dev) → पहले यूनिकोड में बदलें"
            if lang == "hi" else
            "Old font (Kruti Dev) → convert to Unicode first"
        )
        self.legacy_check.set_active(True)
        self.legacy_check.set_tooltip_text(
            "सरकारी फ़ाइलें अक्सर Kruti Dev 010 में होती हैं; उनमें हिंदी सीधे "
            "सहेजी नहीं होती। यह चालू रहे तो पहले यूनिकोड, फिर अनुवाद होता है।"
            if lang == "hi" else
            "Office files are often typed in Kruti Dev 010; Hindi is not stored "
            "as Unicode there. Keep this on to convert first, then translate."
        )
        box.pack_start(self.legacy_check, False, False, 0)

        scroller = Gtk.ScrolledWindow()
        scroller.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        scroller.set_min_content_height(220)
        self.preview_view = Gtk.TextView()
        self.preview_view.set_editable(False)
        self.preview_view.set_wrap_mode(Gtk.WrapMode.WORD)
        scroller.add(self.preview_view)
        box.pack_start(scroller, True, True, 0)

        buttons = Gtk.Box(spacing=8)
        self.btn_preview = Gtk.Button(
            label="पहले 5 दिखाएँ" if lang == "hi" else "Preview 5"
        )
        self.btn_preview.connect("clicked", self.on_preview)
        self.btn_run = Gtk.Button(
            label="अनुवाद करें और सहेजें" if lang == "hi" else "Translate & Save"
        )
        self.btn_run.get_style_context().add_class("suggested-action")
        self.btn_run.connect("clicked", self.on_run)
        close = Gtk.Button(label="बंद करें" if lang == "hi" else "Close")
        close.connect("clicked", lambda *_: self.destroy())

        buttons.pack_start(self.btn_preview, False, False, 0)
        buttons.pack_start(self.btn_run, True, True, 0)
        buttons.pack_start(close, False, False, 0)
        box.pack_start(buttons, False, False, 0)

        self.show_all()

    # ---------------- helpers ----------------
    def _set_text(self, text):
        self.preview_view.get_buffer().set_text(text or "")

    def _direction(self):
        return self.direction_combo.get_active_id() or "E2H"

    def _column(self):
        text = self.column_entry.get_text().strip()
        if not text:
            return None
        return int(text) if text.isdigit() else text

    def on_pick_file(self, _widget=None):
        if batch_translate is None:
            self._set_text("batch_translate module नहीं मिला।")
            return
        dialog = Gtk.FileChooserDialog(
            title="फ़ाइल चुनें" if self.lang == "hi" else "Choose file",
            transient_for=self,
            action=Gtk.FileChooserAction.OPEN,
        )
        dialog.add_buttons(
            Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL,
            Gtk.STOCK_OPEN, Gtk.ResponseType.OK,
        )
        file_filter = Gtk.FileFilter()
        file_filter.set_name("CSV / Excel / TXT / Word / ODT / ODS")
        for extension in (".csv", ".tsv", ".txt", ".md", ".xlsx", ".docx", ".odt", ".ods"):
            file_filter.add_pattern(f"*{extension}")
        dialog.add_filter(file_filter)
        if dialog.run() == Gtk.ResponseType.OK:
            self.source_path = dialog.get_filename()
            self.file_label.set_text(os.path.basename(self.source_path))
            self.on_preview()
        dialog.destroy()

    def on_preview(self, _widget=None):
        if batch_translate is None:
            self._set_text("batch_translate module नहीं मिला।")
            return
        if not self.source_path:
            self._set_text("पहले फ़ाइल चुनें।" if self.lang == "hi" else "Pick a file first.")
            return
        translate = self.translator_for(self._direction())
        if translate is None:
            self._set_text("अनुवाद इंजन उपलब्ध नहीं।")
            return
        self._set_text("⏳ प्रतीक्षा करें…")
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        try:
            report = batch_translate.translate_file(
                self.source_path, None, translate,
                column=self._column(), direction=self._direction(), max_rows=5,
                legacy=self.legacy_check.get_active(),
            )
        except Exception as exc:
            self._set_text(f"त्रुटि: {exc}")
            return
        self._set_text(report.as_text())

    def on_run(self, _widget=None):
        if self._busy or batch_translate is None:
            return
        if not self.source_path:
            self._set_text("पहले फ़ाइल चुनें।" if self.lang == "hi" else "Pick a file first.")
            return

        suggested = batch_translate.default_output_path(
            self.source_path, self._direction()
        )
        dialog = Gtk.FileChooserDialog(
            title="कहाँ सहेजें" if self.lang == "hi" else "Save as",
            transient_for=self,
            action=Gtk.FileChooserAction.SAVE,
        )
        dialog.add_buttons(
            Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL,
            Gtk.STOCK_SAVE, Gtk.ResponseType.OK,
        )
        dialog.set_do_overwrite_confirmation(True)
        dialog.set_current_name(os.path.basename(suggested))
        if dialog.run() != Gtk.ResponseType.OK:
            dialog.destroy()
            return
        target = dialog.get_filename()
        dialog.destroy()

        translate = self.translator_for(self._direction())
        if translate is None:
            self._set_text("अनुवाद इंजन उपलब्ध नहीं।")
            return

        self._busy = True
        self.btn_run.set_sensitive(False)
        self._set_text("⏳ फ़ाइल का अनुवाद चल रहा है… बड़ी फ़ाइल में समय लगेगा।")

        def worker():
            try:
                report = batch_translate.translate_file(
                    self.source_path, target, translate,
                    column=self._column(), direction=self._direction(),
                    legacy=self.legacy_check.get_active(),
                )
                GLib.idle_add(self._finish, report.as_text(), None)
            except Exception as exc:      # pragma: no cover - GUI only
                GLib.idle_add(self._finish, None, exc)

        threading.Thread(target=worker, daemon=True).start()

    def _finish(self, text, error):
        self._busy = False
        self.btn_run.set_sensitive(True)
        if error is not None:
            self._set_text(f"त्रुटि: {error}")
        else:
            self._set_text("✅ तैयार\n\n" + (text or ""))
        return False


class Dashboard(Gtk.Window):

    def __init__(self):
        super().__init__(title="DM Office Translator")

        try:
            GLib.set_prgname("dm-office-tools")
            GLib.set_application_name("DM Office Translator")
        except Exception:
            pass
        try:
            self.set_wmclass("dm-office-tools", "dm-office-tools")
        except Exception:
            pass

        try:
            screen = Gdk.Screen.get_default()
            screen_width = screen.get_width() if screen else 1360
            screen_height = screen.get_height() if screen else 860
        except Exception:
            screen_width, screen_height = 1360, 860

        self.set_default_size(
            min(1360, int(screen_width * 0.94)),
            min(860, int(screen_height * 0.90)),
        )
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_decorated(False)

        self.add_events(Gdk.EventMask.KEY_PRESS_MASK)
        self.connect("key-press-event", self.on_window_key_press)
        # v3.15.2 — Alt+T / dm-office-tools-mode से मोड बदले तो ऐप तुरंत दिखाए
        self.connect("focus-in-event", self._on_window_focus_in)
        # v3.14.7 — फ़ोकस रेखा सिर्फ़ कीबोर्ड से चलने पर
        self.connect("key-press-event", self.on_kbd_nav_key)
        self.connect("button-press-event", self.on_mouse_nav)

        logo_file = find_icon_file("logo", variant="logo")
        if logo_file and os.path.exists(logo_file):
            try:
                self.set_icon_from_file(logo_file)
            except Exception:
                pass

        self._system_watch = None
        self.direction = "E2H"
        self.lang = current_language()
        try:
            self.watch_system_theme()   # v3.14.10
        except Exception:
            pass

        # v3.14.9 — सिस्टम की थीम अपनी CSS लगाने से पहले पढ़ लें
        self.theme_mode = current_theme()
        self._system_dark = detect_system_dark()
        self.dark_mode = (
            self._system_dark if self.theme_mode == "system" else self.theme_mode == "dark"
        )
        self.font_size_key = current_font_size()
        # v3.17.2 — "मोटा पाठ बंद" (देवनागरी का धुँधलापन दूर करने के लिए)
        self.no_bold_state = no_bold_enabled()
        # v3.14.14 — एक समय में एक ही अनुवाद (इंजन thread-safe नहीं है)
        self._translate_lock = threading.Lock()
        self._suppress_auto_detect = False
        self._applied_mode = self.theme_mode
        self._system_theme_name = remember_system_theme()
        self._clock_source = None
        self._dict_watch_source = None
        self._auto_source = None
        self._on_input_changed_id = None
        self.dict_entries = {}
        self.managers = []
        self._css_provider = None
        self._last_unknown_words = []

        # विकल्पों की स्थिति (Settings पॉप-अप बंद होने पर भी उपलब्ध रहे)
        self._auto_detect_state = not os.path.exists(AUTO_DETECT_OFF_MARKER)
        self._opt_cap_state = text_options.capitalise_enabled() if text_options else True
        self._opt_space_state = text_options.spaces_enabled() if text_options else True

        os.makedirs(DICT_DIR, exist_ok=True)

        # v3.17.2 — पहले फ़ॉन्ट rendering, फिर CSS
        apply_font_rendering()
        self.apply_theme_css()
        self.build_ui()
        self.refresh_online_state()
        self.tick_clock()

        GLib.idle_add(self._deferred_startup)
        # v3.14.14 — टाइमर IDs सहेजें, ताकि बंद होते समय साफ़ किए जा सकें
        self._clock_source = GLib.timeout_add_seconds(30, self.tick_clock)
        self.connect("destroy", self.on_dashboard_destroy)

    # ------------------------------------------------------------
    # Theme & helpers
    # ------------------------------------------------------------
    def _t(self, hindi, english):
        """v3.14.14 — स्टेटस/टूलटिप के लिए द्विभाषी पाठ।"""
        return english if getattr(self, "lang", "hi") == "en" else hindi

    def t(self, key):
        entry = STRINGS.get(key, {})
        return entry.get(self.lang, entry.get("hi", key))

    def icon_variant(self):
        return "dark" if self.dark_mode else "light"

    def text_foreground_hex(self):
        return "#F1F5F9" if self.dark_mode else "#1E293B"

    def apply_theme_css(self):
        try:
            gtk_settings = Gtk.Settings.get_default()
            # v3.14.10 — System मोड में भी GTK वही रंग ले, जो हमारी CSS ने चुना है,
            # वरना कुछ हिस्से डार्क और कुछ लाइट रह जाते हैं।
            if gtk_settings is not None:
                # v3.14.14 — "Adwaita" लिखने से पहले सिस्टम की असली थीम याद रखें
                if not getattr(self, "_system_theme_name", ""):
                    try:
                        self._system_theme_name = (
                            gtk_settings.get_property("gtk-theme-name") or ""
                        )
                    except Exception:
                        self._system_theme_name = ""
                gtk_settings.set_property("gtk-application-prefer-dark-theme", self.dark_mode)
                gtk_settings.set_property("gtk-theme-name", "Adwaita")
        except Exception:
            pass

        screen = Gdk.Screen.get_default()
        if self._css_provider is not None and screen is not None:
            try:
                Gtk.StyleContext.remove_provider_for_screen(screen, self._css_provider)
            except Exception:
                pass

        font_px = FONT_SIZE_MAP.get(self.font_size_key, 19)
        css_bytes = build_css(
            dark=self.dark_mode, font_px=font_px, no_bold=self.no_bold_state
        )

        provider = Gtk.CssProvider()
        try:
            provider.load_from_data(css_bytes)
            if screen is not None:
                Gtk.StyleContext.add_provider_for_screen(
                    screen, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
                )
            self._css_provider = provider
        except Exception:
            pass

    def card(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        box.get_style_context().add_class("card")
        return box

    def icon_button(self, text, callback, icon_name=None, css_class="outline-btn",
                    icon_var=None, fallback_glyph=""):
        """आधुनिक फ्लैट बटन (बाएँ आइकन + टेक्स्ट)।"""
        btn = Gtk.Button()
        btn.get_style_context().add_class(css_class)
        btn.connect("clicked", callback)

        content = Gtk.Box(spacing=7)
        content.set_halign(Gtk.Align.CENTER)
        content.set_valign(Gtk.Align.CENTER)

        if icon_name:
            variant = icon_var or ("white" if css_class == "primary-btn" else self.icon_variant())
            img = load_icon_image(icon_name, variant=variant, size=16, fallback_glyph=fallback_glyph)
            if img is not None:
                content.pack_start(img, False, False, 0)

        lbl = Gtk.Label(label=text)
        content.pack_start(lbl, False, False, 0)
        btn.add(content)
        return btn

    def make_card_header(self, title_text, icon_name=None, fallback_glyph=""):
        """बिना मोटी रंगीन पट्टी वाला साफ कार्ड हेडर + पतली विभाजक रेखा।"""
        wrapper = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)

        bar = Gtk.Box(spacing=8)
        bar.get_style_context().add_class("card-header")

        if icon_name:
            img = load_icon_image(icon_name, variant=self.icon_variant(), size=18,
                                  fallback_glyph=fallback_glyph)
            if img is not None:
                bar.pack_start(img, False, False, 0)

        lbl = Gtk.Label(label=title_text)
        lbl.set_xalign(0)
        lbl.get_style_context().add_class("card-title")
        bar.pack_start(lbl, True, True, 0)

        divider = Gtk.Box()
        divider.get_style_context().add_class("card-divider")
        divider.set_size_request(-1, 1)

        wrapper.pack_start(bar, False, False, 0)
        wrapper.pack_start(divider, False, False, 0)
        return wrapper

    # ------------------------------------------------------------
    # UI Build
    # ------------------------------------------------------------
    def build_ui(self):
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.add(root)
        self.outer = root

        # 1. Top Compact Indigo Header (Full-bleed)
        root.pack_start(self.build_banner(), False, False, 0)

        # 2. Main Padded Workspace
        workspace = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        workspace.set_border_width(14)
        workspace.pack_start(self.build_mode_bar(), False, False, 0)
        workspace.pack_start(self.build_main_area(), True, True, 0)
        workspace.pack_start(self.build_feature_strip(), False, False, 0)
        root.pack_start(workspace, True, True, 0)

        # 3. Minimalist Bottom Status Bar (Full-bleed)
        root.pack_start(self.build_footer(), False, False, 0)

    # ---------------- banner ----------------
    def build_banner(self):
        banner = Gtk.Box(spacing=14)
        banner.get_style_context().add_class("banner")

        drag_area = Gtk.EventBox()
        drag_area.set_visible_window(False)
        drag_area.add(banner)
        drag_area.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        drag_area.connect("button-press-event", self.on_banner_press)

        # 1) Logo
        logo_widget = None
        logo_file = find_icon_file("logo", variant="logo")
        if logo_file:
            try:
                pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(logo_file, 46, 46, True)
                logo_widget = Gtk.Image.new_from_pixbuf(pixbuf)
            except Exception:
                logo_widget = None
        if logo_widget is None:
            logo_widget = Gtk.Label(label="DM")
            logo_widget.get_style_context().add_class("logo-dm")
        logo_widget.set_valign(Gtk.Align.CENTER)
        banner.pack_start(logo_widget, False, False, 0)

        # 2) Title & Subtitle
        title_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        title_box.set_valign(Gtk.Align.CENTER)

        logo_row = Gtk.Box(spacing=6)
        dm_lbl = Gtk.Label(label="DM")
        dm_lbl.get_style_context().add_class("logo-dm")
        rest_lbl = Gtk.Label(label="Office Translator")
        rest_lbl.get_style_context().add_class("logo-rest")
        logo_row.pack_start(dm_lbl, False, False, 0)
        logo_row.pack_start(rest_lbl, False, False, 0)

        subtitle = Gtk.Label(label=self.t("app_sub"))
        subtitle.set_xalign(0)
        subtitle.get_style_context().add_class("banner-sub")

        title_box.pack_start(logo_row, False, False, 0)
        title_box.pack_start(subtitle, False, False, 0)
        banner.pack_start(title_box, True, True, 0)

        # 3) Right-side controls (User Pill + Monochrome Icons + Dark Mode Switch + Window Buttons)
        right_group = Gtk.Box(spacing=10)
        # v3.14.8 — नाम/संस्करण और चारों बटन नीचे की ओर संरेखित
        right_group.set_valign(Gtk.Align.END)

        # User & Version Pill
        pill = Gtk.Box(spacing=6)
        pill.get_style_context().add_class("user-pill")
        pill.set_valign(Gtk.Align.CENTER)
        user_ico = load_icon_image("user", variant="white", size=14, fallback_glyph="👤")
        if user_ico is not None:
            pill.pack_start(user_ico, False, False, 0)
        pill_lbl = Gtk.Label(label=f"{USER_DISPLAY_NAME}  •  v{APP_VERSION}")
        pill_lbl.get_style_context().add_class("user-pill-label")
        pill.pack_start(pill_lbl, False, False, 0)
        right_group.pack_start(pill, False, False, 0)

        # Action Icon Buttons
        right_group.pack_start(
            self._header_icon_btn("feedback", self.t("btn_feedback"), self.on_help_feedback, "💬"),
            False, False, 0,
        )
        self.btn_settings = self._header_icon_btn(
            "settings", self.t("btn_settings"), self.on_settings_popover, "⚙"
        )
        right_group.pack_start(self.btn_settings, False, False, 0)
        right_group.pack_start(
            self._header_icon_btn("help", self.t("btn_help"), self.on_help_dialog, "?"),
            False, False, 0,
        )
        right_group.pack_start(
            self._header_icon_btn("language", self.t("btn_language"), self.on_language_popover, "🌐"),
            False, False, 0,
        )

        # v3.14.8 — डार्क मोड स्विच बैनर से हटा (Settings में पहले से है)
        self.dark_switch = None

        # Window Control Buttons
        win_box = Gtk.Box(spacing=2)
        win_box.set_valign(Gtk.Align.START)
        win_box.set_margin_start(6)
        win_box.pack_start(self.win_button("—", self.on_minimise), False, False, 0)
        win_box.pack_start(self.win_button("❐", self.on_maximise), False, False, 0)
        win_box.pack_start(self.win_button("✕", self.on_close, close_btn=True), False, False, 0)
        right_group.pack_start(win_box, False, False, 0)

        banner.pack_end(right_group, False, False, 0)
        return drag_area

    def _header_icon_btn(self, icon_name, label_text, callback, fallback_glyph=""):
        btn = Gtk.Button()
        btn.get_style_context().add_class("header-action")
        btn.set_tooltip_text(label_text)
        btn.connect("clicked", callback)

        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        vbox.set_halign(Gtk.Align.CENTER)
        img = load_icon_image(icon_name, variant="white", size=19, fallback_glyph=fallback_glyph)
        if img is not None:
            vbox.pack_start(img, False, False, 0)
        lbl = Gtk.Label(label=label_text)
        lbl.get_style_context().add_class("header-action-label")
        vbox.pack_start(lbl, False, False, 0)
        btn.add(vbox)
        return btn

    def win_button(self, glyph, callback, close_btn=False):
        button = Gtk.Button(label=glyph)
        button.get_style_context().add_class("winbtn")
        if close_btn:
            button.get_style_context().add_class("winbtn-close")
        button.set_relief(Gtk.ReliefStyle.NONE)
        button.connect("clicked", callback)
        return button

    # ---------------- Settings Popover (Auto-Detect, Auto-Cap, Spaces, Theme, Font) ----------------
    def on_settings_popover(self, widget):
        popover = Gtk.Popover.new(widget)
        old_popover = getattr(self, "_settings_main_popover", None)
        if old_popover is not None:
            try:
                old_popover.destroy()      # v3.14.14 — पुराना popover लीक न हो
            except Exception:
                pass
        self._settings_main_popover = popover

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        box.set_border_width(16)
        box.set_size_request(340, -1)

        # Header Row
        head = Gtk.Box(spacing=8)
        ico = load_icon_image("settings", variant=self.icon_variant(), size=18, fallback_glyph="⚙")
        if ico is not None:
            head.pack_start(ico, False, False, 0)
        title = Gtk.Label(label=self.t("settings_title"))
        title.set_xalign(0)
        title.get_style_context().add_class("popover-title")
        head.pack_start(title, True, True, 0)
        box.pack_start(head, False, False, 0)

        div1 = Gtk.Box()
        div1.get_style_context().add_class("card-divider")
        div1.set_size_request(-1, 1)
        box.pack_start(div1, False, False, 0)

        # Toggle 1: Auto-Detect
        box.pack_start(
            self._setting_switch_row(
                self.t("auto_detect"),
                self.t("auto_detect_sub"),
                self.auto_detect_enabled(),
                self._on_popover_auto_detect,
            ),
            False, False, 0,
        )

        # Toggle 2: Auto Capitalisation
        box.pack_start(
            self._setting_switch_row(
                self.t("opt_cap"),
                self.t("opt_cap_sub"),
                self._opt_cap_state,
                self._on_popover_cap,
            ),
            False, False, 0,
        )

        # Toggle 3: Remove Extra Spaces
        box.pack_start(
            self._setting_switch_row(
                self.t("opt_space"),
                self.t("opt_space_sub"),
                self._opt_space_state,
                self._on_popover_space,
            ),
            False, False, 0,
        )

        # Toggle 4 (v3.17.2): Bold हल्का — देवनागरी का धुँधलापन दूर
        box.pack_start(
            self._setting_switch_row(
                self.t("no_bold"),
                self.t("no_bold_sub"),
                self.no_bold_state,
                self._on_popover_no_bold,
            ),
            False, False, 0,
        )

        # Toggle 5 (v3.17.0): Clipboard watch
        box.pack_start(
            self._setting_switch_row(
                self.t("clipboard_watch"),
                self.t("clipboard_watch_sub"),
                self.clipboard_watch_enabled(),
                self._on_popover_clipboard,
            ),
            False, False, 0,
        )

        div2 = Gtk.Box()
        div2.get_style_context().add_class("card-divider")
        div2.set_size_request(-1, 1)
        box.pack_start(div2, False, False, 0)

        # Theme Selector Row (Light / Dark)
        theme_row = Gtk.Box(spacing=10)
        t_lbl = Gtk.Label(label=self.t("theme_label"))
        t_lbl.set_xalign(0)
        t_lbl.get_style_context().add_class("setting-title")
        theme_row.pack_start(t_lbl, True, True, 0)

        t_seg = Gtk.Box(spacing=2)
        t_seg.get_style_context().add_class("seg-group")
        rb_light = Gtk.RadioButton.new_with_label_from_widget(None, self.t("theme_light"))
        rb_dark = Gtk.RadioButton.new_with_label_from_widget(rb_light, self.t("theme_dark"))
        # v3.14.8 — तीसरा विकल्प: System
        rb_system = Gtk.RadioButton.new_with_label_from_widget(rb_light, self.t("theme_system"))
        for rb in (rb_light, rb_dark, rb_system):
            rb.set_mode(False)
            rb.get_style_context().add_class("seg-btn")

        current_mode = getattr(self, "theme_mode", "light")
        if current_mode == "system":
            rb_system.set_active(True)
        elif self.dark_mode:
            rb_dark.set_active(True)
        else:
            rb_light.set_active(True)

        rb_light.connect("toggled", lambda w: self._set_theme_from_popover("light") if w.get_active() else None)
        rb_dark.connect("toggled", lambda w: self._set_theme_from_popover("dark") if w.get_active() else None)
        rb_system.connect("toggled", lambda w: self._set_theme_from_popover("system") if w.get_active() else None)
        t_seg.pack_start(rb_light, False, False, 0)
        t_seg.pack_start(rb_dark, False, False, 0)
        t_seg.pack_start(rb_system, False, False, 0)
        theme_row.pack_end(t_seg, False, False, 0)
        box.pack_start(theme_row, False, False, 0)

        # Font Size Selector Row
        font_row = Gtk.Box(spacing=10)
        f_lbl = Gtk.Label(label=self.t("font_size_label"))
        f_lbl.set_xalign(0)
        f_lbl.get_style_context().add_class("setting-title")
        font_row.pack_start(f_lbl, True, True, 0)

        combo = Gtk.ComboBoxText()
        for key, str_key in (("small", "font_small"), ("medium", "font_medium"), ("large", "font_large")):
            combo.append(key, self.t(str_key))
        combo.set_active_id(self.font_size_key)
        combo.connect("changed", self._on_font_size_changed)
        font_row.pack_end(combo, False, False, 0)
        box.pack_start(font_row, False, False, 0)

        # Done Button
        done_btn = self.icon_button(self.t("done_close"), lambda *_: popover.popdown(), css_class="outline-btn")
        box.pack_start(done_btn, False, False, 4)

        box.show_all()
        popover.add(box)
        popover.popup()

    def _setting_switch_row(self, title_text, sub_text, active, callback):
        row = Gtk.Box(spacing=12)
        text_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        t_lbl = Gtk.Label(label=title_text)
        t_lbl.set_xalign(0)
        t_lbl.get_style_context().add_class("setting-title")
        s_lbl = Gtk.Label(label=sub_text)
        s_lbl.set_xalign(0)
        s_lbl.set_line_wrap(True)
        s_lbl.get_style_context().add_class("setting-sub")
        text_col.pack_start(t_lbl, False, False, 0)
        text_col.pack_start(s_lbl, False, False, 0)

        sw = Gtk.Switch()
        sw.set_active(active)
        sw.set_valign(Gtk.Align.CENTER)
        sw.connect("notify::active", callback)

        row.pack_start(text_col, True, True, 0)
        row.pack_end(sw, False, False, 0)
        return row

    def _on_popover_auto_detect(self, switch, _pspec):
        enabled = switch.get_active()
        self._auto_detect_state = enabled
        try:
            os.makedirs(USER_DATA_DIR, exist_ok=True)
            if enabled:
                if os.path.exists(AUTO_DETECT_OFF_MARKER):
                    os.remove(AUTO_DETECT_OFF_MARKER)
            else:
                with io.open(AUTO_DETECT_OFF_MARKER, "w", encoding="utf-8"):
                    pass
        except OSError:
            return
        self.set_status("✓ स्वतः भाषा पहचान चालू" if enabled else "स्वतः भाषा पहचान बंद")

    def _on_popover_cap(self, switch, _pspec):
        self._opt_cap_state = switch.get_active()
        if text_options is not None:
            try:
                text_options.set_capitalise(self._opt_cap_state)
            except OSError:
                pass
        self.retranslate_now()

    def _on_popover_no_bold(self, switch, _pspec):
        """v3.17.2 — मोटे अक्षर हल्के करें और तुरंत लागू करें।"""
        enabled = switch.get_active()
        self.no_bold_state = enabled
        save_no_bold(enabled)
        self.apply_theme_css()
        self.set_status(
            "✓ मोटा पाठ हल्का — देवनागरी साफ़ दिखेगी" if enabled
            else "मोटा पाठ पहले जैसा"
        )

    def _on_popover_space(self, switch, _pspec):
        self._opt_space_state = switch.get_active()
        if text_options is not None:
            try:
                text_options.set_spaces(self._opt_space_state)
            except OSError:
                pass
        self.retranslate_now()

    def watch_system_theme(self):
        """v3.14.10 — System मोड में सिस्टम थीम बदलते ही ऐप भी बदले।"""
        if self._system_watch is not None:
            return
        try:
            source = gnome_interface_settings()   # v3.14.12 — key की जाँच पहले
            if source is None:
                self._system_watch = None
                return
            source.connect("changed::color-scheme", self._on_system_theme_changed)
            self._system_watch = source
        except Exception:
            self._system_watch = None

    def _on_system_theme_changed(self, *_args):
        # v3.14.11 — विंडो तैयार होने से पहले कुछ न करें, वरना शुरुआत में ही गड़बड़ होती है
        try:
            if not self.get_realized():
                return False
            if getattr(self, "theme_mode", "light") != "system":
                return False
            self._system_dark = detect_system_dark()
            if self._system_dark != self.dark_mode:
                self.set_dark_mode(self._system_dark, "system")
        except Exception:
            pass
        return False

    def _set_theme_from_popover(self, mode):
        """mode = "light" / "dark" / "system" (v3.14.8)।"""
        if isinstance(mode, bool):
            mode = "dark" if mode else "light"

        if mode == "system":
            self._system_dark = detect_system_dark()   # v3.14.10 — हर बार ताज़ा
            is_dark = self._system_dark
        else:
            is_dark = mode == "dark"
        self.theme_mode = mode

        if is_dark == self.dark_mode and mode == getattr(self, "_applied_mode", None):
            return

        self._applied_mode = mode
        popover = getattr(self, "_settings_main_popover", None)
        if popover is not None:
            popover.popdown()
        self.set_dark_mode(is_dark, mode)

    def _on_font_size_changed(self, combo):
        new_key = combo.get_active_id()
        if not new_key or new_key == self.font_size_key:
            return
        self.font_size_key = new_key
        save_font_size(new_key)
        self.apply_theme_css()

    def set_dark_mode(self, is_dark, mode=None):
        self.dark_mode = bool(is_dark)
        if mode is not None:
            self.theme_mode = mode
        # v3.14.9 — "system" चुना हो तो वही सहेजें, वरना dark/light
        if getattr(self, "theme_mode", "light") == "system":
            save_theme("system")
        else:
            save_theme("dark" if self.dark_mode else "light")
        self.apply_theme_css()
        try:
            if self.get_realized():
                GLib.idle_add(self._rebuild_preserving_state)
        except Exception:
            pass

    def _rebuild_preserving_state(self):
        try:
            self.rebuild_ui()
            self.set_status("✓ Dark Mode चालू" if self.dark_mode else "✓ Light Mode चालू")
        except Exception as exc:  # noqa: BLE001
            self.set_status(f"थीम बदलने में समस्या: {exc}")
        return False

    # ---------------- Language Popover ----------------
    def on_language_popover(self, widget):
        popover = Gtk.Popover.new(widget)
        old_lang = getattr(self, "_lang_popover", None)
        if old_lang is not None:
            try:
                old_lang.destroy()
            except Exception:
                pass
        self._lang_popover = popover

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.set_border_width(14)

        heading = Gtk.Label(label="भाषा / Language")
        heading.set_xalign(0)
        heading.get_style_context().add_class("popover-title")
        box.pack_start(heading, False, False, 0)

        first = None
        for code, text in (("hi", "हिन्दी"), ("en", "English")):
            radio = Gtk.RadioButton.new_with_label_from_widget(first, text)
            if first is None:
                first = radio
            if self.lang == code:
                radio.set_active(True)
            radio.connect("toggled", self.on_language_selected, code)
            box.pack_start(radio, False, False, 0)

        box.show_all()
        popover.add(box)
        popover.popup()

    # ---------------- Mode Toolbar (Segmented Control) ----------------
    def build_mode_bar(self):
        bar = Gtk.Box(spacing=12)
        bar.get_style_context().add_class("mode-bar")

        label = Gtk.Label(label=self.t("mode"))
        label.get_style_context().add_class("mode-title")
        bar.pack_start(label, False, False, 0)

        # Direction Segmented Control
        dir_group = Gtk.Box(spacing=2)
        dir_group.get_style_context().add_class("seg-group")

        self.rb_e2h = Gtk.RadioButton.new_with_label_from_widget(None, self.t("dir_e2h"))
        self.rb_h2e = Gtk.RadioButton.new_with_label_from_widget(self.rb_e2h, self.t("dir_h2e"))
        for rb in (self.rb_e2h, self.rb_h2e):
            rb.set_mode(False)
            rb.get_style_context().add_class("seg-btn")
        self.rb_e2h.set_active(self.direction == "E2H")
        self.rb_h2e.set_active(self.direction == "H2E")
        self.rb_e2h.connect("toggled", self.on_direction_changed)
        self.rb_h2e.connect("toggled", self.on_direction_changed)

        dir_group.pack_start(self.rb_e2h, False, False, 0)
        dir_group.pack_start(self.rb_h2e, False, False, 0)
        bar.pack_start(dir_group, False, False, 0)

        # Mode Segmented Control
        mode_group = Gtk.Box(spacing=2)
        mode_group.get_style_context().add_class("seg-group")

        self.rb_mode_online = Gtk.RadioButton.new_with_label_from_widget(None, self.t("mode_online"))
        self.rb_mode_online.set_tooltip_text("dictionary पूरी तरह skip — पूरा पाठ Google से अनुवाद")
        self.rb_mode_dict_online = Gtk.RadioButton.new_with_label_from_widget(
            self.rb_mode_online, self.t("mode_dict_online")
        )
        self.rb_mode_dict_online.set_tooltip_text(
            "पहले डिक्शनरी, बचे हुए शब्द ऑनलाइन लिप्यंतरण (Transliteration) से"
        )
        self.rb_mode_dict_offline = Gtk.RadioButton.new_with_label_from_widget(
            self.rb_mode_online, self.t("mode_dict_offline")
        )
        self.rb_mode_dict_offline.set_tooltip_text("dictionary पहले, बाकी offline नियमों से — कोई network नहीं")

        for rb in (self.rb_mode_online, self.rb_mode_dict_online, self.rb_mode_dict_offline):
            rb.set_mode(False)
            rb.get_style_context().add_class("seg-btn")

        current = self.current_mode_name()
        if current == "online":
            self.rb_mode_online.set_active(True)
        elif current == "dict_online":
            self.rb_mode_dict_online.set_active(True)
        else:
            self.rb_mode_dict_offline.set_active(True)

        for rb in (self.rb_mode_online, self.rb_mode_dict_online, self.rb_mode_dict_offline):
            rb.connect("toggled", self.on_mode_selected)
            mode_group.pack_start(rb, False, False, 0)

        bar.pack_start(mode_group, False, False, 0)

        # Status Pill
        self.dict_status = Gtk.Label()
        self.dict_status.get_style_context().add_class("chip-ok")
        bar.pack_end(self.dict_status, False, False, 0)

        return bar

    # ---------------- Main Workspace (Input | Swap | Output | Dictionary Sidebar) ----------------
    def build_main_area(self):
        area = Gtk.Box(spacing=12)
        area.pack_start(self.build_input_panel(), True, True, 0)

        # Circular Swap Button
        swap_btn = Gtk.Button()
        swap_btn.get_style_context().add_class("swap-circle")
        swap_btn.set_valign(Gtk.Align.CENTER)
        swap_btn.set_tooltip_text("Swap / दिशा बदलें")
        swap_img = load_icon_image("swap", variant=self.icon_variant(), size=18, fallback_glyph="⇄")
        if swap_img is not None:
            swap_btn.add(swap_img)
        swap_btn.connect("clicked", self.on_swap)
        area.pack_start(swap_btn, False, False, 0)

        area.pack_start(self.build_output_panel(), True, True, 0)
        # v3.14.3 — Manager दाईं ओर सटा रहे, बीच में खाली जगह न बचे
        area.pack_end(self.build_dictionary_panel(), False, False, 0)
        return area

    def build_input_panel(self):
        card = self.card()
        card.set_size_request(PANEL_MIN_WIDTH, -1)
        card.set_hexpand(True)

        card.pack_start(
            self.make_card_header(self.t("input_title"), icon_name="keyboard", fallback_glyph="⌨"),
            False, False, 0,
        )

        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        body.set_border_width(14)

        scroller = Gtk.ScrolledWindow()
        scroller.get_style_context().add_class("editor-frame")
        scroller.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        scroller.set_min_content_height(320)

        self.input_view = Gtk.TextView()
        self.input_view.set_wrap_mode(Gtk.WrapMode.WORD)
        self.input_view.set_left_margin(12)
        self.input_view.set_right_margin(12)
        self.input_view.set_top_margin(12)
        self.input_view.set_bottom_margin(12)
        self.input_view.set_vexpand(True)
        self.input_view.set_hexpand(True)
        self.input_view.set_accepts_tab(False)
        self.input_view.connect("key-press-event", self.on_input_tab)

        input_buffer = self.input_view.get_buffer()
        # v3.14.14 — रंग CSS से आता है (textview text), हर कीस्ट्रोक पर टैग लगाना बंद
        self._on_input_changed_id = input_buffer.connect("changed", self.on_input_changed)
        self.input_view.connect("focus-in-event", self.refresh_placeholder)
        self.input_view.connect("focus-out-event", self.refresh_placeholder)
        scroller.add(self.input_view)

        scroller.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        scroller.connect("button-press-event", self.on_input_area_press)

        overlay = Gtk.Overlay()
        overlay.add(scroller)
        self.input_placeholder = Gtk.Label(label=self.t("placeholder"))
        self.input_placeholder.set_xalign(0)
        self.input_placeholder.set_yalign(0)
        self.input_placeholder.set_margin_start(14)
        self.input_placeholder.set_margin_top(14)
        self.input_placeholder.set_line_wrap(True)
        self.input_placeholder.get_style_context().add_class("placeholder-text")
        self.input_placeholder.set_can_focus(False)
        overlay.add_overlay(self.input_placeholder)
        try:
            overlay.set_overlay_pass_through(self.input_placeholder, True)
        except Exception:
            pass
        overlay.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        # v3.14.14 — दूसरा handler हटाया; scroller वाला ही काफ़ी है
        body.pack_start(overlay, True, True, 0)

        self.input_counter = Gtk.Label()
        self.input_counter.set_xalign(1)
        self.input_counter.get_style_context().add_class("counter-label")
        body.pack_start(self.input_counter, False, False, 0)

        row = Gtk.Box(spacing=10)
        self.btn_paste = self.icon_button(
            self.t("paste"), self.on_paste, icon_name="paste", css_class="outline-btn", fallback_glyph="📋"
        )
        self.btn_clear = self.icon_button(
            self.t("clear"), self.on_clear, icon_name="clear", css_class="outline-btn", fallback_glyph="🗑"
        )
        row.pack_start(self.btn_paste, True, True, 0)
        row.pack_start(self.btn_clear, True, True, 0)
        # v3.16.0 / v3.17.0 — पूरी फ़ाइल और हिस्ट्री
        self.btn_batch = self.icon_button(
            self.t("batch"), self.on_batch_translate, icon_name="bulk_add",
            css_class="outline-btn", fallback_glyph="🗂",
        )
        self.btn_history = self.icon_button(
            self.t("history"), self.on_history_popover, icon_name="search",
            css_class="outline-btn", fallback_glyph="🕘",
        )
        row.pack_start(self.btn_batch, True, True, 0)
        row.pack_start(self.btn_history, True, True, 0)
        body.pack_start(row, False, False, 0)

        card.pack_start(body, True, True, 0)
        self.update_input_counter()
        return card

    def build_output_panel(self):
        card = self.card()
        card.set_size_request(PANEL_MIN_WIDTH, -1)
        card.set_hexpand(True)

        card.pack_start(
            self.make_card_header(self.t("output_title"), icon_name="translate", fallback_glyph="文"),
            False, False, 0,
        )

        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        body.set_border_width(14)

        scroller = Gtk.ScrolledWindow()
        scroller.get_style_context().add_class("editor-frame")
        scroller.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        scroller.set_min_content_height(320)

        self.output_view = Gtk.TextView()
        self.output_view.set_wrap_mode(Gtk.WrapMode.WORD)
        self.output_view.set_left_margin(12)
        self.output_view.set_right_margin(12)
        self.output_view.set_top_margin(12)
        self.output_view.set_bottom_margin(12)
        self.output_view.set_editable(False)
        self.output_view.connect("key-press-event", self.on_output_tab)

        buffer = self.output_view.get_buffer()
        self.output_base_tag = buffer.create_tag("base", foreground=self.text_foreground_hex())
        self.unknown_tag = self._create_unknown_tag(buffer)

        scroller.add(self.output_view)
        body.pack_start(scroller, True, True, 0)

        self.output_counter = Gtk.Label()
        self.output_counter.set_xalign(1)
        self.output_counter.get_style_context().add_class("counter-label")
        body.pack_start(self.output_counter, False, False, 0)

        row = Gtk.Box(spacing=10)
        self.btn_copy = self.icon_button(
            self.t("copy"), self.on_copy, icon_name="copy", css_class="primary-btn", fallback_glyph="⧉"
        )
        self.btn_print = self.icon_button(
            self.t("print"), self.on_print, icon_name="print", css_class="outline-btn", fallback_glyph="🖨"
        )
        self.btn_save = self.icon_button(
            self.t("save"), self.on_save, icon_name="save", css_class="outline-btn", fallback_glyph="⤓"
        )
        row.pack_start(self.btn_copy, True, True, 0)
        row.pack_start(self.btn_print, True, True, 0)
        row.pack_start(self.btn_save, True, True, 0)
        body.pack_start(row, False, False, 0)

        card.pack_start(body, True, True, 0)
        self.update_output_counter()
        return card

    def _create_unknown_tag(self, buffer):
        """नए डिज़ाइन के अनुसार सॉफ्ट लाल हाइलाइट टैग बनाएँ।"""
        if self.dark_mode:
            return buffer.create_tag(
                "unknown", foreground="#FCA5A5", background="#4C1D24", weight=700
            )
        return buffer.create_tag(
            "unknown", foreground="#B91C1C", background="#FEE2E2", weight=700
        )

    def build_dictionary_panel(self):
        card = self.card()
        card.set_size_request(280, -1)   # v3.14.4 — पुरानी चौड़ाई (जैसी आपको ठीक लगी थी)
        card.set_hexpand(False)

        card.pack_start(
            self.make_card_header(self.t("dict_title"), icon_name="dictionary", fallback_glyph="📖"),
            False, False, 0,
        )

        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        body.set_border_width(14)

        body.pack_start(
            self.icon_button(
                self.t("btn_new"), self.on_open_manager_new,
                icon_name="add", css_class="outline-btn", fallback_glyph="+",
            ),
            False, False, 0,
        )
        body.pack_start(
            self.icon_button(
                self.t("btn_bulk_main"), self.on_open_manager_bulk,
                icon_name="bulk_add", css_class="outline-btn", fallback_glyph="📁",
            ),
            False, False, 0,
        )
        body.pack_start(
            self.icon_button(
                self.t("btn_edit"), self.on_open_manager_update,
                icon_name="edit", css_class="outline-btn", fallback_glyph="✏",
            ),
            False, False, 0,
        )

        # Stats Sub-card
        stats_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        stats_box.get_style_context().add_class("subcard")
        stats_box.set_margin_top(6)

        counts = Gtk.Grid()
        counts.set_column_spacing(8)
        counts.set_row_spacing(6)

        self.side_e2h = Gtk.Label()
        self.side_h2e = Gtk.Label()
        self.side_total = Gtk.Label()
        self.side_status = self.side_total

        rows = (
            (self.t("dict_e2h"), self.side_e2h, False),
            (self.t("dict_h2e"), self.side_h2e, False),
            (self.t("entries"), self.side_total, True),
        )

        for row_index, (text, value_label, is_total) in enumerate(rows):
            name_label = Gtk.Label(label=text)
            name_label.set_xalign(0)
            name_label.set_hexpand(True)
            name_label.get_style_context().add_class(
                "stat-total-label" if is_total else "stat-label"
            )
            counts.attach(name_label, 0, row_index, 1, 1)

            value_label.set_xalign(1)
            value_label.set_use_markup(True)
            value_label.get_style_context().add_class(
                "stat-total-value" if is_total else "stat-value"
            )
            counts.attach(value_label, 1, row_index, 1, 1)

        stats_box.pack_start(counts, False, False, 0)
        body.pack_start(stats_box, False, False, 0)

        card.pack_start(body, True, True, 0)
        return card

    # ---------------- Bottom Feature Category Strip ----------------
    def build_feature_strip(self):
        strip = Gtk.Box(spacing=10, homogeneous=True)

        features = (
            ("hybrid_dictionary", "📖", self.t("feat1"), self.t("feat1s")),
            ("district_tehsil", "🏛", self.t("feat2"), self.t("feat2s")),
            ("office_vocabulary", "💼", self.t("feat3"), self.t("feat3s")),
            ("names_designations", "👥", self.t("feat4"), self.t("feat4s")),
            ("local_words", "📍", self.t("feat5"), self.t("feat5s")),
        )

        cat_variant = "category_dark" if self.dark_mode else "category_light"

        for icon_name, glyph, title, sub in features:
            card = Gtk.Box(spacing=10)
            card.get_style_context().add_class("cat-card")

            badge = load_icon_image(icon_name, variant=cat_variant, size=34, fallback_glyph=glyph)
            if badge is not None:
                badge.set_valign(Gtk.Align.CENTER)
                card.pack_start(badge, False, False, 0)

            text_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            text_col.set_valign(Gtk.Align.CENTER)

            head = Gtk.Label(label=title)
            head.set_xalign(0)
            head.get_style_context().add_class("cat-title")

            tail = Gtk.Label(label=sub)
            tail.set_xalign(0)
            tail.get_style_context().add_class("cat-sub")

            text_col.pack_start(head, False, False, 0)
            text_col.pack_start(tail, False, False, 0)
            card.pack_start(text_col, True, True, 0)

            strip.pack_start(card, True, True, 0)

        return strip

    # ---------------- Minimalist Footer ----------------
    def build_footer(self):
        footer = Gtk.Box(spacing=16)
        footer.get_style_context().add_class("footer")

        self.status_label = Gtk.Label()
        self.status_label.set_xalign(0)
        self.status_label.get_style_context().add_class("footer-label")
        self.status_label.set_markup(f"<span>✓  {self.t('ready')}</span>")
        footer.pack_start(self.status_label, True, True, 0)

        court = Gtk.Label(label=OFFICE_NAME or self.t("office_default"))
        court.get_style_context().add_class("footer-label")
        footer.pack_start(court, False, False, 0)

        self.clock_label = Gtk.Label()
        self.clock_label.get_style_context().add_class("footer-label")
        footer.pack_end(self.clock_label, False, False, 0)

        grip = Gtk.EventBox()
        grip.set_visible_window(False)
        grip_label = Gtk.Label(label="◢")
        grip_label.get_style_context().add_class("footer-label")
        grip.add(grip_label)
        grip.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        grip.connect("button-press-event", self.on_resize_grip_press)
        try:
            grip.set_tooltip_text("खींचकर छोटा/बड़ा करें")
        except Exception:
            pass
        footer.pack_end(grip, False, False, 0)

        self.online_label = Gtk.Label()
        self.online_label.get_style_context().add_class("footer-label")
        footer.pack_end(self.online_label, False, False, 0)

        return footer

    # ------------------------------------------------------------
    # Window events
    # ------------------------------------------------------------
    def on_banner_press(self, _widget, event):
        if event.button == 1:
            try:
                self.begin_move_drag(
                    event.button, int(event.x_root), int(event.y_root), event.time
                )
            except Exception:
                pass
        return False

    def _set_kbd_nav(self, enabled):
        """कीबोर्ड-मोड CSS class लगाएँ/हटाएँ (माउस क्लिक पर नहीं दिखे)।"""
        try:
            context = self.get_style_context()
            if enabled:
                context.add_class("kbd-nav")
            else:
                context.remove_class("kbd-nav")
        except Exception:
            pass

    def on_kbd_nav_key(self, _widget, event):
        if event.keyval in (
            Gdk.KEY_Tab, Gdk.KEY_ISO_Left_Tab,
            Gdk.KEY_Up, Gdk.KEY_Down, Gdk.KEY_Left, Gdk.KEY_Right,
            Gdk.KEY_Return, Gdk.KEY_space,
        ):
            self._set_kbd_nav(True)
        return False

    def on_mouse_nav(self, _widget, _event):
        self._set_kbd_nav(False)
        return False

    def on_window_key_press(self, _widget, event):
        control = bool(event.state & Gdk.ModifierType.CONTROL_MASK)
        if not control:
            return False

        focus = self.get_focus()
        in_text_view = isinstance(focus, Gtk.TextView)

        if event.keyval in (Gdk.KEY_c, Gdk.KEY_C):
            if in_text_view and focus.get_buffer().get_has_selection():
                return False
            self.on_copy()
            return True

        if event.keyval in (Gdk.KEY_v, Gdk.KEY_V):
            if in_text_view:
                return False
            self.on_paste()
            return True

        return False

    def on_resize_grip_press(self, _widget, event):
        if event.button != 1:
            return False
        window = self.get_window()
        if window is None:
            return False
        try:
            window.begin_resize_drag(
                Gdk.WindowEdge.SOUTH_EAST,
                event.button,
                int(event.x_root),
                int(event.y_root),
                event.time,
            )
            return True
        except Exception:
            return False

    def on_minimise(self, *_args):
        self.iconify()

    def on_maximise(self, *_args):
        if self.is_maximized():
            self.unmaximize()
        else:
            self.maximize()

    def on_close(self, *_args):
        self.close()

    # ------------------------------------------------------------
    # Dictionary Manager Integration
    # ------------------------------------------------------------
    def open_manager(self, mode="new"):
        for existing in list(getattr(self, "managers", [])):
            try:
                existing.present()
                if mode in ("update", "search"):
                    existing.panel.rb_update.set_active(True)
                else:
                    existing.panel.rb_new.set_active(True)
                existing.panel.update_action_state()
                if mode == "search":
                    existing.panel.search_entry.grab_focus()
                self.set_status("Dictionary Manager पहले से खुला है — वही window सामने लाई गई")
                return existing
            except Exception:
                if existing in self.managers:
                    self.managers.remove(existing)

        try:
            manager = sdm.DictionaryApp()
            self.managers.append(manager)

            if mode in ("update", "search"):
                manager.panel.rb_update.set_active(True)
                manager.panel.update_action_state()
            else:
                manager.panel.rb_new.set_active(True)
                manager.panel.update_action_state()

            manager.connect("destroy", self.on_manager_closed)
            manager.show_all()
            manager.panel.update_action_state()

            if mode == "search":
                manager.panel.search_entry.grab_focus()

            self.set_status("Dictionary Manager खुल गया")
            return manager
        except Exception as exc:  # noqa: BLE001
            self.set_status(f"Manager नहीं खुल सका: {exc}")
            return None

    def on_manager_closed(self, manager):
        if manager in self.managers:
            self.managers.remove(manager)
        self.reload_dictionary()

    def on_open_manager_new(self, *_args):
        self.open_manager("new")

    def on_open_manager_bulk(self, *_args):
        try:
            manager = sdm.DictionaryApp()
        except Exception as exc:  # noqa: BLE001
            self.set_status(f"डायलॉग नहीं खुल सका: {exc}")
            return

        def show_bulk_dialog():
            try:
                manager.panel.on_bulk_add(None)
            except Exception as exc:  # noqa: BLE001
                # v3.14.14 — चुपचाप निगलने के बजाय दिखाएँ
                self.set_status(
                    self._t(f"Bulk Add में समस्या: {exc}", f"Bulk Add failed: {exc}")
                )
            finally:
                try:
                    manager.destroy()
                except Exception:
                    pass
                # v3.14.14 — नए शब्द तुरंत लागू हों
                try:
                    self.reload_dictionary()
                except Exception:
                    pass
            return False

        GLib.idle_add(show_bulk_dialog)

    def on_open_manager_update(self, *_args):
        self.open_manager("update")

    # ------------------------------------------------------------
    # State & Mode
    # ------------------------------------------------------------
    def _on_window_focus_in(self, *_args):
        """v3.15.2 — फ़ोकस आने पर मोड/ऑनलाइन स्थिति फिर पढ़ें।"""
        try:
            self.refresh_online_state()
        except Exception:
            pass
        return False

    def tick_clock(self):
        now = datetime.datetime.now()
        self.clock_label.set_markup(
            f"<span>{now.strftime('%d-%m-%Y')}  •  {now.strftime('%H:%M')}</span>"
        )
        return True

    def set_status(self, text):
        safe = GLib.markup_escape_text(str(text or ""))
        self.status_label.set_markup(f"<span>{safe}</span>")

    def current_mode_name(self):
        if os.path.exists(ONLINE_MARKER):
            return "online"
        if os.path.exists(DICT_ONLINE_MARKER):
            return "dict_online"
        return "dict_offline"

    def mode_summary(self):
        mode = self.current_mode_name()
        if mode == "online":
            return "मोड: ऑनलाइन (Google)"
        if mode == "dict_online":
            return "मोड: डिक्शनरी + ऑनलाइन"
        return "मोड: डिक्शनरी + ऑफलाइन"

    def write_mode(self, mode):
        os.makedirs(USER_DATA_DIR, exist_ok=True)
        targets = {
            "online": ONLINE_MARKER,
            "dict_online": DICT_ONLINE_MARKER,
            "dict_offline": OFFLINE_ONLY_MARKER,
        }
        for name, path in targets.items():
            try:
                if name == mode:
                    with io.open(path, "w", encoding="utf-8"):
                        pass
                elif os.path.exists(path):
                    os.remove(path)
            except OSError:
                self.set_status(f"मोड बदला नहीं जा सका: {name}")
                return False

        legacy = os.path.join(USER_DATA_DIR, "online_transliteration")
        if mode != "dict_online" and os.path.exists(legacy):
            try:
                os.remove(legacy)
            except OSError:
                pass
        return True

    def on_mode_selected(self, widget):
        if not widget.get_active():
            return
        if widget is self.rb_mode_online:
            mode = "online"
        elif widget is self.rb_mode_dict_online:
            mode = "dict_online"
        else:
            mode = "dict_offline"

        if not self.write_mode(mode):
            return

        self.refresh_online_state()
        self.set_status("✓ " + self.mode_summary())
        self.retranslate_now()

    def refresh_online_state(self):
        mode = self.current_mode_name()
        mapping = (
            (getattr(self, "rb_mode_online", None), "online"),
            (getattr(self, "rb_mode_dict_online", None), "dict_online"),
            (getattr(self, "rb_mode_dict_offline", None), "dict_offline"),
        )
        for widget, name in mapping:
            if widget is None:
                continue
            widget.handler_block_by_func(self.on_mode_selected)
            widget.set_active(name == mode)
            widget.handler_unblock_by_func(self.on_mode_selected)

        if getattr(self, "online_label", None) is not None:
            self.online_label.set_markup(f"<span>•  {self.mode_summary()}  •</span>")

        if getattr(self, "dict_status", None) is not None:
            if mode == "dict_offline":
                self.dict_status.set_markup(self.t("chip_ready"))
                self.dict_status.get_style_context().remove_class("chip-warn")
                self.dict_status.get_style_context().add_class("chip-ok")
            else:
                self.dict_status.set_markup(self.t("chip_online"))
                self.dict_status.get_style_context().remove_class("chip-ok")
                self.dict_status.get_style_context().add_class("chip-warn")

    def on_dashboard_destroy(self, *_args):
        """v3.14.14 — बंद होते समय टाइमर और खुली विंडो साफ़ करें।"""
        for attr in ("_clock_source", "_dict_watch_source", "_auto_source"):
            source = getattr(self, attr, None)
            if source:
                try:
                    GLib.source_remove(source)
                except Exception:
                    pass
                setattr(self, attr, None)

        for manager in list(getattr(self, "managers", [])):
            try:
                manager.destroy()
            except Exception:
                pass
        self.managers = []

        for attr in ("_settings_main_popover", "_lang_popover"):
            popover = getattr(self, attr, None)
            if popover is not None:
                try:
                    popover.destroy()
                except Exception:
                    pass
                setattr(self, attr, None)

    def _deferred_startup(self):
        try:
            self.reload_dictionary()
            self.refresh_placeholder()
            # v3.17.0 — क्लिपबोर्ड देखना पहले से चालू हो तो शुरू करें
            self.start_clipboard_watch()
            if not getattr(self, "_dict_watch_source", None):
                self._dict_watch_source = GLib.timeout_add_seconds(
                    5, self.watch_dictionary_files
                )
        except Exception:
            pass
        return False

    def dictionary_signature(self):
        parts = []
        paths = [os.path.join(DICT_DIR, name) for name in (sdm.E2H_FILENAME, sdm.H2E_FILENAME)]
        try:
            import dict_block
            paths.append(dict_block.BLOCK_FILE)
        except ImportError:
            pass
        for path in paths:
            try:
                stat = os.stat(path)
                parts.append((int(stat.st_mtime), stat.st_size))
            except OSError:
                parts.append((0, 0))
        return tuple(parts)

    def watch_dictionary_files(self):
        try:
            if self.dictionary_signature() != getattr(self, "_dict_signature", None):
                self.reload_dictionary()
        except Exception:
            pass
        return True

    def reload_dictionary(self):
        e2h_path = os.path.join(DICT_DIR, sdm.E2H_FILENAME)
        h2e_path = os.path.join(DICT_DIR, sdm.H2E_FILENAME)
        try:
            self.dict_entries = {
                "E2H": sdm.load_pairs(e2h_path),
                "H2E": sdm.load_pairs(h2e_path),
            }
        except Exception:
            self.dict_entries = {"E2H": {}, "H2E": {}}

        e2h_count = len(self.dict_entries["E2H"])
        h2e_count = len(self.dict_entries["H2E"])
        total = e2h_count + h2e_count

        self._dict_signature = self.dictionary_signature()
        self.side_e2h.set_markup(f"<b>{e2h_count:,}</b>")
        self.side_h2e.set_markup(f"<b>{h2e_count:,}</b>")
        self.side_total.set_markup(f"<b>{total:,}</b>")

    def auto_detect_enabled(self):
        return self._auto_detect_state

    def detect_input_language(self, text):
        devanagari = sum(1 for ch in text if "\u0900" <= ch <= "\u097F")
        latin = sum(1 for ch in text if "a" <= ch.lower() <= "z")
        total = devanagari + latin
        if total < 2:
            return None
        if devanagari / total >= 0.6:
            return "H2E"
        if latin / total >= 0.6:
            return "E2H"
        return None

    def apply_detected_direction(self, text):
        # v3.14.14 — swap/rebuild के दौरान दिशा न बदले
        if getattr(self, "_suppress_auto_detect", False):
            return
        if not self.auto_detect_enabled():
            return
        detected = self.detect_input_language(text)
        if not detected or detected == self.direction:
            return

        target = self.rb_h2e if detected == "H2E" else self.rb_e2h
        target.handler_block_by_func(self.on_direction_changed)
        target.set_active(True)
        target.handler_unblock_by_func(self.on_direction_changed)

        self.direction = detected
        self.refresh_placeholder()
        self.set_status(
            "स्वतः पहचाना: "
            + ("Hindi → English" if detected == "H2E" else "English → Hindi")
        )

    def retranslate_now(self):
        try:
            if self.get_input_text().strip():
                self.on_translate()
        except Exception:
            pass

    def on_direction_changed(self, widget):
        if not widget.get_active():
            return
        self.direction = "H2E" if self.rb_h2e.get_active() else "E2H"
        self.set_status(
            self._t("दिशा: ", "Direction: ")
            + ("Hindi → English" if self.direction == "H2E" else "English → Hindi")
        )
        self.refresh_placeholder()
        # v3.14.14 — दिशा बदलते ही मौजूदा पाठ का अनुवाद भी बदले
        self.retranslate_now()

    # ------------------------------------------------------------
    # Input / Output Text Handling
    # ------------------------------------------------------------
    def _cancel_pending_translation(self):
        """v3.14.14 — लंबित ऑटो-अनुवाद रद्द करें और पुराने परिणाम को अमान्य करें।"""
        if getattr(self, "_auto_source", None):
            try:
                GLib.source_remove(self._auto_source)
            except Exception:
                pass
            self._auto_source = None
        self._translate_token = getattr(self, "_translate_token", 0) + 1

    def on_input_changed(self, _buffer):
        self.update_input_counter()
        self.apply_detected_direction(self.get_input_text())

        if getattr(self, "_auto_source", None):
            try:
                GLib.source_remove(self._auto_source)
            except Exception:
                pass
            self._auto_source = None

        # v3.14.14 — इनपुट खाली हो तो पुराना अनुवाद न बचे
        if not self.get_input_text().strip():
            self._cancel_pending_translation()
            self.set_output_text("")
            return

        self._auto_source = GLib.timeout_add(400, self.auto_translate)

    def auto_translate(self):
        self._auto_source = None
        if self.get_input_text().strip():
            self.on_translate()
        else:
            self._cancel_pending_translation()
            self.set_output_text("")
        return False

    def on_input_tab(self, _widget, event):
        if event.keyval not in (Gdk.KEY_Tab, Gdk.KEY_ISO_Left_Tab):
            return False
        if event.state & Gdk.ModifierType.SHIFT_MASK:
            return False
        target = getattr(self, "btn_paste", None)
        if target is not None:
            target.grab_focus()
            return True
        return False

    def on_output_tab(self, _widget, event):
        if event.keyval not in (Gdk.KEY_Tab, Gdk.KEY_ISO_Left_Tab):
            return False
        if event.state & Gdk.ModifierType.SHIFT_MASK:
            return False
        target = getattr(self, "btn_copy", None)
        if target is not None:
            target.grab_focus()
            return True
        return False

    def on_input_area_press(self, widget, event):
        # v3.14.14 — सिर्फ़ तब focus दें जब क्लिक input_view के बाहर हुआ हो
        try:
            if widget is getattr(self, "input_view", None):
                return False
            self.input_view.grab_focus()
        except Exception:
            pass
        return False

    def refresh_placeholder(self, *_args):
        if not hasattr(self, "input_placeholder"):
            return False
        try:
            has_text = bool(self.get_input_text().strip())
            focused = self.input_view.is_focus()
            self.input_placeholder.set_visible(not has_text and not focused)
        except Exception:
            pass
        return False

    def update_input_counter(self):
        buffer = self.input_view.get_buffer()
        length = buffer.get_char_count()
        self.input_counter.set_text(f"{length} / {MAX_CHARS}")
        self.refresh_placeholder()

    def update_output_counter(self):
        buffer = self.output_view.get_buffer()
        length = buffer.get_char_count()
        self.output_counter.set_text(f"{length} / {MAX_CHARS}")

    def get_input_text(self):
        buffer = self.input_view.get_buffer()
        return buffer.get_text(buffer.get_start_iter(), buffer.get_end_iter(), True)

    def find_unknown_spans(self, text, unknown_words):
        if not text or not unknown_words:
            return []
        lowered = {w.strip().lower() for w in unknown_words if w and w.strip()}
        if not lowered:
            return []
        alternatives = "|".join(
            re.escape(word) for word in sorted(lowered, key=len, reverse=True)
        )
        pattern = re.compile(
            r"(?<![\w\u0900-\u097F])(" + alternatives + r")(?![\w\u0900-\u097F])",
            re.IGNORECASE,
        )
        return [(match.start(), match.end()) for match in pattern.finditer(text)]

    def set_output_text(self, text, unknown_words=None):
        self._last_unknown_words = list(unknown_words) if unknown_words else []
        buffer = self.output_view.get_buffer()
        buffer.set_text(text or "")

        base = buffer.get_tag_table().lookup("base")
        if base is None:
            base = buffer.create_tag("base", foreground=self.text_foreground_hex())
        else:
            base.set_property("foreground", self.text_foreground_hex())
        self.output_base_tag = base
        try:
            buffer.apply_tag(base, buffer.get_start_iter(), buffer.get_end_iter())
        except Exception:
            pass

        spans = self.find_unknown_spans(text or "", unknown_words)
        if spans:
            tag = buffer.get_tag_table().lookup("unknown")
            if tag is None:
                tag = self._create_unknown_tag(buffer)
            else:
                if self.dark_mode:
                    tag.set_property("foreground", "#FCA5A5")
                    tag.set_property("background", "#4C1D24")
                else:
                    tag.set_property("foreground", "#B91C1C")
                    tag.set_property("background", "#FEE2E2")
            self.unknown_tag = tag
            try:
                for start, end in spans:
                    buffer.apply_tag(
                        tag,
                        buffer.get_iter_at_offset(start),
                        buffer.get_iter_at_offset(end),
                    )
            except Exception:
                pass

        self.update_output_counter()

    # ------------------------------------------------------------
    # Translation Worker
    # ------------------------------------------------------------
    def on_translate(self, *_args):
        text = self.get_input_text().strip()
        if text and self._opt_space_state:
            text = self.clean_spaces(text)
        if not text:
            self.set_status("पहले कुछ लिखें या Paste करें")
            return
        if len(text) > MAX_CHARS:
            self.set_status(f"पाठ {MAX_CHARS} अक्षरों से बड़ा है")
            return

        engine = h2e_engine if self.direction == "H2E" else e2h_engine
        self._translate_token = getattr(self, "_translate_token", 0) + 1
        token = self._translate_token
        # v3.14.14 — मोड यहीं कैप्चर करें, वरना बाद में बदल जाने पर गलत रंग/लाल शब्द आते हैं
        is_online = os.path.exists(ONLINE_MARKER)

        self.set_status(self._t("… अनुवाद हो रहा है", "… translating"))
        threading.Thread(
            target=self._translate_worker,
            args=(text, engine, token, is_online),
            daemon=True,
        ).start()

    def _translate_worker(self, text, engine, token, is_online=False):
        lock = getattr(self, "_translate_lock", None)
        if lock is not None:
            with lock:
                # lock मिलने के बाद देखें कि अनुरोध पुराना तो नहीं पड़ गया
                if token != getattr(self, "_translate_token", 0):
                    return
                try:
                    if hasattr(engine, "translate_with_meta"):
                        result, unknown = engine.translate_with_meta(text)
                    else:
                        result = engine.translate(text)
                        unknown = list(getattr(engine, "LAST_UNKNOWN_WORDS", []))
                    error = None
                except Exception as exc:  # noqa: BLE001
                    result, unknown, error = None, [], str(exc)
        else:
            try:
                if hasattr(engine, "translate_with_meta"):
                    result, unknown = engine.translate_with_meta(text)
                else:
                    result = engine.translate(text)
                    unknown = list(getattr(engine, "LAST_UNKNOWN_WORDS", []))
                error = None
            except Exception as exc:  # noqa: BLE001
                result, unknown, error = None, [], str(exc)

        GLib.idle_add(self._apply_translation, result, unknown, error, token, is_online)

    def _apply_translation(self, result, unknown_words, error, token, is_online=None):
        if token != getattr(self, "_translate_token", 0):
            return False
        if error:
            self.set_output_text("")
            self.set_status(f"त्रुटि: {error}")
            return False
        if not result:
            self.set_status("अनुवाद नहीं हो सका")
            return False

        result = self.apply_output_options(result)
        # v3.14.14 — जिस मोड में अनुवाद शुरू हुआ था, उसी के हिसाब से लाल शब्द तय करें
        if is_online is None:
            is_online = os.path.exists(ONLINE_MARKER)
        if is_online:
            unknown_words = []

        self.set_output_text(result, unknown_words)
        # v3.17.0 — सफल अनुवाद history में सहेजें
        self.record_history(self.get_input_text(), result)
        if unknown_words:
            self.set_status(
                f"✓ अनुवाद तैयार — {len(unknown_words)} शब्द dictionary में नहीं हैं (लाल): "
                + ", ".join(unknown_words[:3])
            )
        else:
            self.set_status("✓ अनुवाद तैयार")
        return False

    SMALL_WORDS = {
        "of", "in", "the", "and", "to", "for", "a", "an", "on", "at", "by",
        "with", "from", "as", "or", "no", "s/o", "w/o", "d/o",
    }

    def clean_spaces(self, text):
        lines = []
        for line in text.splitlines():
            line = " ".join(line.split())
            if line or lines:
                lines.append(line)
        while lines and not lines[-1]:
            lines.pop()
        return "\n".join(lines)

    def auto_capitalise(self, text):
        out = []
        for line in text.splitlines():
            words = []
            for position, word in enumerate(line.split(" ")):
                if not word:
                    continue
                first = word[0]
                if first.isalpha():
                    if position > 0 and word.lower() in self.SMALL_WORDS:
                        words.append(word.lower())
                    else:
                        words.append(first.upper() + word[1:])
                else:
                    words.append(word)
            out.append(" ".join(words))
        return "\n".join(out)

    def apply_output_options(self, text):
        if not text:
            return text
        if text_options is None:
            if self._opt_space_state:
                text = self.clean_spaces(text)
            if self._opt_cap_state:
                text = self.auto_capitalise(text)
            return text

        return text_options.apply_options(
            text,
            capitalise=self._opt_cap_state,
            spaces=self._opt_space_state,
            lower_when_off=False,
        )

    # ------------------------------------------------------------
    # Actions (Copy, Paste, Clear, Swap, Print, Save)
    # ------------------------------------------------------------
    def on_copy(self, *_args):
        buffer = self.output_view.get_buffer()
        text = buffer.get_text(buffer.get_start_iter(), buffer.get_end_iter(), True)
        if not text.strip():
            self.set_status("कॉपी करने के लिए कुछ नहीं")
            return
        clipboard = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        clipboard.set_text(text, -1)
        clipboard.store()
        self.set_status("✓ परिणाम clipboard में कॉपी हो गया")

    def on_paste(self, *_args):
        clipboard = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        text = clipboard.wait_for_text() or ""
        if not text.strip():
            self.set_status("clipboard खाली है")
            return
        self.output_view.get_buffer().set_text("")
        self.input_view.get_buffer().set_text(text)
        self.input_view.get_buffer().place_cursor(
            self.input_view.get_buffer().get_end_iter()
        )
        self.set_status("✓ clipboard से आ गया")

    def on_clear(self, *_args):
        # v3.14.15 — साफ़ करते ही लंबित अनुवाद रद्द
        self._cancel_pending_translation()
        self.input_view.get_buffer().set_text("")
        self.set_output_text("")
        self.set_status("साफ़ कर दिया")

    def on_swap(self, *_args):
        input_text = self.get_input_text()
        buffer = self.output_view.get_buffer()
        output_text = buffer.get_text(buffer.get_start_iter(), buffer.get_end_iter(), True)

        self._cancel_pending_translation()

        # v3.14.15 — रेडियो बदलते समय on_direction_changed न चले,
        # वरना पुराने टेक्स्ट पर retranslate_now() भड़क जाता है
        new_direction = "E2H" if self.direction == "H2E" else "H2E"
        target = self.rb_e2h if new_direction == "E2H" else self.rb_h2e
        for radio in (self.rb_e2h, self.rb_h2e):
            try:
                radio.handler_block_by_func(self.on_direction_changed)
            except Exception:
                pass
        try:
            target.set_active(True)
            self.direction = new_direction
        finally:
            for radio in (self.rb_e2h, self.rb_h2e):
                try:
                    radio.handler_unblock_by_func(self.on_direction_changed)
                except Exception:
                    pass

        # v3.14.14 — टेक्स्ट डालते समय Auto-Detect दिशा वापस न पलट दे
        self._suppress_auto_detect = True
        try:
            if output_text.strip():
                self.input_view.get_buffer().set_text(output_text)
            else:
                self.input_view.get_buffer().set_text(input_text)
        finally:
            self._suppress_auto_detect = False

        self.set_output_text("")
        self.set_status(self._t("दिशा बदल दी गई", "Direction swapped"))

    # ------------------------------------------------------------------
    # Batch file translation, History, Clipboard watch (v3.16.0–v3.17.0)
    # ------------------------------------------------------------------
    def batch_translator(self, direction):
        """चुनी दिशा का अनुवाद फ़ंक्शन — batch module इसे सेल-दर-सेल बुलाता है।"""
        engine = e2h_engine if str(direction).upper() == "E2H" else h2e_engine

        def run(text):
            try:
                result, _unknown = engine.translate_with_meta(text)
            except Exception:
                return text
            return result if result else text

        return run

    def on_batch_translate(self, *_args):
        if batch_translate is None:
            self.set_status("बैच मॉड्यूल उपलब्ध नहीं")
            return
        dialog = BatchDialog(self, lang=self.lang, translator_for=self.batch_translator)
        dialog.present()

    def get_output_text(self):
        buffer = self.output_view.get_buffer()
        return buffer.get_text(buffer.get_start_iter(), buffer.get_end_iter(), True)

    def record_history(self, source, result):
        """सफल अनुवाद history में — चुपचाप विफल रहे तो ऐप नहीं रुके।"""
        if translation_history is None or not source or not result:
            return
        try:
            direction = "H2E" if getattr(self, "direction", "E2H") == "H2E" else "E2H"
            translation_history.add_entry(source, result, direction, data_dir=USER_DATA_DIR)
        except Exception:
            pass

    def on_history_popover(self, widget):
        if translation_history is None:
            self.set_status("हिस्ट्री मॉड्यूल उपलब्ध नहीं")
            return
        popover = Gtk.Popover.new(widget)
        popover.set_size_request(420, 420)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.set_border_width(12)

        head = Gtk.Label(label=self.t("history_title"))
        head.set_xalign(0)
        head.get_style_context().add_class("popover-title")
        box.pack_start(head, False, False, 0)

        self.history_search_entry = Gtk.Entry()
        self.history_search_entry.set_placeholder_text(self.t("history_search"))
        self.history_search_entry.connect("changed", self.on_history_search_changed)
        box.pack_start(self.history_search_entry, False, False, 0)

        scroller = Gtk.ScrolledWindow()
        scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroller.set_min_content_height(260)
        self.history_list_box = Gtk.ListBox()
        self.history_list_box.set_selection_mode(Gtk.SelectionMode.NONE)
        self.history_list_box.connect("row-activated", self.on_history_row_activated)
        scroller.add(self.history_list_box)
        box.pack_start(scroller, True, True, 0)

        clear_btn = Gtk.Button(label=self.t("history_clear"))
        clear_btn.connect("clicked", self.on_history_clear)
        box.pack_start(clear_btn, False, False, 0)

        box.show_all()
        popover.add(box)
        self._history_popover = popover
        self.fill_history_list("")
        popover.popup()

    def on_history_search_changed(self, entry):
        self.fill_history_list(entry.get_text())

    def fill_history_list(self, query):
        if translation_history is None:
            return
        for child in self.history_list_box.get_children():
            self.history_list_box.remove(child)

        try:
            entries = (translation_history.search(query, USER_DATA_DIR, limit=40)
                       if query else translation_history.load_entries(USER_DATA_DIR, limit=40))
        except Exception:
            entries = []

        if not entries:
            empty = Gtk.Label(label=self.t("history_empty"))
            empty.set_xalign(0)
            self.history_list_box.add(empty)
            self.history_list_box.show_all()
            return

        for entry in entries:
            row = Gtk.ListBoxRow()
            row.entry_data = entry
            line = Gtk.Box(spacing=8)

            text_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            title = Gtk.Label(label=f"{entry.get('src', '')[:60]} → {entry.get('dst', '')[:60]}")
            title.set_xalign(0)
            title.set_line_wrap(True)
            sub = Gtk.Label(label=f"{entry.get('dir', 'E2H')} • {entry.get('ts', '')[:16]}")
            sub.set_xalign(0)
            sub.get_style_context().add_class("setting-sub")
            text_col.pack_start(title, False, False, 0)
            text_col.pack_start(sub, False, False, 0)

            star = Gtk.Button(label="★" if entry.get("fav") else "☆")
            star.set_relief(Gtk.ReliefStyle.NONE)
            star.set_tooltip_text("Favourite")
            star.connect("clicked", self.on_history_star, entry)

            line.pack_start(text_col, True, True, 0)
            line.pack_end(star, False, False, 0)
            row.add(line)
            self.history_list_box.add(row)

        self.history_list_box.show_all()

    def on_history_star(self, _widget, entry):
        if translation_history is None:
            return False
        try:
            translation_history.toggle_favourite(entry.get("id"), USER_DATA_DIR)
        except Exception:
            pass
        self.fill_history_list(self.history_search_entry.get_text())
        return True

    def on_history_row_activated(self, _list_box, row):
        entry = getattr(row, "entry_data", None)
        if not entry:
            return
        buffer = self.input_view.get_buffer()
        buffer.set_text(entry.get("src", ""))
        if getattr(self, "_history_popover", None) is not None:
            self._history_popover.popdown()
        self.set_status("🕘 हिस्ट्री से पाठ लिया गया")
        self.auto_translate()

    def on_history_clear(self, _widget=None):
        if translation_history is None:
            return
        try:
            kept = translation_history.clear(USER_DATA_DIR, keep_favourites=True)
        except Exception:
            kept = 0
        self.fill_history_list("")
        self.set_status(f"हिस्ट्री खाली — {kept} पसंदीदा बचे")

    # ---------------- Clipboard watch ----------------
    def clipboard_watch_enabled(self):
        return os.path.exists(CLIPBOARD_WATCH_MARKER)

    def _on_popover_clipboard(self, switch, _pspec):
        enabled = switch.get_active()
        self.set_clipboard_watch(enabled)
        self.set_status("✓ क्लिपबोर्ड देखना चालू" if enabled else "क्लिपबोर्ड देखना बंद")

    def set_clipboard_watch(self, enabled):
        try:
            os.makedirs(USER_DATA_DIR, exist_ok=True)
            if enabled:
                with io.open(CLIPBOARD_WATCH_MARKER, "w", encoding="utf-8"):
                    pass
            elif os.path.exists(CLIPBOARD_WATCH_MARKER):
                os.remove(CLIPBOARD_WATCH_MARKER)
        except OSError:
            return
        self.start_clipboard_watch(enabled)

    def start_clipboard_watch(self, enabled=None):
        if enabled is None:
            enabled = self.clipboard_watch_enabled()
        if not enabled:
            self._clipboard_watch_on = False
            return
        if getattr(self, "_clipboard_watch_on", False):
            return
        try:
            clipboard = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
            clipboard.connect("owner-change", self.on_clipboard_changed)
            self._last_clipboard_text = clipboard.wait_for_text() or ""
            self._clipboard_watch_on = True
        except Exception:
            self._clipboard_watch_on = False

    def on_clipboard_changed(self, clipboard, _event=None):
        if not getattr(self, "_clipboard_watch_on", False):
            return
        try:
            text = (clipboard.wait_for_text() or "").strip()
        except Exception:
            return
        if not text or text == getattr(self, "_last_clipboard_text", ""):
            return
        self._last_clipboard_text = text
        if len(text) > 2000:
            return
        # अपना ही कॉपी किया परिणाम दोबारा अनुवादित न हो
        if text == (self.get_output_text() or "").strip():
            return
        self.input_view.get_buffer().set_text(text)
        self.set_status("📋 क्लिपबोर्ड से पाठ लिया — अनुवाद हो रहा है")
        self.auto_translate()

    def on_print(self, *_args):
        text = self.output_view.get_buffer().get_text(
            self.output_view.get_buffer().get_start_iter(),
            self.output_view.get_buffer().get_end_iter(),
            True,
        )
        if not text.strip():
            self.set_status("प्रिंट के लिए कुछ नहीं")
            return

        operation = Gtk.PrintOperation()
        operation.set_job_name("DM Office Translator")
        state = {"layout": None, "pages": []}
        margin = 36.0            # v3.14.15 — एक ही जगह परिभाषित (begin_print + draw दोनों में)

        def begin_print(operation_, context):
            usable_width = max(100.0, context.get_width() - 2 * margin)
            page_height = max(100.0, context.get_height() - 2 * margin)

            layout = context.create_pango_layout()
            layout.set_font_description(Pango.FontDescription("Sans 11"))
            layout.set_width(int(usable_width * Pango.SCALE))
            layout.set_wrap(Pango.WrapMode.WORD_CHAR)
            layout.set_text(text, -1)
            pages = []
            current_start = 0
            current_height = 0.0
            line_count = layout.get_line_count()

            for idx in range(line_count):
                line = layout.get_line_readonly(idx)
                _, logical = line.get_extents()
                line_h = logical.height / Pango.SCALE
                if current_height + line_h > page_height and idx > current_start:
                    pages.append((current_start, idx))
                    current_start = idx
                    current_height = line_h
                else:
                    current_height += line_h
            pages.append((current_start, line_count))

            state["layout"] = layout
            state["pages"] = pages
            operation_.set_n_pages(max(1, len(pages)))

        def draw(operation_, context, page_nr):
            layout = state["layout"]
            if layout is None or page_nr >= len(state["pages"]):
                return
            start_line, end_line = state["pages"][page_nr]
            cr = context.get_cairo_context()
            cr.set_source_rgb(0, 0, 0)
            y = margin
            for idx in range(start_line, end_line):
                line = layout.get_line_readonly(idx)
                _, logical = line.get_extents()
                # v3.14.14 — Pango का सही baseline, वरना देवनागरी मात्राएँ कटती हैं
                baseline = -logical.y / Pango.SCALE
                cr.move_to(margin, y + baseline)
                PangoCairo.show_layout_line(cr, line)
                y += logical.height / Pango.SCALE

        operation.connect("begin-print", begin_print)
        operation.connect("draw-page", draw)
        try:
            operation.run(Gtk.PrintOperationAction.PRINT_DIALOG, self)
        except Exception as exc:  # noqa: BLE001
            self.set_status(f"प्रिंट नहीं हो सका: {exc}")

    def on_save(self, *_args):
        text = self.output_view.get_buffer().get_text(
            self.output_view.get_buffer().get_start_iter(),
            self.output_view.get_buffer().get_end_iter(),
            True,
        )
        if not text.strip():
            self.set_status("सहेजने के लिए कुछ नहीं")
            return

        chooser = Gtk.FileChooserDialog(
            title="परिणाम सहेजें", transient_for=self,
            action=Gtk.FileChooserAction.SAVE,
        )
        chooser.add_buttons(
            "रद्द करें", Gtk.ResponseType.CANCEL, "सहेजें", Gtk.ResponseType.OK
        )
        chooser.set_current_name("translation.txt")
        chooser.set_do_overwrite_confirmation(True)

        if chooser.run() == Gtk.ResponseType.OK:
            path = chooser.get_filename()
            try:
                with io.open(path, "w", encoding="utf-8") as fh:
                    fh.write(text)
                self.set_status(f"✓ सहेजा गया: {os.path.basename(path)}")
            except OSError as exc:
                self.set_status(f"सहेजा नहीं जा सका: {exc}")

        chooser.destroy()

    # ------------------------------------------------------------
    # UI Rebuild (Language / Theme change)
    # ------------------------------------------------------------
    def rebuild_ui(self):
        input_text = self.get_input_text()
        buffer = self.output_view.get_buffer()
        output_text = buffer.get_text(
            buffer.get_start_iter(), buffer.get_end_iter(), True
        )
        unknown_words = list(self._last_unknown_words)

        self._cancel_pending_translation()

        # v3.14.14 — पुराना कंटेनर ठीक से हटाएँ, वरना विजेट लीक होते हैं
        old_outer = getattr(self, "outer", None)
        if old_outer is not None:
            self.remove(old_outer)
            old_outer.destroy()

        self.build_ui()
        self.show_all()

        # v3.14.14 — पाठ वापस डालते समय अनुवाद/दिशा-पहचान न चले
        self._suppress_auto_detect = True
        try:
            input_buffer = self.input_view.get_buffer()
            if hasattr(self, "_on_input_changed_id") and self._on_input_changed_id:
                try:
                    input_buffer.handler_block(self._on_input_changed_id)
                except Exception:
                    pass
            input_buffer.set_text(input_text)
            if hasattr(self, "_on_input_changed_id") and self._on_input_changed_id:
                try:
                    input_buffer.handler_unblock(self._on_input_changed_id)
                except Exception:
                    pass
        finally:
            self._suppress_auto_detect = False

        self.set_output_text(output_text, unknown_words)
        self.update_input_counter()
        self.refresh_placeholder()
        self.refresh_online_state()
        self.reload_dictionary()
        self.tick_clock()

    def on_language_selected(self, widget, code):
        if not widget.get_active() or code == self.lang:
            return
        popover = getattr(self, "_lang_popover", None)
        if popover is not None:
            popover.popdown()
        if not save_language(code):
            self.set_status("भाषा सहेजी नहीं जा सकी")
            return
        self.lang = code
        GLib.idle_add(self.apply_language_change, code)

    def apply_language_change(self, code):
        try:
            self.rebuild_ui()
            self.set_status(
                "✓ भाषा हिन्दी में बदल दी गई" if code == "hi"
                else "✓ Language changed to English"
            )
        except Exception as exc:  # noqa: BLE001
            self.set_status(f"भाषा बदलने में समस्या: {exc}")
        return False

    # ------------------------------------------------------------
    # Help / Tips / Proper Use / About & Feedback Dialogs
    # ------------------------------------------------------------
    def simple_dialog(self, title, body):
        dialog = Gtk.MessageDialog(
            transient_for=self, modal=True,
            message_type=Gtk.MessageType.INFO,
            buttons=Gtk.ButtonsType.OK, text=title,
        )
        dialog.format_secondary_text(body)
        dialog.run()
        dialog.destroy()

    def help_and_about_text(self):
        """Quick Tips + Proper Use + About + Keyboard Shortcuts एक ही साफ विंडो में।"""
        tips_block = (
            f"{self.t('tips_title')}:\n"
            f"  ✓ {self.t('tip1')}\n"
            f"  ✓ {self.t('tip2')}\n"
            f"  ✓ {self.t('tip3')}\n\n"
            f"{self.t('usage_title')}:\n"
            f"  {self.t('usage_text')}\n\n"
            "────────────────────────────────────────\n\n"
        )

        if self.lang == "hi":
            return tips_block + (
                f"DM Office Translator — संस्करण {APP_VERSION}\n"
                f"{OFFICE_NAME or self.t('office_default')}\n\n"
                "यह उपकरण सरकारी कार्यालयों में हिन्दी ↔ अंग्रेज़ी अनुवाद के लिए बनाया गया है।\n"
                "dictionary पहले देखी जाती है, बचे शब्दों का लिप्यांतरण होता है, और Online mode\n"
                "में पूरा अनुवाद Google/MyMemory से आता है।\n\n"
                "कीबोर्ड शॉर्टकट (किसी भी ऐप में काम करते हैं):\n"
                "  • Alt + Space — English → Hindi\n"
                "  • Alt + H — Hindi → English\n"
                "  • Alt + T — Online mode चालू/बंद\n\n"
                "शॉर्टकट काम न करें तो: dm-office-tools-shortcuts\n\n"
                "फ़ाइलें:\n"
                f"  dictionary : {os.path.join(USER_DATA_DIR, 'dictionary')}\n"
                f"  backups    : {os.path.join(USER_DATA_DIR, 'backups')}\n\n"
                f"GitHub     : {GITHUB_URL}\n"
                f"सुझाव/शिकायत : {GITHUB_ISSUES_URL}"
            )

        return tips_block + (
            f"DM Office Translator — version {APP_VERSION}\n"
            f"{OFFICE_NAME or self.t('office_default')}\n\n"
            "This tool is built for Hindi <-> English translation in government offices.\n"
            "The dictionary is checked first, remaining words are transliterated, and in Online\n"
            "mode the whole text is translated through Google/MyMemory.\n\n"
            "Keyboard shortcuts (work in any application):\n"
            "  • Alt + Space — English → Hindi\n"
            "  • Alt + H — Hindi → English\n"
            "  • Alt + T — Online mode on/off\n\n"
            "If the shortcuts stop working: dm-office-tools-shortcuts\n\n"
            "Files:\n"
            f"  dictionary : {os.path.join(USER_DATA_DIR, 'dictionary')}\n"
            f"  backups    : {os.path.join(USER_DATA_DIR, 'backups')}\n\n"
            f"GitHub     : {GITHUB_URL}\n"
            f"Feedback   : {GITHUB_ISSUES_URL}"
        )

    def show_text_window(self, title, body, url=None, url_label=None):
        dialog = Gtk.Dialog(title=title, transient_for=self, modal=True)
        dialog.set_default_size(680, 540)
        dialog.add_button("बंद करें / Close", Gtk.ResponseType.CLOSE)

        box = dialog.get_content_area()
        box.set_border_width(14)

        scroller = Gtk.ScrolledWindow()
        scroller.get_style_context().add_class("editor-frame")
        scroller.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)

        view = Gtk.TextView()
        view.set_editable(False)
        view.set_cursor_visible(False)
        view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        view.set_left_margin(14)
        view.set_right_margin(14)
        view.set_top_margin(12)
        view.set_bottom_margin(12)
        view.set_pixels_above_lines(2)
        view.set_pixels_below_lines(2)
        view.get_buffer().set_text(body)
        scroller.add(view)
        box.pack_start(scroller, True, True, 0)

        if url:
            open_button = self.icon_button(
                url_label or url, lambda *_: self.open_url(url), css_class="primary-btn"
            )
            box.pack_start(open_button, False, False, 8)

        dialog.show_all()
        dialog.run()
        dialog.destroy()

    def open_url(self, url):
        try:
            if Gtk.show_uri_on_window(self, url, Gdk.CURRENT_TIME):
                return True
        except Exception:
            pass
        try:
            import webbrowser
            return webbrowser.open(url)
        except Exception:
            self.set_status(f"ब्राउज़र नहीं खुला: {url}")
            return False

    def on_help_dialog(self, *_args):
        """Help — Quick Tips, Proper Use और About/Shortcuts की पूरी जानकारी।"""
        self.show_text_window(
            "Help & About — DM Office Translator",
            self.help_and_about_text(),
            url=GITHUB_URL,
            url_label="GitHub पर खोलें / Open GitHub",
        )

    def on_help_feedback(self, *_args):
        """Feedback — सुझाव के लिए GitHub Issues खोलें।"""
        self.open_url(GITHUB_ISSUES_URL)
        self.simple_dialog(
            "Feedback / सुझाव-प्रतिक्रिया",
            (
                "फ़ीडबैक, सुझाव या समस्या के लिए GitHub Issues खोल दिया गया है:\n"
                f"{GITHUB_ISSUES_URL}\n\n"
                "वहाँ लिखें कि क्या समस्या आई — हम मिलकर उसका समाधान करेंगे।\n\n"
                "त्वरित सुझाव और शॉर्टकट की जानकारी के लिए Help (?) आइकन देखें।"
            ),
        )


APP_LOCK_FILE = os.path.join(USER_DATA_DIR, "app.lock")
ERROR_LOG = os.path.join(USER_DATA_DIR, "last_error.log")


def raise_existing_window():
    import subprocess

    for command in (
        ["wmctrl", "-a", "DM Office Translator"],
        ["xdotool", "search", "--name", "DM Office Translator", "windowactivate"],
    ):
        try:
            if subprocess.run(command, check=False, timeout=3).returncode == 0:
                return True
        except Exception:
            continue
    return False


def acquire_single_instance():
    import fcntl

    handle = None
    try:
        os.makedirs(USER_DATA_DIR, exist_ok=True)
        # v3.14.14 — "a+" से खोलें, वरना दो प्रक्रियाएँ एक-दूसरे का lock मिटा सकती हैं
        handle = io.open(APP_LOCK_FILE, "a+")
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        # lock मिलने के बाद ही PID लिखें (race condition बंद)
        try:
            handle.seek(0)
            handle.truncate()
            handle.write(str(os.getpid()))
            handle.flush()
        except OSError:
            pass
        return handle
    except OSError as exc:
        if handle is not None:
            try:
                handle.close()
            except OSError:
                pass
        if exc.errno in (errno.EACCES, errno.EAGAIN, errno.EWOULDBLOCK):
            return None
        return True


def log_and_show_error(exc):
    import traceback

    details = traceback.format_exc()
    try:
        os.makedirs(USER_DATA_DIR, exist_ok=True)
        with io.open(ERROR_LOG, "a", encoding="utf-8") as fh:
            fh.write(f"\n--- {datetime.datetime.now()} ---\n{details}")
    except OSError:
        pass

    print(details, file=sys.stderr)

    try:
        dialog = Gtk.MessageDialog(
            message_type=Gtk.MessageType.ERROR,
            buttons=Gtk.ButtonsType.OK,
            text="DM Office Translator खुल नहीं सका",
        )
        dialog.format_secondary_text(
            f"{exc}\n\nपूरी जानकारी यहाँ सुरक्षित है:\n{ERROR_LOG}"
        )
        dialog.run()
        dialog.destroy()
    except Exception:
        pass


def main():
    if "--version" in sys.argv:
        print(f"DM Office Translator {APP_VERSION}")
        return

    lock_handle = acquire_single_instance()
    if lock_handle is None:
        raise_existing_window()
        print("DM Office Translator पहले से खुला है — वही window सामने लाई गई।")
        return

    try:
        app = Dashboard()
    except Exception as first_error:  # noqa: BLE001
        # v3.14.11 — थीम/सिस्टम वाली गड़बड़ से ऐप बंद न हो: लाइट थीम पर एक बार और कोशिश
        try:
            save_theme("light")
        except Exception:
            pass
        try:
            app = Dashboard()
        except Exception:  # noqa: BLE001
            log_and_show_error(first_error)
            sys.exit(1)

    try:
        app.connect("destroy", Gtk.main_quit)
        app.show_all()
        app.refresh_placeholder()
        app.refresh_online_state()
        Gtk.main()
    except Exception as exc:  # noqa: BLE001
        log_and_show_error(exc)
        sys.exit(1)


if __name__ == "__main__":
    main()
