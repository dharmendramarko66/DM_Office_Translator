#!/usr/bin/env python3
"""DM Office Translator — Dashboard UI (v3.4.0).

एक ही window में:
  * ऊपर नीला header — नाम, संस्करण, न्यायालय
  * मोड पट्टी — दिशा, Online mode, dictionary की स्थिति
  * तीन panels — Input, Translation, Dictionary Manager (side panel)
  * नीचे सुविधाओं की पट्टी, सुझाव, विकल्प और status bar (तारीख़-समय के साथ)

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
    APP_VERSION = "3.13.3"

import english_to_hindi_hybrid as e2h_engine
import hindi_to_english_hybrid as h2e_engine
import smart_dictionary_manager as sdm

try:
    import text_options
except ImportError:  # pragma: no cover
    text_options = None

USER_DATA_DIR = os.path.expanduser("~/.dm_office_tools")
DICT_DIR = os.path.join(USER_DATA_DIR, "dictionary")
ONLINE_MARKER = os.path.join(USER_DATA_DIR, "transliteration_mode")
# v3.8.52 — ऑफलाइन-ओनली मोड का marker (इंजन भी यही फ़ाइल देखते हैं)
OFFLINE_ONLY_MARKER = os.path.join(USER_DATA_DIR, "offline_mode")
# v3.8.55 — तीन स्पष्ट मोड
DICT_ONLINE_MARKER = os.path.join(USER_DATA_DIR, "dict_online_mode")
# v3.8.63 — इनपुट की भाषा अपने आप पहचानें (default चालू; बंद करने की फ़ाइल)
AUTO_DETECT_OFF_MARKER = os.path.join(USER_DATA_DIR, "auto_detect_off")

ICON_PATH = "/usr/share/dm-office-tools/dm-office-translator.png"
GITHUB_URL = "https://github.com/dharmendramarko66/DM_Office_Translator"
GITHUB_ISSUES_URL = GITHUB_URL + "/issues"

# v3.8.36 — बैनर के तीन गोल बटनों के चित्र (v3.8.39 — बदलना हो तो यहीं)
ICON_PIXELS = 32

# v3.8.92 — इनपुट और परिणाम के खाने एक ही न्यूनतम चौड़ाई के रहें
PANEL_MIN_WIDTH = 480
ICON_DIRS = (
    "/usr/share/dm-office-tools/icons",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "icons"),
)


def icon_path(name):
    """आइकन की फ़ाइल ढूँढें (package में, वरना प्रोजेक्ट में)।"""
    for folder in ICON_DIRS:
        candidate = os.path.join(folder, f"{name}.png")
        if os.path.exists(candidate):
            return candidate
    return None
LANG_FILE = os.path.join(USER_DATA_DIR, "ui_language")

STRINGS = {
    "app_sub": {"hi": "स्मार्ट अनुवाद — स्मार्ट गवर्नेंस के लिए",
                "en": "Smart Translation for Smart Governance"},
    "mode": {"hi": "अनुवाद की दिशा :", "en": "Translation Mode :"},
    "dir_e2h": {"hi": "English → Hindi", "en": "English → Hindi"},
    "dir_h2e": {"hi": "Hindi → English", "en": "Hindi → English"},
    "offline_only": {"hi": "ऑफलाइन-ओनली", "en": "Offline-only"},
    "mode_online": {"hi": "ऑनलाइन मोड", "en": "Online Mode"},
    "auto_detect": {"hi": "स्वतः भाषा पहचान", "en": "Auto-Detect"},
    "mode_dict_online": {"hi": "डिस्कनरी + ऑनलाइन", "en": "Dictionary + Online"},
    "mode_dict_offline": {"hi": "डिस्कनरी + ऑफलाइन", "en": "Dictionary + Offline"},
    "chip_ready": {"hi": "✔ Offline Dictionary Ready", "en": "✔ Offline Dictionary Ready"},
    "chip_online": {"hi": "🌐 Online Mode", "en": "🌐 Online Mode"},
    "input_title": {"hi": "Input Text / लिखें", "en": "Input Text"},
    "output_title": {"hi": "Translation / अनुवाद परिणाम", "en": "Translation / Result"},
    "translate": {"hi": "🔄 अनुवाद करें", "en": "🔄 Translate"},
    "paste": {"hi": "📋 Paste", "en": "📋 Paste"},
    "clear": {"hi": "⌨ Clear", "en": "⌨ Clear"},
    "swap": {"hi": "🔁 Swap", "en": "🔁 Swap"},
    "copy": {"hi": "⧉ कॉपी करें", "en": "⧉ Copy"},
    "print": {"hi": "🖨 प्रिंट करें", "en": "🖨 Print"},
    "save": {"hi": "⤓ सहेजें", "en": "⤓ Save"},
    "dict_title": {"hi": "Dictionary Manager", "en": "Dictionary Manager"},
    "btn_new": {"hi": "➕ नया शब्द जोड़ें", "en": "➕ Add New Word"},
    "btn_edit": {"hi": "✏️ शब्द सुधारें / खोजें और हटाएँ", "en": "✏️ Edit / Search / Delete"},
    "btn_bulk_main": {"hi": "📋 एक साथ कई शब्द जोड़ें", "en": "📋 Add Many Words at Once"},
    "entries": {"hi": "कुल प्रविष्टियाँ", "en": "Total Entries"},
    "dict_e2h": {"hi": "अंग्रेज़ी-हिन्दी डिक्शनरी", "en": "English-Hindi Dictionary"},
    "dict_h2e": {"hi": "हिन्दी-अंग्रेज़ी डिक्शनरी", "en": "Hindi-English Dictionary"},
    "tips_title": {"hi": "💡 त्वरित सुझाव", "en": "💡 Quick Tips"},
    "tip1": {"hi": "तेज़ अनुवाद के लिए शब्दकोश का उपयोग करें।",
             "en": "Use the dictionary for fast translation."},
    "tip2": {"hi": "स्थानीय एवं सरकारी शब्दों के लिए हाइब्रिड डिक्शनरी देखें।",
             "en": "Check the hybrid dictionary for local and official words."},
    "tip3": {"hi": "गलती होने पर शब्द सुधारें और पुनः अनुवाद करें।",
             "en": "If something is wrong, correct the word and translate again."},
    "options_title": {"hi": "🚀 अतिरिक्त विकल्प", "en": "🚀 Extra Options"},
    "opt_cap": {"hi": "स्वतः कैपिटलाइजेशन", "en": "Auto Capitalisation"},
    "opt_space": {"hi": "अतिरिक्त स्पेस हटाएँ", "en": "Remove Extra Spaces"},
    "usage_title": {"hi": "ℹ उचित उपयोग", "en": "ℹ Proper Use"},
    "usage_text": {
        "hi": "यह टूल विशेष रूप से निजी/शासकीय कार्यालयों में डेटा एंट्री के कार्य को "
              "सरल, सटीक और तेज़ बनाने के उद्देश्य से विकसित किया गया है।",
        "en": "This tool is developed to make data-entry work in private and government "
              "offices simple, accurate and fast.",
    },
    "exit": {"hi": "⏻ बंद करें", "en": "⏻ Exit"},
    "ready": {"hi": "● तैयार…", "en": "● Ready…"},
    "language": {"hi": "🌐 भाषा", "en": "🌐 Language"},
    "btn_help": {"hi": "सुझाव", "en": "Feedback"},
    "btn_about": {"hi": "जानकारी", "en": "About"},
    "btn_language": {"hi": "भाषा", "en": "Language"},
    "office_default": {
        "hi": "निजी / सरकारी कार्यालय",
        "en": "Private / Government Office",
    },
    "placeholder": {
        "hi": "यहाँ अंग्रेज़ी या हिन्दी में कोई भी पाठ लिखें…",
        "en": "Type any text here in English or Hindi…",
    },
    "about": {"hi": "ℹ जानकारी", "en": "ℹ About"},
    "help": {"hi": "❓ सहायता", "en": "❓ Help"},
    "feat1": {"hi": "हाइब्रिड डिक्शनरी", "en": "Hybrid Dictionary"},
    "feat1s": {"hi": "(≈ 5000 शब्द)", "en": "(≈ 5000 words)"},
    "feat2": {"hi": "जिला / तहसील / थाना", "en": "District / Tehsil / Thana"},
    "feat2s": {"hi": "विशेष शब्दावली", "en": "Special vocabulary"},
    "feat3": {"hi": "कार्यालयीन शब्दावली", "en": "Office Vocabulary"},
    "feat3s": {"hi": "(Court, Revenue etc.)", "en": "(Court, Revenue etc.)"},
    "feat4": {"hi": "नाम, पद एवं पदनाम", "en": "Names and Designations"},
    "feat4s": {"hi": "(Officer / Rank)", "en": "(Officer / Rank)"},
    "feat5": {"hi": "स्थानीय शब्द", "en": "Local Words"},
    "feat5s": {"hi": "(स्थानीय शब्द)", "en": "(local words)"},
}


def current_language():
    try:
        with io.open(LANG_FILE, encoding="utf-8") as fh:
            value = fh.read().strip().lower()
        if value in ("hi", "en"):
            return value
    except OSError:
        pass
    return "hi"


def save_language(lang):
    try:
        os.makedirs(USER_DATA_DIR, exist_ok=True)
        with io.open(LANG_FILE, "w", encoding="utf-8") as fh:
            fh.write(lang)
        return True
    except OSError:
        return False
# v3.8.21 — कार्यालय और उपयोगकर्ता का नाम अब कोड में नहीं;
# चाहें तो इन दो फ़ाइलों में लिखें:
#   ~/.dm_office_tools/office_name
#   ~/.dm_office_tools/user_name
def _read_setting(filename, default=""):
    try:
        with io.open(os.path.join(USER_DATA_DIR, filename), encoding="utf-8") as fh:
            value = fh.read().strip()
        return value or default
    except OSError:
        return default


OFFICE_NAME = _read_setting("office_name")
# नाम पहले जैसा — यह नहीं बदलना था (v3.8.23)
USER_DISPLAY_NAME = _read_setting("user_name", "Dharmendra Marko")
MAX_CHARS = 5000

CSS = b"""
/* DM Office Translator - Modern Professional Theme */
window {
    background-color: #f3f6fb;
    color: #172b4d;
    font-family: "Noto Sans", "Noto Sans Devanagari", sans-serif;
    font-size: 14px;
}

.banner {
    background-image: linear-gradient(110deg, #082f75, #0b469b 58%, #123f83);
    border: 1px solid #1b58a5;
    border-radius: 15px;
    padding: 15px;
}
.banner-title { color: #ffffff; font-size: 25px; font-weight: bold; }
.banner-sub { color: #d8e7ff; font-size: 15px; font-style: italic; }
.banner-info { color: #d8e7ff; font-size: 12px; }
.banner-name { color: #ffffff; font-size: 17px; font-weight: bold; }
.logo-dm { color: #ffd166; font-size: 42px; font-weight: bold; }
.logo-rest { color: #ffffff; font-size: 42px; font-weight: bold; }
.glossy-label { color: #ffffff; font-size: 13px; font-weight: bold; }

button.icon-plain {
    background-image: none;
    background-color: transparent;
    border: none;
    box-shadow: none;
    padding: 0;
    min-width: 36px;
    min-height: 36px;
}
button.icon-plain:hover { background-color: rgba(255, 255, 255, 0.14); border-radius: 18px; }
.vline { background-color: #75a9ed; }
.swap-icon { color: #12479f; font-size: 26px; font-weight: bold; }

.tri-saffron { background-color: #ff9933; }
.tri-white { background-color: #ffffff; }
.tri-green { background-color: #138808; }

button {
    border-radius: 9px;
    padding: 10px;
    font-size: 15px;
    transition: none;
}
button:focus { outline-color: #76a9ed; }
button.soft {
    background-image: linear-gradient(180deg, #ffffff, #edf3fc);
    color: #18365f;
    border: 1px solid #c8d7eb;
    border-radius: 9px;
}
button.soft:hover {
    background-image: linear-gradient(180deg, #f3f8ff, #dfeafa);
    border-color: #8fb4e5;
}
button.primary {
    background-image: linear-gradient(180deg, #27a968, #117447);
    color: #ffffff;
    font-weight: bold;
    border: 1px solid #0d6b40;
    border-radius: 10px;
}
button.primary:hover { background-image: linear-gradient(180deg, #31bd79, #168653); }
button.blue {
    background-image: linear-gradient(180deg, #2785d3, #104b9e);
    color: #ffffff; font-weight: bold; border: 1px solid #0b3d91;
}
button.blue:hover { background-image: linear-gradient(180deg, #3999e5, #165bb4); }
button.purple {
    background-image: linear-gradient(180deg, #9272ca, #624494);
    color: #ffffff; font-weight: bold; border: 1px solid #4a235a;
}
button.purple:hover { background-image: linear-gradient(180deg, #a184d8, #7352a7); }
button.exit {
    background-image: linear-gradient(180deg, #27a968, #117447);
    color: #ffffff; font-weight: bold; border: 1px solid #0d6b40;
}
button.exit:hover { background-image: linear-gradient(180deg, #31bd79, #168653); }

button.circle {
    background-image: linear-gradient(180deg, #1d67b7, #10438f);
    color: #ffffff; border: 1px solid #70a9e8;
    border-radius: 22px; padding: 0; min-width: 43px; min-height: 43px;
    font-size: 15px; font-weight: bold;
}
button.circle:hover { background-image: linear-gradient(180deg, #287bd0, #1556a6); }
button.grad-glossy {
    background-image: linear-gradient(180deg, #2788dc, #0c4a9a);
    color: #ffffff; border: 1px solid #78b7f1;
    border-radius: 23px; padding: 0; min-width: 47px; min-height: 47px;
    font-size: 18px; font-weight: bold;
}
button.grad-glossy:hover { background-image: linear-gradient(180deg, #3999e8, #1559ad); }

button.grad-glossy-green {
    background-image: linear-gradient(180deg, #2fa96a, #10673f);
    color: #ffffff; border: 1px solid #6fd39b;
    border-radius: 23px; padding: 0; min-width: 47px; min-height: 47px;
    font-size: 18px; font-weight: bold;
}
button.grad-glossy-green:hover { background-image: linear-gradient(180deg, #3bbc7b, #12794a); }
button.grad-glossy-purple {
    background-image: linear-gradient(180deg, #7a5cc4, #432f7a);
    color: #ffffff; border: 1px solid #a98fe0;
    border-radius: 23px; padding: 0; min-width: 47px; min-height: 47px;
    font-size: 15px; font-weight: bold;
}
button.grad-glossy-purple:hover { background-image: linear-gradient(180deg, #8c6dd6, #4f388c); }
button.winbtn {
    background-image: none; background-color: #164b91;
    color: #ffffff; border: 1px solid #6b9bd2;
    border-radius: 7px; padding: 1px; min-width: 26px; min-height: 22px;
    font-size: 12px; font-weight: bold;
}
button.winbtn:hover { background-image: none; background-color: #bd3c45; }
button.grad-blue {
    background-image: linear-gradient(180deg, #318bd4, #104b9e);
    color: #ffffff; border: 1px solid #0b3d91; border-radius: 10px; padding: 7px;
}
button.grad-purple {
    background-image: linear-gradient(180deg, #9674ce, #60418f);
    color: #ffffff; border: 1px solid #4a235a; border-radius: 10px; padding: 7px;
}
button.grad-green {
    background-image: linear-gradient(180deg, #2eb875, #116d43);
    color: #ffffff; border: 1px solid #0f5b36; border-radius: 10px; padding: 7px;
}

.card {
    background-color: #ffffff;
    border: 1px solid #d5e0ef;
    border-radius: 13px;
}
.panel-head-blue {
    background-image: linear-gradient(90deg, #0b3d91, #1556a8);
    border-radius: 11px;
    padding: 9px;
}
.panel-head-green {
    background-image: linear-gradient(90deg, #08734b, #15915d);
    border-radius: 11px;
    padding: 9px;
}
.panel-head { color: #ffffff; font-size: 19px; font-weight: bold; }
.panel-body { padding: 9px; }

textview {
    background-color: #ffffff;
    /* v3.9.2 - fixed dark text colour, so dark GTK themes cannot make it white-on-white */
    color: #172b4d;
    border: 1px solid #d6dfeb;
    border-radius: 10px;
    padding: 8px;
    font-size: 19px;
}
/* v3.8.10 - colour kept out of CSS so text tags win */
textview text { background-color: #ffffff; }
textview:focus { border: 1px solid #6b9fe0; }
entry {
    background-color: #ffffff;
    color: #1c2d45;
    border: 1px solid #ccd8e8;
    border-radius: 8px;
    padding: 8px;
    font-size: 15px;
}
entry:focus { border: 1px solid #4f8fd7; }

.chip-ok {
    background-color: #e6f7ed; color: #116b43;
    border: 1px solid #a9dfbf; border-radius: 12px;
    padding: 8px; font-size: 13px; font-weight: bold;
}
.chip-warn {
    background-color: #fff4e5; color: #a35b00;
    border: 1px solid #ffd8a8; border-radius: 12px;
    padding: 8px; font-size: 13px; font-weight: bold;
}

.feature {
    background-color: #f8fafd; border: 1px solid #dbe3ec;
    border-radius: 11px; padding: 9px;
}
.feature-label { font-size: 14px; font-weight: bold; color: #14324f; }
.feature-sub { font-size: 12px; color: #65758b; }
.feature-1 { background-color: #f2edff; border: 1px solid #d8c9fa; border-radius: 11px; padding: 9px; }
.feature-2 { background-color: #e7f8f2; border: 1px solid #b8e6d5; border-radius: 11px; padding: 9px; }
.feature-3 { background-color: #fff3e7; border: 1px solid #f4d5b4; border-radius: 11px; padding: 9px; }
.feature-4 { background-color: #edf4ff; border: 1px solid #c5daf8; border-radius: 11px; padding: 9px; }
.feature-5 { background-color: #fff0f1; border: 1px solid #f3c8ce; border-radius: 11px; padding: 9px; }

.bottom-head {
    background-image: linear-gradient(90deg, #0b3d91, #1556a8);
    border-radius: 10px;
    padding: 9px;
}
.bottom-head-label { color: #ffffff; font-size: 16px; font-weight: bold; }
.placeholder-text { color: #9aa7b8; font-size: 15px; }
.section { font-size: 16px; font-weight: bold; color: #14324f; }
.hint { font-size: 14px; color: #4a5b70; }
.total-strong { font-size: 14px; font-weight: bold; color: #172b4d; }
.footer {
    background-image: linear-gradient(90deg, #082f75, #104b9e);
    border: 1px solid #1a559e;
    border-radius: 11px;
    padding: 10px;
}
.footer-label { color: #ffffff; font-size: 14px; }
"""


class TricolourCurve(Gtk.DrawingArea):
    """दाईं ओर नीचे से मुड़ता हुआ तिरंगा — Cairo से खींचा गया (v3.8.0)।"""

    def __init__(self):
        super().__init__()
        self.set_size_request(230, 54)
        self.connect("draw", self.on_draw)

    def on_draw(self, widget, cr):
        width = widget.get_allocated_width()
        height = widget.get_allocated_height()

        bands = (
            ((1.00, 0.60, 0.20), 0.00),   # केसरिया
            ((1.00, 1.00, 1.00), 0.19),   # सफ़ेद
            ((0.07, 0.53, 0.03), 0.38),   # हरा
        )

        for (red, green, blue), offset in bands:
            cr.set_source_rgb(red, green, blue)
            cr.set_line_width(max(6.0, height * 0.17))
            radius = width * (0.95 - offset)
            cr.arc(0, height * 1.25, radius, -0.60, -0.02)
            cr.stroke()

        return False


class Dashboard(Gtk.Window):

    def __init__(self):
        super().__init__(title="DM Office Translator")

        # v3.9.4 — ऐप हमेशा लाइट रंग-योजना में चले। डार्क थीम में GTK पाठ का रंग
        # सफ़ेद कर देता था, जिससे सफ़ेद पृष्ठभूमि पर अक्षर छिप जाते थे।
        try:
            gtk_settings = Gtk.Settings.get_default()
            if gtk_settings is not None:
                # v3.9.5 — कुछ थीम सिर्फ़ डार्क रूप में आती हैं, इसलिए थीम का नाम भी लाइट रखें
                gtk_settings.set_property("gtk-application-prefer-dark-theme", False)
                gtk_settings.set_property("gtk-theme-name", "Adwaita")
        except Exception:
            pass

        # v3.8.25 — Dock में अलग आइकन न दिखे; यही नाम .desktop की
        # StartupWMClass से मिलता है।
        try:
            GLib.set_prgname("dm-office-tools")
            GLib.set_application_name("DM Office Translator")
        except Exception:
            pass
        try:
            self.set_wmclass("dm-office-tools", "dm-office-tools")
        except Exception:
            pass
        # v3.8.24 — स्क्रीन से बड़ी window न खुले, वरना किनारे कट जाते हैं
        try:
            screen = Gdk.Screen.get_default()
            screen_width = screen.get_width() if screen else 1360
            screen_height = screen.get_height() if screen else 920
        except Exception:
            screen_width, screen_height = 1360, 920

        self.set_default_size(
            min(1360, int(screen_width * 0.94)),
            min(920, int(screen_height * 0.90)),
        )
        self.set_position(Gtk.WindowPosition.CENTER)

        # v3.8.0 — सिस्टम का title bar हटाकर अपने बटन बैनर में
        self.set_decorated(False)

        # v3.8.10 — Ctrl+C / Ctrl+V पूरी App में (key-press handler से)
        self.add_events(Gdk.EventMask.KEY_PRESS_MASK)
        self.connect("key-press-event", self.on_window_key_press)

        if os.path.exists(ICON_PATH):
            try:
                self.set_icon_from_file(ICON_PATH)
            except Exception:
                pass

        self.direction = "E2H"
        self.lang = current_language()
        self.dict_entries = {}
        self.managers = []

        os.makedirs(DICT_DIR, exist_ok=True)

        self.apply_css()
        self.build_ui()
        self.refresh_online_state()
        self.tick_clock()

        # v3.8.26 — dictionary गिनती बाद में; window पहले खुले
        GLib.idle_add(self._deferred_startup)

        GLib.timeout_add_seconds(30, self.tick_clock)

    # ------------------------------------------------------------
    # helpers
    # ------------------------------------------------------------
    def t(self, key):
        """अनुवादित UI पाठ (hi/en)।"""
        entry = STRINGS.get(key, {})
        return entry.get(self.lang, entry.get("hi", key))

    def apply_css(self):
        """CSS त्रुटि हो तो भी App खुलना चाहिए (v3.4.1)।"""
        for css in (CSS, b"window { background-color: #eef2f7; }"):
            provider = Gtk.CssProvider()
            try:
                provider.load_from_data(css)
            except Exception:
                continue
            try:
                Gtk.StyleContext.add_provider_for_screen(
                    Gdk.Screen.get_default(), provider,
                    Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
                )
                return
            except Exception:
                continue

    def card(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        box.get_style_context().add_class("card")
        return box

    def button(self, text, callback, css_class="soft"):
        button = Gtk.Button(label=text)
        button.get_style_context().add_class(css_class)
        button.connect("clicked", callback)
        return button

    def header_bar(self, text, css_class="panel-head-blue", extra=None):
        bar = Gtk.Box(spacing=8)
        bar.get_style_context().add_class(css_class)
        label = Gtk.Label()
        # v3.6.0 — रंगीन पट्टी पर सफ़ेद मोटा पाठ, तभी साफ़ दिखता है।
        label.set_markup(
            f"<span size='large' weight='bold' foreground='#ffffff'>{text}</span>"
        )
        label.set_xalign(0)
        bar.pack_start(label, True, True, 0)
        if extra is not None:
            bar.pack_end(extra, False, False, 0)
        return bar

    # ------------------------------------------------------------
    # UI
    # ------------------------------------------------------------
    def build_ui(self):
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        outer.set_border_width(10)
        self.add(outer)
        self.outer = outer

        outer.pack_start(self.build_banner(), False, False, 0)
        outer.pack_start(self.build_mode_bar(), False, False, 0)
        outer.pack_start(self.build_main_area(), True, True, 0)
        outer.pack_start(self.build_feature_strip(), False, False, 0)
        outer.pack_start(self.build_bottom_row(), False, False, 0)
        outer.pack_start(self.build_footer(), False, False, 0)

    # ---------------- banner ----------------
    def build_banner(self):
        """बैनर — चित्र जैसा: लोगो + रेखा + बड़ा शीर्षक, नाम/संस्करण, और
        दाईं ओर ऊपर विंडो बटन, उनके नीचे गोल बटन।"""
        wrapper = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)

        banner = Gtk.Box(spacing=16)
        banner.get_style_context().add_class("banner")

        # v3.8.18 — पूरे बैनर (और उसके लेबल) पर पकड़कर window खींची जा सके
        drag_area = Gtk.EventBox()
        drag_area.set_visible_window(False)
        drag_area.add(banner)
        drag_area.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        drag_area.connect("button-press-event", self.on_banner_press)

        # ---------- 1) लोगो ----------
        logo = None
        if os.path.exists(ICON_PATH):
            try:
                pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(
                    ICON_PATH, 74, 74, True
                )
                logo = Gtk.Image.new_from_pixbuf(pixbuf)
            except Exception:
                logo = None

        if logo is None:
            logo = Gtk.Label(label="DM")
            logo.get_style_context().add_class("logo-dm")

        logo.set_valign(Gtk.Align.CENTER)
        banner.pack_start(logo, False, False, 0)

        # ---------- 2) खड़ी रेखा ----------
        line = Gtk.Box()
        line.get_style_context().add_class("vline")
        line.set_size_request(2, 70)
        line.set_valign(Gtk.Align.CENTER)
        banner.pack_start(line, False, False, 0)

        # ---------- 3) बड़ा शीर्षक ----------
        title_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        title_box.set_valign(Gtk.Align.CENTER)

        logo_row = Gtk.Box(spacing=10)
        dm_label = Gtk.Label(label="DM")
        dm_label.get_style_context().add_class("logo-dm")
        rest_label = Gtk.Label(label="Office Translator")
        rest_label.get_style_context().add_class("logo-rest")
        logo_row.pack_start(dm_label, False, False, 0)
        logo_row.pack_start(rest_label, False, False, 0)

        subtitle = Gtk.Label(label="Smart Translation for Smart Governance")
        subtitle.set_xalign(0)
        subtitle.get_style_context().add_class("banner-sub")

        title_box.pack_start(logo_row, False, False, 0)
        title_box.pack_start(subtitle, False, False, 0)
        banner.pack_start(title_box, True, True, 0)

        # ---------- 4) नाम + संस्करण ----------
        who = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        who.set_valign(Gtk.Align.END)   # v3.8.25 — नाम नीचे की ओर
        name = Gtk.Label(label=USER_DISPLAY_NAME or " ")
        name.set_xalign(0)
        name.get_style_context().add_class("banner-name")

        version = Gtk.Label()
        version.set_xalign(0)
        version.set_markup(
            f"<span size='small' color='#cfe0ff'>Version : {APP_VERSION}"
            f" | {datetime.date.today().strftime('%d-%m-%Y')}</span>"
        )
        who.pack_start(name, False, False, 0)
        who.pack_start(version, False, False, 0)

        # ---------- 5) दाईं ओर: ऊपर विंडो बटन, नीचे गोल बटन ----------
        right_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        right_col.set_valign(Gtk.Align.CENTER)

        win_row = Gtk.Box(spacing=4)
        win_row.pack_end(self.win_button("✕", self.on_close), False, False, 0)
        win_row.pack_end(self.win_button("❐", self.on_maximise), False, False, 0)
        win_row.pack_end(self.win_button("—", self.on_minimise), False, False, 0)
        right_col.pack_start(win_row, False, False, 0)

        circles = Gtk.Box(spacing=2)
        circles.set_halign(Gtk.Align.END)
        # v3.8.82 — तीनों बटन बराबर चौड़ाई के, इसलिए नामों के बीच की दूरी भी बराबर
        circles.set_homogeneous(True)
        circles.pack_start(
            self.glossy_button(
                "?", self.t("btn_help"), self.on_help,
                "grad-glossy", image_name="feedback",
            ), False, False, 0
        )
        circles.pack_start(
            self.glossy_button("ℹ", self.t("btn_about"), self.on_about,
                               "grad-glossy-green", image_name="about"), False, False, 0
        )
        circles.pack_start(
            self.glossy_button("Aअ", self.t("btn_language"), self.on_language_popover,
                               "grad-glossy-purple", image_name="language"), False, False, 0
        )
        right_col.pack_start(circles, False, False, 0)

        banner.pack_end(right_col, False, False, 0)
        # v3.8.24 — नाम बटनों के ठीक बाईं ओर (केंद्र में नहीं)
        banner.pack_end(who, False, False, 0)

        # ---------- 6) तिरंगा कर्व ----------
        curve = TricolourCurve()
        curve.set_valign(Gtk.Align.END)
        banner.pack_end(curve, False, False, 0)

        wrapper.pack_start(drag_area, False, False, 0)
        return wrapper

    # ---------------- settings popover (भाषा + Online mode) ----------------
    def on_language_popover(self, widget):
        popover = Gtk.Popover.new(widget)
        self._settings_popover = popover

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.set_border_width(12)

        heading = Gtk.Label(label="भाषा / Language")
        heading.set_xalign(0)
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

        # v3.8.68 — "Online Mode (Google)" का दोहरा विकल्प हटाया;
        # मोड अब सिर्फ़ अनुवाद-दिशा की पंक्ति से चुना जाता है।

        box.show_all()
        popover.add(box)
        popover.popup()

    # ---------------- banner helpers ----------------
    def glossy_button(self, glyph, label_text, callback, css_class="grad-glossy",
                      image_name=None):
        """गोल चमकदार बटन, नीचे सफ़ेद नाम; image_name हो तो चित्र लगे।"""
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)

        picture = icon_path(image_name) if image_name else None

        if picture:
            button = Gtk.Button()
            # v3.8.38 — फ़ाइल से बना Gtk.Image अपने-आप नहीं छोटा होता,
            # इसलिए pixbuf को ही मापकर लोड करते हैं।
            try:
                pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(
                    picture, ICON_PIXELS, ICON_PIXELS, True
                )
                image = Gtk.Image.new_from_pixbuf(pixbuf)
            except Exception:
                image = Gtk.Image.new_from_file(picture)
                image.set_pixel_size(ICON_PIXELS)
            button.add(image)
            button.get_style_context().add_class("icon-plain")
        else:
            button = Gtk.Button(label=glyph)
            button.get_style_context().add_class(css_class)

        button.set_tooltip_text(label_text)
        button.connect("clicked", callback)

        box.set_size_request(68, -1)
        box.set_halign(Gtk.Align.CENTER)

        caption = Gtk.Label(label=label_text)
        caption.get_style_context().add_class("glossy-label")
        caption.set_xalign(0.5)
        caption.set_justify(Gtk.Justification.CENTER)
        caption.set_line_wrap(True)
        caption.set_max_width_chars(14)

        box.pack_start(button, False, False, 0)
        box.pack_start(caption, False, False, 0)
        return box

    def win_button(self, glyph, callback):
        button = Gtk.Button(label=glyph)
        button.get_style_context().add_class("winbtn")
        button.set_relief(Gtk.ReliefStyle.NONE)
        button.connect("clicked", callback)
        return button

    def on_banner_press(self, _widget, event):
        """बिना title bar वाली window को खींचकर हिलाने दें।"""
        if event.button == 1:
            try:
                self.begin_move_drag(
                    event.button, int(event.x_root), int(event.y_root), event.time
                )
            except Exception:
                pass
        return False

    def on_window_key_press(self, _widget, event):
        """Ctrl+C / Ctrl+V — पहले TextBox का अपना व्यवहार (v3.8.17)।

        पहले यह handler हर Ctrl+C को पकड़कर परिणाम कॉपी कर देता था,
        इसलिए इनपुट में चुना हुआ पाठ कॉपी नहीं होता था।
        """
        control = bool(event.state & Gdk.ModifierType.CONTROL_MASK)
        if not control:
            return False

        focus = self.get_focus()
        in_text_view = isinstance(focus, Gtk.TextView)

        if event.keyval in (Gdk.KEY_c, Gdk.KEY_C):
            # TextBox में चयन है तो वही कॉपी हो, वरना परिणाम
            if in_text_view and focus.get_buffer().get_has_selection():
                return False
            self.on_copy()
            return True

        if event.keyval in (Gdk.KEY_v, Gdk.KEY_V):
            # TextBox में cursor है तो वहीं पेस्ट हो, वरना पूरा इनपुट बदले
            if in_text_view:
                return False
            self.on_paste()
            return True

        return False

    def on_swap_icon_press(self, _widget, event):
        """⇄ आइकन पर क्लिक → दिशा बदलें (v3.8.19)।"""
        if event.button == 1:
            self.on_swap()
            return True
        return False

    def on_resize_grip_press(self, _widget, event):
        """नीचे-दाएँ कोने से window का आकार बदलें (v3.8.18)।"""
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

    # ---------------- mode bar ----------------
    def build_mode_bar(self):
        bar = Gtk.Box(spacing=14)
        bar.get_style_context().add_class("card")
        bar.set_border_width(8)

        label = Gtk.Label()
        label.set_markup(f"<b>{self.t('mode')}</b>")
        bar.pack_start(label, False, False, 0)

        self.rb_e2h = Gtk.RadioButton.new_with_label_from_widget(
            None, self.t("dir_e2h")
        )
        self.rb_h2e = Gtk.RadioButton.new_with_label_from_widget(
            self.rb_e2h, self.t("dir_h2e")
        )
        self.rb_e2h.set_active(True)
        self.rb_e2h.connect("toggled", self.on_direction_changed)
        self.rb_h2e.connect("toggled", self.on_direction_changed)

        # v3.8.55 — तीन स्पष्ट मोड, एक साथ सिर्फ़ एक चलेगा
        self.rb_mode_online = Gtk.RadioButton.new_with_label_from_widget(
            None, self.t("mode_online")
        )
        self.rb_mode_online.set_tooltip_text(
            "dictionary पूरी तरह skip — पूरा पाठ Google से अनुवाद"
        )
        self.rb_mode_dict_online = Gtk.RadioButton.new_with_label_from_widget(
            self.rb_mode_online, self.t("mode_dict_online")
        )
        self.rb_mode_dict_online.set_tooltip_text(
            "dictionary पहले, जो शब्द न मिलें वे Google से"
        )
        self.rb_mode_dict_offline = Gtk.RadioButton.new_with_label_from_widget(
            self.rb_mode_online, self.t("mode_dict_offline")
        )
        self.rb_mode_dict_offline.set_tooltip_text(
            "dictionary पहले, बाकी offline नियमों से — कोई network नहीं"
        )

        current = self.current_mode_name()
        if current == "online":
            self.rb_mode_online.set_active(True)
        elif current == "dict_online":
            self.rb_mode_dict_online.set_active(True)
        else:
            self.rb_mode_dict_offline.set_active(True)

        for widget in (self.rb_mode_online, self.rb_mode_dict_online, self.rb_mode_dict_offline):
            widget.connect("toggled", self.on_mode_selected)

        # v3.8.66 — स्वतः भाषा पहचान अब "अतिरिक्त विकल्प" में है
        for widget in (self.rb_e2h, self.rb_h2e,
                       self.rb_mode_online, self.rb_mode_dict_online,
                       self.rb_mode_dict_offline):
            bar.pack_start(widget, False, False, 0)

        self.dict_status = Gtk.Label()
        self.dict_status.get_style_context().add_class("chip-ok")
        bar.pack_end(self.dict_status, False, False, 0)

        return bar

    # ---------------- main area ----------------
    def build_main_area(self):
        area = Gtk.Box(spacing=2)
        area.pack_start(self.build_input_panel(), True, True, 0)

        # v3.8.19 — बीच में सिर्फ़ ⇄ आइकन (बटन का ढाँचा नहीं, जगह भी कम)
        swap_area = Gtk.EventBox()
        swap_area.set_visible_window(False)
        swap_area.set_valign(Gtk.Align.CENTER)
        swap_area.set_size_request(26, 26)

        swap_icon = Gtk.Label(label="⇄")
        swap_icon.get_style_context().add_class("swap-icon")
        swap_area.add(swap_icon)

        swap_area.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        swap_area.connect("button-press-event", self.on_swap_icon_press)
        swap_area.set_tooltip_text("Swap / दिशा बदलें")
        area.pack_start(swap_area, False, False, 0)

        area.pack_start(self.build_output_panel(), True, True, 0)
        area.pack_start(self.build_dictionary_panel(), False, False, 0)
        return area

    def build_input_panel(self):
        card = self.card()
        # v3.8.92 — इनपुट और परिणाम दोनों बराबर चौड़ाई के
        card.set_size_request(PANEL_MIN_WIDTH, -1)
        card.set_hexpand(True)

        # v3.8.90 — हेडर का ✖ हटाया; नीचे Clear बटन पहले से है
        card.pack_start(
            self.header_bar(f"⌨ {self.t('input_title')}", "panel-head-blue"),
            False, False, 0,
        )

        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        body.get_style_context().add_class("panel-body")
        body.set_border_width(8)

        scroller = Gtk.ScrolledWindow()
        scroller.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        scroller.set_min_content_height(285)
        self.input_view = Gtk.TextView()
        self.input_view.set_wrap_mode(Gtk.WrapMode.WORD)
        self.input_view.set_left_margin(8)
        self.input_view.set_top_margin(8)
        self.input_view.set_vexpand(True)
        self.input_view.set_hexpand(True)
        # v3.8.77 — Tab दबाने पर पैराग्राफ न बने; कर्सर बटनों पर जाए
        self.input_view.set_accepts_tab(False)
        self.input_view.connect("key-press-event", self.on_input_tab)
        input_buffer = self.input_view.get_buffer()
        self.input_base_tag = input_buffer.create_tag("base", foreground="#172b4d")
        self.input_base_tag.set_priority(input_buffer.get_tag_table().get_size() - 1)
        self.apply_input_base_tag()
        input_buffer.connect("changed", self.on_input_changed)
        # v3.9.5 — टाइप होते ही (preedit सहित) रंग लगे
        input_buffer.connect("insert-text", self.on_input_inserted)
        self.input_view.connect("focus-in-event", self.refresh_placeholder)
        self.input_view.connect("focus-out-event", self.refresh_placeholder)
        scroller.add(self.input_view)

        # v3.8.12 — खाली सफ़ेद जगह पर कहीं भी क्लिक करने पर लिखना शुरू हो
        scroller.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        scroller.connect("button-press-event", self.on_input_area_press)

        # v3.8.0 — खाली बॉक्स में हल्का placeholder दिखे
        overlay = Gtk.Overlay()
        overlay.add(scroller)
        self.input_placeholder = Gtk.Label()
        self.input_placeholder.set_xalign(0)
        self.input_placeholder.set_yalign(0)
        self.input_placeholder.set_margin_start(14)
        self.input_placeholder.set_margin_top(10)
        self.input_placeholder.set_line_wrap(True)
        self.input_placeholder.set_markup(
            f"<span color='#9aa7b8'>{self.t('placeholder')}</span>"
        )
        self.input_placeholder.set_can_focus(False)
        overlay.add_overlay(self.input_placeholder)
        # v3.8.13 — placeholder क्लिक न रोके, क्लिक नीचे text view तक जाए
        try:
            overlay.set_overlay_pass_through(self.input_placeholder, True)
        except Exception:
            pass

        # पूरे सफ़ेद हिस्से पर क्लिक पकड़ें (placeholder के ऊपर भी)
        overlay.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        overlay.connect("button-press-event", self.on_input_area_press)
        body.pack_start(overlay, True, True, 0)

        self.input_counter = Gtk.Label()
        self.input_counter.set_xalign(1)
        self.input_counter.get_style_context().add_class("hint")
        body.pack_start(self.input_counter, False, False, 0)

        row = Gtk.Box(spacing=8)
        # v3.8.7 — "अनुवाद करें" बटन हटा दिया; टाइप करते ही अनुवाद अपने आप होता है।
        self.btn_paste = self.button(self.t("paste"), self.on_paste, "soft")
        self.btn_clear = self.button(self.t("clear"), self.on_clear, "soft")
        row.pack_start(self.btn_paste, True, True, 0)
        row.pack_start(self.btn_clear, True, True, 0)
        body.pack_start(row, False, False, 0)

        card.pack_start(body, True, True, 0)
        self.update_input_counter()
        return card

    def build_output_panel(self):
        card = self.card()
        # v3.8.92 — इनपुट और परिणाम दोनों बराबर चौड़ाई के
        card.set_size_request(PANEL_MIN_WIDTH, -1)
        card.set_hexpand(True)

        # v3.8.90 — हेडर का ⧉ हटाया; नीचे Copy बटन पहले से है
        card.pack_start(
            self.header_bar(f"📋 {self.t('output_title')}", "panel-head-green"),
            False, False, 0,
        )

        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        body.get_style_context().add_class("panel-body")
        body.set_border_width(8)

        scroller = Gtk.ScrolledWindow()
        scroller.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        scroller.set_min_content_height(285)
        self.output_view = Gtk.TextView()
        self.output_view.set_wrap_mode(Gtk.WrapMode.WORD)
        self.output_view.set_left_margin(8)
        self.output_view.set_top_margin(8)
        self.output_view.set_editable(False)
        # v3.8.77 — Tab से कर्सर बटनों पर
        self.output_view.connect("key-press-event", self.on_output_tab)

        # v3.9.3 — पहले base रंग (गहरा), फिर लाल — बाद वाला tag ऊपर रहता है
        buffer = self.output_view.get_buffer()
        self.output_base_tag = buffer.create_tag("base", foreground="#172b4d")

        # v3.8.7 — dictionary में न मिलने वाले शब्द लाल दिखें
        self.unknown_tag = buffer.create_tag("unknown", foreground="#d00000",
                                             weight=700)
        scroller.add(self.output_view)
        body.pack_start(scroller, True, True, 0)

        self.output_counter = Gtk.Label()
        self.output_counter.set_xalign(1)
        self.output_counter.get_style_context().add_class("hint")
        body.pack_start(self.output_counter, False, False, 0)

        row = Gtk.Box(spacing=8)
        self.btn_copy = self.button(self.t("copy"), self.on_copy, "grad-blue")
        self.btn_print = self.button(self.t("print"), self.on_print, "grad-purple")
        self.btn_save = self.button(self.t("save"), self.on_save, "grad-green")
        row.pack_start(self.btn_copy, True, True, 0)
        row.pack_start(self.btn_print, True, True, 0)
        row.pack_start(self.btn_save, True, True, 0)
        body.pack_start(row, False, False, 0)

        card.pack_start(body, True, True, 0)
        self.update_output_counter()
        return card

    def build_dictionary_panel(self):
        card = self.card()
        card.set_size_request(300, -1)

        card.pack_start(
            self.header_bar(f"📖 {self.t('dict_title')}"), False, False, 0
        )

        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        body.set_border_width(10)

        body.pack_start(
            self.button(self.t("btn_new"), self.on_open_manager_new, "soft"),
            False, False, 0,
        )
        body.pack_start(
            self.button(self.t("btn_bulk_main"), self.on_open_manager_bulk, "soft"),
            False, False, 0,
        )
        body.pack_start(
            self.button(self.t("btn_edit"), self.on_open_manager_update, "soft"),
            False, False, 0,
        )

        # v3.8.95 — तीन पंक्तियाँ: अंग्रेज़ी-हिन्दी, हिन्दी-अंग्रेज़ी, कुल
        counts = Gtk.Grid()
        counts.set_column_spacing(6)
        counts.set_row_spacing(4)

        self.side_e2h = Gtk.Label()
        self.side_h2e = Gtk.Label()
        self.side_total = Gtk.Label()
        self.side_status = self.side_total  # पुराना नाम भी काम करता रहे

        rows = (
            (self.t("dict_e2h"), self.side_e2h, False),
            (self.t("dict_h2e"), self.side_h2e, False),
            (self.t("entries"), self.side_total, True),   # v3.8.96 — कुल पंक्ति मोटी
        )

        for row_index, (text, value_label, bold) in enumerate(rows):
            name_label = Gtk.Label()
            name_label.set_xalign(0)
            name_label.set_line_wrap(True)
            name_label.set_hexpand(True)
            name_label.get_style_context().add_class("hint")
            if bold:
                name_label.set_markup(f"<b>{text}</b>")
            else:
                name_label.set_text(text)
            counts.attach(name_label, 0, row_index, 1, 1)

            value_label.set_xalign(1)
            value_label.set_use_markup(True)
            value_label.get_style_context().add_class("hint")
            if bold:
                value_label.get_style_context().add_class("total-strong")
            counts.attach(value_label, 1, row_index, 1, 1)

        body.pack_start(counts, False, False, 0)

        card.pack_start(body, False, False, 0)
        return card

    def open_manager(self, mode="new"):
        """Dictionary Manager खोलें — पहले से खुला हो तो वही window सामने लाएँ।"""
        # v3.8.61 — बार-बार नई window न खुले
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

                self.set_status(
                    "Dictionary Manager पहले से खुला है — वही window सामने लाई गई"
                )
                return existing
            except Exception:
                # पुरानी window ठीक नहीं है — सूची से हटाकर नई बनाएँ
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

            # v3.8.7 — show_all() के बाद स्थिति फिर लगाएँ, वरना
            # "नया शब्द जोड़ें" मोड में भी खोज box दिख जाता है।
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
        """v3.10.7 — सीधे "एक साथ कई शब्द" डायलॉग; Manager खिड़की नहीं खुलती।"""
        try:
            manager = sdm.DictionaryApp()
        except Exception as exc:  # noqa: BLE001
            self.set_status(f"डायलॉग नहीं खुल सका: {exc}")
            return

        def show_bulk_dialog():
            try:
                manager.panel.on_bulk_add(None)
            except Exception:
                pass
            finally:
                try:
                    manager.destroy()
                except Exception:
                    pass
            return False

        GLib.idle_add(show_bulk_dialog)

    def on_open_manager_update(self, *_args):
        self.open_manager("update")

    def bottom_header(self, text):
        """नीचे के तीन बक्सों के ऊपर गहरी नीली पट्टी।"""
        bar = Gtk.Box(spacing=6)
        bar.get_style_context().add_class("bottom-head")
        label = Gtk.Label()
        label.set_markup(f"<span weight='bold' color='#ffffff'>{text}</span>")
        label.set_xalign(0)
        bar.pack_start(label, True, True, 0)
        return bar

    def build_feature_strip(self):
        strip = Gtk.Box(spacing=8, homogeneous=True)

        features = (
            ("📖", self.t("feat1"), self.t("feat1s")),
            ("🏛", self.t("feat2"), self.t("feat2s")),
            ("💼", self.t("feat3"), self.t("feat3s")),
            ("👥", self.t("feat4"), self.t("feat4s")),
            ("📍", self.t("feat5"), self.t("feat5s")),
        )

        for index, (icon, title, sub) in enumerate(features, start=1):
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
            box.get_style_context().add_class(f"feature-{index}")
            head = Gtk.Label()
            head.set_markup(f"<span size='large'>{icon}</span>  <b>{title}</b>")
            head.set_xalign(0)
            head.get_style_context().add_class("feature-label")
            tail = Gtk.Label(label=sub)
            tail.set_xalign(0)
            tail.get_style_context().add_class("feature-sub")
            box.pack_start(head, False, False, 0)
            box.pack_start(tail, False, False, 0)
            strip.pack_start(box, True, True, 0)

        return strip

    # ---------------- bottom row ----------------
    def build_bottom_row(self):
        row = Gtk.Box(spacing=8)
        # v3.8.67 — तीनों बॉक्स बराबर चौड़ाई के
        row.set_homogeneous(True)

        # ---- त्वरित सुझाव ----
        tips = self.card()
        tips.pack_start(self.bottom_header(self.t("tips_title")), False, False, 0)
        tips_body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        tips_body.set_border_width(8)
        for tip in (self.t("tip1"), self.t("tip2"), self.t("tip3")):
            line = Gtk.Label(label=f"✔  {tip}")
            line.set_xalign(0)
            line.get_style_context().add_class("hint")
            tips_body.pack_start(line, False, False, 0)
        tips.pack_start(tips_body, False, False, 0)
        row.pack_start(tips, True, True, 0)

        # ---- अतिरिक्त विकल्प ----
        options = self.card()
        options.pack_start(self.bottom_header(self.t("options_title")), False, False, 0)
        options_body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        options_body.set_border_width(8)

        # v3.8.66 — स्वतः भाषा पहचान यहाँ (दिशा की पंक्ति से हटाकर)
        self.rb_auto = Gtk.CheckButton(label=self.t("auto_detect"))
        self.rb_auto.set_tooltip_text(
            "हिन्दी लिखें/पेस्ट करें तो Hindi → English, अंग्रेज़ी लिखें तो English → Hindi"
        )
        self.rb_auto.set_active(not os.path.exists(AUTO_DETECT_OFF_MARKER))
        self.rb_auto.connect("toggled", self.on_auto_detect_toggled)

        self.opt_cap = Gtk.CheckButton(label=self.t("opt_cap"))
        self.opt_cap.set_active(
            text_options.capitalise_enabled() if text_options else True
        )
        self.opt_cap.connect("toggled", self.on_options_toggled)

        self.opt_space = Gtk.CheckButton(label=self.t("opt_space"))
        self.opt_space.set_active(
            text_options.spaces_enabled() if text_options else True
        )
        self.opt_space.connect("toggled", self.on_options_toggled)

        for widget in (self.rb_auto, self.opt_cap, self.opt_space):
            # CheckButton में set_xalign नहीं होता (v3.4.2)
            widget.set_halign(Gtk.Align.START)
            options_body.pack_start(widget, False, False, 0)

        options.pack_start(options_body, False, False, 0)
        row.pack_start(options, True, True, 0)

        # ---- उचित उपयोग ----
        usage = self.card()
        usage.pack_start(self.bottom_header(self.t("usage_title")), False, False, 0)
        usage_body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        usage_body.set_border_width(8)
        usage_text = Gtk.Label()
        usage_text.set_xalign(0)
        usage_text.set_line_wrap(True)
        usage_text.get_style_context().add_class("hint")
        usage_text.set_markup(self.t("usage_text"))
        usage_body.pack_start(usage_text, False, False, 0)
        usage.pack_start(usage_body, False, False, 0)
        row.pack_start(usage, True, True, 0)

        # v3.8.0 — "बंद करें" बटन हटा दिया (window बटन ✕ से बंद होती है)
        return row

    # ---------------- footer ----------------
    def build_footer(self):
        footer = Gtk.Box(spacing=16)
        footer.get_style_context().add_class("footer")

        self.status_label = Gtk.Label()
        self.status_label.set_xalign(0)
        self.status_label.get_style_context().add_class("footer-label")
        self.status_label.set_markup(f"<span>{self.t('ready')}</span>")
        footer.pack_start(self.status_label, True, True, 0)

        court = Gtk.Label(label=OFFICE_NAME or self.t("office_default"))
        court.get_style_context().add_class("footer-label")
        footer.pack_start(court, False, False, 0)

        self.clock_label = Gtk.Label()
        self.clock_label.get_style_context().add_class("footer-label")
        footer.pack_end(self.clock_label, False, False, 0)

        # v3.8.18 — कोने से window छोटी/बड़ी करने का हैंडल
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
    # state
    # ------------------------------------------------------------
    def tick_clock(self):
        now = datetime.datetime.now()
        self.clock_label.set_markup(
            f"<span>📅 {now.strftime('%d-%m-%Y')}  🕒 {now.strftime('%H:%M')}</span>"
        )
        return True

    def set_status(self, text):
        safe = GLib.markup_escape_text(str(text or ""))
        self.status_label.set_markup(f"<span>● {safe}</span>")

    def current_mode_name(self):
        """v3.8.55 — अभी कौन सा मोड चल रहा है (online / dict_online / dict_offline)।"""
        if os.path.exists(ONLINE_MARKER):
            return "online"
        if os.path.exists(DICT_ONLINE_MARKER):
            return "dict_online"
        return "dict_offline"

    def mode_summary(self):
        """footer में दिखने वाली एक पंक्ति।"""
        mode = self.current_mode_name()
        if mode == "online":
            return "मोड: ऑनलाइन (Google)"
        if mode == "dict_online":
            return "मोड: डिस्कनरी + ऑनलाइन"
        return "मोड: डिस्कनरी + ऑफलाइन"

    def write_mode(self, mode):
        """तीनों में से एक मोड सेट करें — बाकी markers हटा दें।"""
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

        # Google Input Tools का पुराना opt-in हटा दें (अब मोड से तय होता है)
        legacy = os.path.join(USER_DATA_DIR, "online_transliteration")
        if mode != "dict_online" and os.path.exists(legacy):
            try:
                os.remove(legacy)
            except OSError:
                pass

        return True

    def on_mode_selected(self, widget):
        """रेडियो बटन से मोड चुना गया।"""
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
        self.set_status("✔ " + self.mode_summary())
        self.retranslate_now()

    def refresh_online_state(self):
        """तीनों रेडियो और footer को मौजूदा स्थिति से मिलाएँ।"""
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
            self.online_label.set_markup(f"<span>{self.mode_summary()}</span>")

        if getattr(self, "dict_status", None) is not None:
            if mode == "dict_offline":
                self.dict_status.set_markup(self.t("chip_ready"))
                self.dict_status.get_style_context().remove_class("chip-warn")
                self.dict_status.get_style_context().add_class("chip-ok")
            else:
                self.dict_status.set_markup(self.t("chip_online"))
                self.dict_status.get_style_context().remove_class("chip-ok")
                self.dict_status.get_style_context().add_class("chip-warn")

    def _deferred_startup(self):
        """window दिखने के बाद भारी काम।"""
        try:
            self.reload_dictionary()
            self.refresh_placeholder()
            # v3.9.0 — हर 2 सेकंड dictionary फ़ाइलें जाँचें
            if not getattr(self, "_dict_watch_source", None):
                self._dict_watch_source = GLib.timeout_add_seconds(
                    5, self.watch_dictionary_files
                )
        except Exception:
            pass
        return False

    def dictionary_signature(self):
        """v3.9.0 — दोनों dictionary फ़ाइलों की mtime+size।"""
        parts = []
        paths = [os.path.join(DICT_DIR, name) for name in (sdm.E2H_FILENAME, sdm.H2E_FILENAME)]

        # v3.10.0 — हटाए गए शब्दों की फ़ाइल भी देखें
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
        """Manager में बदलाव होते ही पैनल के आँकड़े अपने आप ताज़ा करें।"""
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

        total = len(self.dict_entries["E2H"]) + len(self.dict_entries["H2E"])
        e2h_count = len(self.dict_entries["E2H"])
        h2e_count = len(self.dict_entries["H2E"])

        self._dict_signature = self.dictionary_signature()

        self.side_e2h.set_markup(f"<b>{e2h_count}</b>")
        self.side_h2e.set_markup(f"<b>{h2e_count}</b>")
        self.side_total.set_markup(f"<b>{total}</b>")

    def auto_detect_enabled(self):
        return not os.path.exists(AUTO_DETECT_OFF_MARKER)

    def on_auto_detect_toggled(self, widget):
        enabled = widget.get_active()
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

        self.set_status(
            "✔ स्वतः भाषा पहचान चालू" if enabled else "स्वतः भाषा पहचान बंद"
        )

    def detect_input_language(self, text):
        """v3.8.63 — देवनागरी या लैटिन, कौन अधिक है।"""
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
        """इनपुट की भाषा से दिशा तय करें (अगर बदलनी हो)।"""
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
        """v3.8.54 — मोड बदलते ही मौजूदा पाठ का अनुवाद फिर से करें।"""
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
            "दिशा: " + ("Hindi → English" if self.direction == "H2E" else "English → Hindi")
        )

    def on_input_inserted(self, *_args):
        """अक्षर जुड़ते ही रंग लगाएँ (idle में, ताकि buffer तैयार हो)।"""
        GLib.idle_add(self.apply_input_base_tag)
        return False

    def apply_input_base_tag(self):
        """v3.9.3 — इनपुट के पूरे पाठ पर गहरा रंग (डार्क थीम में सफ़ेद-पर-सफ़ेद न हो)।"""
        try:
            buffer = self.input_view.get_buffer()
            tag = buffer.get_tag_table().lookup("base")
            if tag is None:
                tag = buffer.create_tag("base", foreground="#172b4d")
            self.input_base_tag = tag
            buffer.apply_tag(tag, buffer.get_start_iter(), buffer.get_end_iter())
        except Exception:
            pass

    def on_input_changed(self, _buffer):
        self.update_input_counter()

        # v3.9.2/3 — पाठ का रंग हर हाल में गहरा रहे
        self.apply_input_base_tag()

        # v3.8.63 — भाषा अपने आप पहचानकर दिशा बदलें
        self.apply_detected_direction(self.get_input_text())

        # v3.8.7 — 400ms रुकने पर अपने आप अनुवाद
        if getattr(self, "_auto_source", None):
            try:
                GLib.source_remove(self._auto_source)
            except Exception:
                pass
        self._auto_source = GLib.timeout_add(400, self.auto_translate)

    def auto_translate(self):
        self._auto_source = None
        if self.get_input_text().strip():
            self.on_translate()
        return False

    def on_input_tab(self, _widget, event):
        """v3.8.77 — इनपुट में Tab दबाने पर कर्सर बटनों पर जाए, पैराग्राफ न बने।"""
        if event.keyval not in (Gdk.KEY_Tab, Gdk.KEY_ISO_Left_Tab):
            return False

        # Shift+Tab — GTK अपने आप पीछे ले जाए
        if event.state & Gdk.ModifierType.SHIFT_MASK:
            return False

        target = getattr(self, "btn_paste", None)
        if target is not None:
            target.grab_focus()
            return True
        return False

    def on_output_tab(self, _widget, event):
        """v3.8.77 — परिणाम में Tab दबाने पर कर्सर Copy बटन पर जाए।"""
        if event.keyval not in (Gdk.KEY_Tab, Gdk.KEY_ISO_Left_Tab):
            return False
        if event.state & Gdk.ModifierType.SHIFT_MASK:
            return False

        target = getattr(self, "btn_copy", None)
        if target is not None:
            target.grab_focus()
            return True
        return False

    def on_input_area_press(self, _widget, event):
        """सफ़ेद बॉक्स में कहीं भी क्लिक → वहीं cursor, सीधे लिखना शुरू (v3.8.13)।"""
        self.input_view.grab_focus()
        buffer = self.input_view.get_buffer()

        try:
            x, y = self.input_view.window_to_buffer_coords(
                Gtk.TextWindowType.WIDGET, int(event.x), int(event.y)
            )
            location = self.input_view.get_iter_at_location(x, y)
            if isinstance(location, tuple):
                found, text_iter = location
            else:
                found, text_iter = False, None

            if found and text_iter is not None:
                buffer.place_cursor(text_iter)
                return False
        except Exception:
            pass

        buffer.place_cursor(buffer.get_end_iter())
        return False

    def refresh_placeholder(self, *_args):
        self.apply_input_base_tag()
        """खोज/खाली होने पर placeholder दिखाएँ, टाइप करते ही छिपा दें।"""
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
        self.input_counter.set_markup(f"<span size='small'>{length} / {MAX_CHARS}</span>")
        self.refresh_placeholder()

    def update_output_counter(self):
        buffer = self.output_view.get_buffer()
        length = buffer.get_char_count()
        self.output_counter.set_markup(f"<span size='small'>{length} / {MAX_CHARS}</span>")

    def get_input_text(self):
        buffer = self.input_view.get_buffer()
        return buffer.get_text(buffer.get_start_iter(), buffer.get_end_iter(), True)

    def find_unknown_spans(self, text, unknown_words):
        """v3.8.72 — लाल करने वाले शब्दों की जगह (start, end)।

        शुद्ध गणना — इसलिए बिना display के भी जाँची जा सकती है।
        """
        if not text or not unknown_words:
            return []

        lowered = {
            word.strip().lower() for word in unknown_words if word and word.strip()
        }
        if not lowered:
            return []

        # v3.11.2 — "Khushi-Khushi" जैसे जुड़े रूपों में भी लाल रंग लगे
        alternatives = "|".join(
            re.escape(word) for word in sorted(lowered, key=len, reverse=True)
        )
        pattern = re.compile(
            r"(?<![\w\u0900-\u097F])(" + alternatives + r")(?![\w\u0900-\u097F])",
            re.IGNORECASE,
        )

        return [(match.start(), match.end()) for match in pattern.finditer(text)]

    def set_output_text(self, text, unknown_words=None):
        """आउटपुट लिखें; dictionary में न मिले शब्द लाल रंग में (v3.8.9)।"""
        buffer = self.output_view.get_buffer()
        buffer.set_text(text or "")

        # v3.9.3 — पूरे पाठ पर गहरा रंग, वरना डार्क थीम में सफ़ेद-पर-सफ़ेद हो जाता है
        base = buffer.get_tag_table().lookup("base")
        if base is None:
            base = buffer.create_tag("base", foreground="#172b4d")
        self.output_base_tag = base
        try:
            buffer.apply_tag(base, buffer.get_start_iter(), buffer.get_end_iter())
        except Exception:
            pass

        spans = self.find_unknown_spans(text or "", unknown_words)

        if spans:
            # tag हर बार इसी buffer से लें — भाषा बदलने पर buffer नया बनता है
            tag = buffer.get_tag_table().lookup("unknown")
            if tag is None:
                tag = buffer.create_tag("unknown", foreground="#d00000", weight=700)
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

    def on_translate(self, *_args):
        """अनुवाद background thread में — टाइपिंग नहीं अटकती (v3.8.26)।"""
        text = self.get_input_text().strip()

        # v3.8.66 — अतिरिक्त स्पेस हटाएँ चालू हो तो इनपुट भी साफ़ करें
        if text and self.opt_space.get_active():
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

        self.set_status("… अनुवाद हो रहा है")
        threading.Thread(
            target=self._translate_worker,
            args=(text, engine, token),
            daemon=True,
        ).start()

    def _translate_worker(self, text, engine, token):
        """थ्रेड में इंजन चलाएँ (बिना global stdout/list रेस कंडीशन के); परिणाम UI थ्रेड को दें।"""
        try:
            if hasattr(engine, "translate_with_meta"):
                result, unknown = engine.translate_with_meta(text)
            else:
                result = engine.translate(text)
                unknown = list(getattr(engine, "LAST_UNKNOWN_WORDS", []))
            error = None
        except Exception as exc:  # noqa: BLE001
            result, unknown, error = None, [], str(exc)

        GLib.idle_add(self._apply_translation, result, unknown, error, token)

    def _apply_translation(self, result, unknown_words, error, token):
        """UI थ्रेड में परिणाम (पुराने परिणाम छोड़ दें)।"""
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

        if os.path.exists(ONLINE_MARKER):
            unknown_words = []

        self.set_output_text(result, unknown_words)

        if unknown_words:
            self.set_status(
                f"✔ अनुवाद तैयार — {len(unknown_words)} शब्द dictionary में नहीं हैं (लाल): "
                + ", ".join(unknown_words[:3])
            )
        else:
            self.set_status("✔ अनुवाद तैयार")

        return False

    def on_options_toggled(self, _widget=None):
        """v3.8.76 — विकल्पों की स्थिति सहेजें, ताकि शॉर्टकट भी वही मानें।"""
        if text_options is None:
            return
        try:
            text_options.set_capitalise(self.opt_cap.get_active())
            text_options.set_spaces(self.opt_space.get_active())
        except OSError:
            return

        # पहले से दिख रहा परिणाम भी नए विकल्पों से बदल जाए
        self.retranslate_now()

    # v3.8.66 — अतिरिक्त विकल्प असल में लागू हों
    SMALL_WORDS = {
        "of", "in", "the", "and", "to", "for", "a", "an", "on", "at", "by",
        "with", "from", "as", "or", "no", "s/o", "w/o", "d/o",
    }

    def clean_spaces(self, text):
        """अतिरिक्त स्पेस हटाएँ — हर पंक्ति में एक ही स्पेस।"""
        lines = []
        for line in text.splitlines():
            line = " ".join(line.split())
            if line or lines:
                lines.append(line)
        while lines and not lines[-1]:
            lines.pop()
        return "\n".join(lines)

    def auto_capitalise(self, text):
        """हर शब्द का पहला अक्षर बड़ा (छोटे जोड़ने वाले शब्द छोड़कर)।"""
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
        """v3.8.76 — वही नियम जो इंजन (शॉर्टकट) में लगते हैं।"""
        if not text:
            return text
        if text_options is None:
            if self.opt_space.get_active():
                text = self.clean_spaces(text)
            if self.opt_cap.get_active():
                text = self.auto_capitalise(text)
            return text

        return text_options.apply_options(
            text,
            capitalise=self.opt_cap.get_active(),
            spaces=self.opt_space.get_active(),
            # v3.12.2 — अक्षर-आकार का फ़ैसला इंजन कर चुका; यहाँ दोबारा न गिराएँ
            lower_when_off=False,
        )

    def on_copy(self, *_args):
        buffer = self.output_view.get_buffer()
        text = buffer.get_text(buffer.get_start_iter(), buffer.get_end_iter(), True)
        if not text.strip():
            self.set_status("कॉपी करने के लिए कुछ नहीं")
            return
        clipboard = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        clipboard.set_text(text, -1)
        clipboard.store()
        self.set_status("✔ परिणाम clipboard में कॉपी हो गया")

    def on_paste(self, *_args):
        """पेस्ट से पहले इनपुट और परिणाम अपने आप साफ़ (v3.8.10)।"""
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
        self.set_status("✔ clipboard से आ गया")

    def on_clear(self, *_args):
        self.input_view.get_buffer().set_text("")
        self.set_output_text("")
        self.set_status("साफ़ कर दिया")

    def on_swap(self, *_args):
        input_text = self.get_input_text()
        buffer = self.output_view.get_buffer()
        output_text = buffer.get_text(buffer.get_start_iter(), buffer.get_end_iter(), True)

        if self.direction == "H2E":
            self.rb_e2h.set_active(True)
        else:
            self.rb_h2e.set_active(True)

        if output_text.strip():
            self.input_view.get_buffer().set_text(output_text)
        else:
            self.input_view.get_buffer().set_text(input_text)

        self.set_output_text("")
        self.set_status("दिशा बदल दी गई")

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

        def begin_print(operation_, context):
            layout = context.create_pango_layout()
            layout.set_font_description(Pango.FontDescription("Sans 11"))
            layout.set_width(int(context.get_width() * Pango.SCALE))
            layout.set_wrap(Pango.WrapMode.WORD_CHAR)
            layout.set_text(text, -1)

            page_height = context.get_height()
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
            y = 0.0
            for idx in range(start_line, end_line):
                line = layout.get_line_readonly(idx)
                _, logical = line.get_extents()
                baseline = (logical.height / Pango.SCALE) * 0.8
                cr.move_to(0, y + baseline)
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
                self.set_status(f"✔ सहेजा गया: {os.path.basename(path)}")
            except OSError as exc:
                self.set_status(f"सहेजा नहीं जा सका: {exc}")

        chooser.destroy()

    # ---------------- dictionary side panel ----------------
    # (v3.5.0 — शब्द विवरण का फ़ॉर्म हटा दिया; सारा काम Manager window में)

    # ---------------- dialogs ----------------
    def simple_dialog(self, title, body):
        dialog = Gtk.MessageDialog(
            transient_for=self, modal=True,
            message_type=Gtk.MessageType.INFO,
            buttons=Gtk.ButtonsType.OK, text=title,
        )
        dialog.format_secondary_text(body)
        dialog.run()
        dialog.destroy()

    def rebuild_ui(self):
        """भाषा बदलने पर पूरी UI दोबारा बनाएँ (लिखा हुआ पाठ सुरक्षित)।"""
        input_text = self.get_input_text()
        buffer = self.output_view.get_buffer()
        output_text = buffer.get_text(
            buffer.get_start_iter(), buffer.get_end_iter(), True
        )

        self.remove(self.outer)
        self.build_ui()
        self.show_all()

        self.input_view.get_buffer().set_text(input_text)
        self.set_output_text(output_text)
        self.refresh_online_state()

    def on_language_selected(self, widget, code):
        """चुनते ही भाषा बदल जाए।"""
        if not widget.get_active() or code == self.lang:
            return

        popover = getattr(self, "_settings_popover", None)
        if popover is not None:
            popover.popdown()

        if not save_language(code):
            self.set_status("भाषा सहेजी नहीं जा सकी")
            return

        self.lang = code
        GLib.idle_add(self.apply_language_change, code)

    def apply_language_change(self, code):
        """UI दोबारा बनाएँ — idle में, ताकि popover बंद होने के बाद हो।"""
        try:
            self.rebuild_ui()
            self.set_status(
                "✔ भाषा हिन्दी में बदल दी गई" if code == "hi"
                else "✔ Language changed to English"
            )
        except Exception as exc:  # noqa: BLE001
            self.set_status(f"भाषा बदलने में समस्या: {exc}")
        return False

    def about_text(self):
        """About में दिखने वाली पूरी जानकारी (भाषा के अनुसार)।"""
        if self.lang == "hi":
            return (
                f"DM Office Translator — संस्करण {APP_VERSION}\n"
                + f"{OFFICE_NAME or self.t('office_default')}\n\n"
                "यह उपकरण सरकारी कार्यालयों में हिन्दी ↔ अंग्रेज़ी अनुवाद के लिए बनाया गया है।\n"
                "dictionary पहले देखी जाती है, बचे शब्दों का लिप्यांतरण होता है, और Online mode\n"
                "में पूरा अनुवाद Google/MyMemory से आता है।\n\n"
                "कीबोर्ड शॉर्टकट (किसी भी ऐप में काम करते हैं):\n"
                "  • Alt + Space — English → Hindi\n"
                "  • Alt + H — Hindi → English\n"
                "  • Alt + T — Online mode चालू/बंद\n\n"
                "क्यों उपयोगी हैं:\n"
                "  किसी भी ऐप में पाठ चुनें → शॉर्टकट दबाएँ → अनुवाद वापस clipboard में आ जाता है\n"
                "  → Ctrl+V से वहीं चिपका दें। टाइपिंग रुकनी नहीं पड़ती।\n\n"
                "शॉर्टकट काम न करें तो: dm-office-tools-shortcuts\n\n"
                "फ़ाइलें:\n"
                f"  dictionary : {os.path.join(USER_DATA_DIR, 'dictionary')}\n"
                f"  backups    : {os.path.join(USER_DATA_DIR, 'backups')}\n\n"
                f"GitHub     : {GITHUB_URL}\n"
                f"सुझाव/शिकायत : {GITHUB_ISSUES_URL}"
            )

        return (
            f"DM Office Translator — version {APP_VERSION}\n"
            + f"{OFFICE_NAME or self.t('office_default')}\n\n"
            "This tool is built for Hindi <-> English translation in government offices.\n"
            "The dictionary is checked first, remaining words are transliterated, and in Online\n"
            "mode the whole text is translated through Google/MyMemory.\n\n"
            "Keyboard shortcuts (work in any application):\n"
            "  • Alt + Space — English → Hindi\n"
            "  • Alt + H — Hindi → English\n"
            "  • Alt + T — Online mode on/off\n\n"
            "Why they help:\n"
            "  Select text in any app → press the shortcut → the translation returns to the\n"
            "  clipboard → paste it with Ctrl+V. You never leave what you are typing.\n\n"
            "If the shortcuts stop working: dm-office-tools-shortcuts\n\n"
            "Files:\n"
            f"  dictionary : {os.path.join(USER_DATA_DIR, 'dictionary')}\n"
            f"  backups    : {os.path.join(USER_DATA_DIR, 'backups')}\n\n"
            f"GitHub     : {GITHUB_URL}\n"
            f"Feedback   : {GITHUB_ISSUES_URL}"
        )

    def show_text_window(self, title, body, url=None, url_label=None):
        """पढ़ने योग्य लंबा संदेश — scroll के साथ।"""
        dialog = Gtk.Dialog(title=title, transient_for=self, modal=True)
        dialog.set_default_size(680, 520)
        dialog.add_button("बंद करें / Close", Gtk.ResponseType.CLOSE)

        box = dialog.get_content_area()
        box.set_border_width(12)

        scroller = Gtk.ScrolledWindow()
        scroller.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        scroller.set_border_width(2)

        view = Gtk.TextView()
        view.set_editable(False)
        view.set_cursor_visible(False)
        # v3.8.69 — किनारों से चिपका न रहे, लंबे शब्द भी कटें नहीं
        view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        view.set_left_margin(14)
        view.set_right_margin(14)
        view.set_top_margin(10)
        view.set_bottom_margin(10)
        view.set_pixels_above_lines(2)
        view.set_pixels_below_lines(2)
        view.get_buffer().set_text(body)
        scroller.add(view)
        box.pack_start(scroller, True, True, 0)

        if url:
            open_button = Gtk.Button(label=url_label or url)
            open_button.get_style_context().add_class("grad-blue")
            open_button.connect("clicked", lambda *_: self.open_url(url))
            box.pack_start(open_button, False, False, 6)

        dialog.show_all()
        dialog.run()
        dialog.destroy()

    def open_url(self, url):
        """ब्राउज़र में खोलें।"""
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

    def on_about(self, *_args):
        """About — पूरी जानकारी एक जगह (शॉर्टकट सहित)।"""
        self.show_text_window(
            "DM Office Translator",
            self.about_text(),
            url=GITHUB_URL,
            url_label="GitHub पर खोलें / Open GitHub",
        )

    def on_help(self, *_args):
        """Help — फ़ीडबैक के लिए GitHub Issues खोलें।"""
        self.open_url(GITHUB_ISSUES_URL)
        self.simple_dialog(
            "Feedback / सुझाव-प्रतिक्रिया",
            (
                "फ़ीडबैक, सुझाव या समस्या के लिए GitHub Issues खोल दिया गया है:\n"
                f"{GITHUB_ISSUES_URL}\n\n"
                "वहाँ लिखें कि क्या समस्या आई — हम मिलकर उसका समाधान करेंगे।\n\n"
                "शॉर्टकट की जानकारी के लिए About (जानकारी) देखें।"
            ),
        )


APP_LOCK_FILE = os.path.join(USER_DATA_DIR, "app.lock")
ERROR_LOG = os.path.join(USER_DATA_DIR, "last_error.log")


def raise_existing_window():
    """पहले से खुली window सामने लाएँ (wmctrl/xdotool)।"""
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
    """दूसरी प्रति न खुले — lock फ़ाइल ले लें।

    लौटाता है:
      • file handle — lock मिल गया (पहली प्रति)
      • None        — दूसरी प्रति पहले से चल रही है (BlockingIOError)
      • True        — lock फ़ाइल नहीं बन सकी (permission/FS error), ऐप फिर भी खुलेगा
    """
    import fcntl

    handle = None
    try:
        os.makedirs(USER_DATA_DIR, exist_ok=True)
        handle = io.open(APP_LOCK_FILE, "w")
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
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
    """त्रुटि को log में लिखें और स्क्रीन पर भी दिखाएँ।"""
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

    # v3.8.24 — पहले से खुला है तो नई window न खोलें, वही सामने लाएँ
    lock_handle = acquire_single_instance()
    if lock_handle is None:
        raise_existing_window()
        print("DM Office Translator पहले से खुला है — वही window सामने लाई गई।")
        return

    try:
        app = Dashboard()
        app.connect("destroy", Gtk.main_quit)
        app.show_all()
        app.refresh_placeholder()
        app.refresh_online_state()
        Gtk.main()
    except Exception as exc:  # noqa: BLE001 — कारण दिखाना ज़रूरी है
        log_and_show_error(exc)
        sys.exit(1)


if __name__ == "__main__":
    main()
