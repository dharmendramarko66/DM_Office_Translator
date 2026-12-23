#!/usr/bin/env python3
# =========================================================
# Smart Office Hybrid Translator (SOHT) — English → Hindi
# Version : from soht_version.py (single source of truth)
# Platform : Ubuntu (Wayland + X11)
# Purpose : Court & Government Office Data Entry
#
# Changelog vs 2.0.6:
#   - Google online fallback अब curl + hardcoded IPv4 के बजाय
#     python-requests (सामान्य DNS) से चलता है।
#   - शब्द-दर-शब्द अनुरोध के बजाय एक ही batched request।
#   - SOHT_OFFLINE=1 या ~/.dm_office_tools/offline_mode फ़ाइल
#     से पूरी तरह offline (no-network) मोड।
#   - डिक्शनरी के 5,700+ pattern अब एक ही combined regex में।
#   - फोनेटिक सुधार अब word-boundary पर लागू होते हैं
#     (उप-शब्द अब खराब नहीं होंगे)।
#   - व्यक्तिगत नाम इंजन से हटाकर dictionary फ़ाइलों में।
#   - X11 के लिए xclip/xsel fallback।
#   - सिस्टम dictionary अब base के रूप में मिलती है (नए
#     पैकेज entries पुराने installs पर भी मिलेंगे)।
# =========================================================
import os
import re
import sys

# v3.14.15 — साथी मॉड्यूल हर हाल में मिलें
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    import dict_block
except ImportError:  # pragma: no cover
    dict_block = None

try:
    import text_options
except ImportError:  # pragma: no cover
    text_options = None
import subprocess
import sys

import requests

try:
    import translation_providers
except ImportError:  # सीधे चलाने पर
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import translation_providers

try:
    from soht_version import APP_VERSION
except ImportError:  # direct execution from anywhere
    APP_VERSION = "3.13.4"

# ---------------------------------------------------------
# Paths / configuration
# ---------------------------------------------------------

USER_DATA_DIR = os.path.expanduser("~/.dm_office_tools")
USER_DICT_DIR = os.path.join(USER_DATA_DIR, "dictionary")
SYSTEM_DICT_DIR = os.path.join(
    os.environ.get("SOHT_SYSTEM_DIR", "/usr/share/dm-office-tools"),
    "dictionary",
)

E2H_DICT_FILENAME = "english_to_hindi_dictionary.txt"

GOOGLE_INPUT_TOOLS_URL = "https://inputtools.google.com/request"

# Online request limits — एक batch में कितने characters जाएँ
ONLINE_BATCH_CHAR_LIMIT = 1200
ONLINE_TIMEOUT = (3.0, 6.0)   # v3.14.15 — धीमे कार्यालयी नेटवर्क पर भी मौका

# v3.0.0 — "Online mode" (Alt+T) में पूरा text Google Translate से
# English → Hindi अनुवाद होता है (dictionary skip)।
GOOGLE_TRANSLATE_URL = "https://translate.googleapis.com/translate_a/single"
MAX_ONLINE_REQUESTS = 3

# Regex patterns पहले से प्री-कम्पाइल
hindi_pattern = re.compile(r"[\u0900-\u097F]")
punctuation_pattern = re.compile(r"[,.:;()/-]+")
trailing_punctuation_pattern = re.compile(r"^(.*?)([,.:;()/-]+)$")

DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")


def offline_only_mode():
    """संवेदनशील दस्तावेज़ों के लिए पूर्ण offline मोड।

    सक्रिय करने के दो तरीके:
      1. Environment variable:  SOHT_OFFLINE=1
      2. Marker फ़ाइल बनाएँ:     ~/.dm_office_tools/offline_mode
    """
    value = os.environ.get("SOHT_OFFLINE", "").strip().lower()
    if value in ("1", "true", "yes", "on"):
        return True
    return os.path.isfile(os.path.join(USER_DATA_DIR, "offline_mode"))


# ---------------------------------------------------------
# Clipboard helpers (Wayland पहले, फिर X11 fallback)
# ---------------------------------------------------------

CLIPBOARD_NOTES_SHOWN = False


def dict_online_mode():
    """v3.8.55 — मोड 2: डिस्कनरी + ऑनलाइन (बचे शब्द Google से)।"""
    return os.path.isfile(os.path.join(USER_DATA_DIR, "dict_online_mode"))


def online_transliteration_enabled():
    """v3.8.50 — Google Input Tools अब opt-in है (default: बंद)।

    चालू करना हो तो:
      • environment:  SOHT_ONLINE_TRANSLIT=1
      • marker फ़ाइल:  ~/.dm_office_tools/online_transliteration
    """
    value = os.environ.get("SOHT_ONLINE_TRANSLIT", "").strip().lower()
    if value in ("1", "true", "yes", "on"):
        return True
    return os.path.isfile(os.path.join(USER_DATA_DIR, "online_transliteration"))


def transliteration_mode():
    """Alt+T का "Online mode" — dictionary skip करके पूरा अनुवाद Google से।

    English → Hindi में: dictionary की entries छोड़कर पूरा वाक्य Google
    Translate से हिन्दी में बदला जाता है (नाम/शब्द दोनों अनुवादित)।

    सक्रिय करने के दो तरीके:
      1. Environment variable:  SOHT_TRANSLIT=1
      2. Marker फ़ाइल:           ~/.dm_office_tools/transliteration_mode
         (Alt+T shortcut इसे चालू/बंद करता है — H2E भी यही देखता है)
    """
    value = os.environ.get("SOHT_TRANSLIT", "").strip().lower()
    if value in ("1", "true", "yes", "on"):
        return True
    return os.path.isfile(
        os.path.join(USER_DATA_DIR, "transliteration_mode")
    )


def google_translate_text(text):
    """पूरे text का English → Hindi अनुवाद, कई providers से (v3.1.9)।

    क्रम: Google gtx → Google clients5 → MyMemory।
    सफल होने पर अनुवादित text, वरना None (तब offline fallback चलेगा)।
    """
    try:
        translated, _provider = translation_providers.translate(
            text, "en", "hi", timeout=ONLINE_TIMEOUT
        )
        return translated or None
    except translation_providers.TranslationUnavailable:
        return None
    except Exception:  # noqa: BLE001 — कोई भी अनपेक्षित विफलता
        return None


def read_clipboard():
    """wl-paste → xclip → xsel क्रम में कोशिश करें।"""
    commands = [
        ["wl-paste"],
        ["xclip", "-selection", "clipboard", "-o"],
        ["xsel", "-b", "-o"],
    ]

    for command in commands:
        try:
            result = subprocess.run(
                command, capture_output=True, text=True, timeout=5
            )
        except (FileNotFoundError, subprocess.TimeoutExpired):
            continue

        if result.returncode == 0 and result.stdout:
            return result.stdout

    print("Clipboard could not be read (wl-paste/xclip/xsel नहीं मिला या खाली)।")
    return ""


def write_clipboard(text):
    """wl-copy → xclip → xsel क्रम में कोशिश करें।"""
    attempts = [
        (["wl-copy"], True),
        (["xclip", "-selection", "clipboard"], True),
        (["xsel", "-b", "-i"], True),
    ]

    for command, use_stdin in attempts:
        try:
            if use_stdin:
                subprocess.run(
                    command, input=text, text=True, check=True, timeout=5
                )
            else:
                subprocess.run(command, check=True, timeout=5)
            return True
        except (
            FileNotFoundError,
            subprocess.CalledProcessError,
            subprocess.TimeoutExpired,
        ):
            continue

    print("Clipboard could not be written (wl-copy/xclip/xsel नहीं मिला)।")
    return False


# ---------------------------------------------------------
# 1. Dictionary loading
#
# User dictionary (~/.dm_office_tools/dictionary/...) को
# priority मिलती है; system dictionary
# (/usr/share/dm-office-tools/dictionary/...) base प्रदान करती है
# ताकि नए package releases की entries पुराने installs पर भी
# अपने आप मिल जाएँ।
# ---------------------------------------------------------

def _read_dictionary_file(path):
    entries = {}

    try:
        with open(path, encoding="utf-8-sig") as fh:
            for line in fh:
                line = line.strip()

                if not line or line.startswith("#") or "=" not in line:
                    continue

                eng, hin = line.split("=", 1)
                eng = eng.strip().lower()
                hin = hin.strip()

                # v3.10.1 — खाली अर्थ (key=) = "हटाया हुआ"; इसे भी रखें
                if eng:
                    entries[eng] = hin
    except (OSError, UnicodeDecodeError) as exc:
        print("Dictionary File Error:", exc)

    return entries


def _marker_for(index):
    """Dictionary-protected text के लिए private-use marker।"""
    if index <= 0xF8FF - 0xE000:
        return chr(0xE000 + index)
    return chr(0xF0000 + (index - (0xF8FF - 0xE000 + 1)))


_LOAD_CACHE = {"signature": None, "value": None}

# v3.8.11 — dictionary में न मिले और लिप्यांतरित हुए शब्द यहाँ जमा होते हैं
# (Dashboard इन्हें output में लाल दिखाता है)।
LAST_UNKNOWN_WORDS = []


def _dictionary_signature(dict_dirs):
    """फ़ाइलों के mtime/size से हस्ताक्षर।"""
    parts = []
    for directory in dict_dirs:
        for name in (E2H_DICT_FILENAME, "hindi_to_english_dictionary.txt"):
            path = os.path.join(directory, name)
            try:
                stat = os.stat(path)
                parts.append((path, stat.st_mtime_ns, stat.st_size))
            except OSError:
                parts.append((path, None, None))

    # v3.10.0 — हटाए गए शब्दों की फ़ाइल भी हस्ताक्षर में, वरना पुराना cache चलता रहता है
    if dict_block is not None:
        try:
            stat = os.stat(dict_block.BLOCK_FILE)
            parts.append((dict_block.BLOCK_FILE, stat.st_mtime_ns, stat.st_size))
        except OSError:
            parts.append((getattr(dict_block, "BLOCK_FILE", "blocked"), None, None))

    return tuple(parts)


def load_dictionary(dict_dirs=None):
    """सभी dictionary फ़ाइलें load करके एक combined compiled regex
    और (marker → hindi) mapping लौटाता है।

    पहले 5,700+ अलग-अलग regex patterns बनते थे और हर एक को
    text पर चलाया जाता था; अब एक ही single-pass combined regex
    (longest-match-first alternation) चलता है।
    """
    if dict_dirs is None:
        dict_dirs = [USER_DICT_DIR]
        if os.path.isdir(SYSTEM_DICT_DIR):
            dict_dirs.append(SYSTEM_DICT_DIR)

    # v3.8.2 — बदलाव न हो तो पहले से बना regex ही लौटाएँ।
    signature = _dictionary_signature(dict_dirs)
    if _LOAD_CACHE["signature"] == signature and _LOAD_CACHE["value"] is not None:
        return _LOAD_CACHE["value"]

    entries = {}

    for dict_dir in dict_dirs:
        path = os.path.join(dict_dir, E2H_DICT_FILENAME)
        if not os.path.isfile(path):
            continue

        # पहले आने वाली directory (user) की entries priority रखती हैं।
        for key, value in _read_dictionary_file(path).items():
            entries.setdefault(key, value)

    # v3.9.9 — उपयोगकर्ता ने जिन शब्दों को हटाया है, वे system dictionary से भी न आएँ
    if dict_block is not None:
        for blocked in dict_block.blocked_keys("E2H"):
            entries.pop(blocked.strip().lower(), None)   # v3.13.0 — key lowercase है

    # v3.10.1 — खाली अर्थ वाली (हटाई गई) entries छोड़ दें
    entries = {key: value for key, value in entries.items() if value}

    if not entries:
        _LOAD_CACHE["signature"] = signature
        _LOAD_CACHE["value"] = (None, {}, {})
        return _LOAD_CACHE["value"]

    # Longest keys पहले — ताकि "rajkumar" पर "raj" match न करे।
    keys = sorted(entries, key=len, reverse=True)

    # सारे entries के लिए एक ही pattern:
    #   (?<!\w) entry (?!\w)  — word-boundary semantics,
    #   "." वाली entries (जैसे A.D.M.) के लिए भी सही।
    combined = re.compile(
        r"(?<!\w)(?:" + "|".join(re.escape(k) for k in keys) + r")(?!\w)",
        re.IGNORECASE,
    )

    key_to_marker = {}
    protected = {}

    for index, key in enumerate(keys):
        marker = _marker_for(index)
        key_to_marker[key] = marker
        protected[marker] = entries[key]

    _LOAD_CACHE["signature"] = signature
    _LOAD_CACHE["value"] = (combined, key_to_marker, protected)
    return _LOAD_CACHE["value"]


# ---------------------------------------------------------
# 2. Offline Roman → Devanagari phonetic engine
# ---------------------------------------------------------

# फोनेटिक सुधार — ये भाषाई/वर्तनी नियम हैं, शब्दकोश entries नहीं।
# अब केवल पूरे शब्द (word-boundary) पर लागू होते हैं, ताकि
# उप-शब्द खराब न हों (जैसे नाम "भरत" वाक्य के अंदर बदलना)।
PHONETIC_CORRECTIONS = [
    ("न्यय", "न्य"),
    ("कचहरि", "कचहरी"),
    ("शन्क", "शंक"),
    ("शन्कर", "शंकर"),
    ("पन्क", "पंक"),
    ("पन्कज", "पंकज"),
    ("रज्न", "राजन"),
    ("रजनगर", "राजनगर"),
    ("प्रकश", "प्रकाश"),
    ("रकेश", "राकेश"),
    ("कम्ल", "कमला"),
    ("भरत", "भारत"),
    ("सुनित", "सुनीता"),
    ("क्रिश्न", "कृष्ण"),
    ("क्रिशन", "कृष्ण"),
    ("क्रिशना", "कृष्ण"),
    ("चनद्र", "चंद्र"),
    ("चन्द्र", "चंद्र"),
    ("धरमेनद्र", "धर्मेंद्र"),
    ("धर्मेन्द्र", "धर्मेंद्र"),
    ("मधय", "मध्य"),
    ("अदलत", "अदालत"),
    ("प्रतिक्षलय", "प्रतीक्षालय"),
    ("सरजन", "सृजन"),
]

# NOTE: व्यक्तिगत शब्द/नाम (pawan, ramesh, jabalpur, kamla, ...)
# अब इंजन में hardcoded नहीं हैं — वे dictionary फ़ाइलों में
# entries के रूप में रखे गए हैं, जहाँ user उन्हें बदल भी सकता है।


# v3.13.0 — ये सुधार सिर्फ़ पूरे शब्द पर लागू हों (भरत → भारत, पर भरतपुर नहीं)।
# बाकी सुधार compound के अंदर भी चलते हैं (prakashchandra → प्रकाशचंद्र)।
WHOLE_WORD_CORRECTIONS = {"भरत"}


def _build_correction_patterns():
    # सुधार केवल तब लागू होता है जब match के बाद कोई मात्रा
    # (ि, ी, ु, ...) न आ रही हो — क्योंकि मात्रा अंतिम व्यंजन को
    # अगले syllable से जोड़ देती है। इससे:
    #   - compound शब्द सही रहते हैं (prakashchandra → प्रकाशचंद्र)
    #   - मात्रा-युक्त नाम ख़राब नहीं होते (bharati → भरति, न कि भारति)
    patterns = []
    for source, target in PHONETIC_CORRECTIONS:
        if source in WHOLE_WORD_CORRECTIONS:
            # v3.13.0 — पूरे शब्द पर ही (भरत → भारत, भरतपुर → भरतपुर)
            regex = (
                r"(?<![\u0900-\u097F])"
                + re.escape(source)
                + r"(?![\u0900-\u097F])"
            )
        else:
            # पुराना नियम: मात्रा के ठीक पहले नहीं (compound में भी चले)
            regex = (
                re.escape(source)
                + r"(?![\u0901\u0902\u0903\u093C\u093E-\u094C])"
            )
        patterns.append((re.compile(regex), target))
    return patterns


# ---------------------------------------------------------
# मात्रा-से-शुरू सुधार (v2.0.10)
#
# देवनागरी में कोई शब्द मात्रा (ा ि ी ु ू ृ े ै ॉ ो ौ) से
# शुरू नहीं हो सकता — शब्द के आरम्भ में स्वतंत्र स्वर आता है।
# Google Input Tools कुछ शब्दों का output मात्रा से शुरू कर
# देता है (जैसे Olkar → "ोल्कर"), इसलिए ऐसे output को सही
# स्वतंत्र स्वर में बदल दिया जाता है।
# ---------------------------------------------------------

LEADING_MATRA_TO_VOWEL = {
    "\u093e": "\u0906",  # ा -> आ
    "\u093f": "\u0907",  # ि -> इ
    "\u0940": "\u0908",  # ी -> ई
    "\u0941": "\u0909",  # ु -> उ
    "\u0942": "\u090a",  # ू -> ऊ
    "\u0943": "\u090b",  # ृ -> ऋ
    "\u0944": "\u090c",  # ॄ -> ॠ
    "\u0945": "\u090d",  # ॅ -> ऍ
    "\u0947": "\u090f",  # े -> ए
    "\u0948": "\u0910",  # ै -> ऐ
    "\u0949": "\u0911",  # ॉ -> ऑ
    "\u094b": "\u0913",  # ो -> ओ
    "\u094c": "\u0914",  # ौ -> औ
}


def fix_leading_matra(text):
    """अगर transliteration मात्रा से शुरू हुई हो तो उसे स्वतंत्र
    स्वर में बदल दें (जैसे "ोल्कर" → "ओल्कर")। यह operation
    idempotent है।"""
    if not text:
        return text

    replacement = LEADING_MATRA_TO_VOWEL.get(text[0])

    if replacement:
        return replacement + text[1:]

    return text


# v3.8.42 — अकेले अक्षर + अंक वाले कोड: A10 → ए10, B12 → बी12
LETTER_NAMES = {
    "a": "ए", "b": "बी", "c": "सी", "d": "डी", "e": "ई", "f": "एफ",
    "g": "जी", "h": "एच", "i": "आई", "j": "जे", "k": "के", "l": "एल",
    "m": "एम", "n": "एन", "o": "ओ", "p": "पी", "q": "क्यू", "r": "आर",
    "s": "एस", "t": "टी", "u": "यू", "v": "वी", "w": "डब्ल्यू",
    "x": "एक्स", "y": "वाय", "z": "ज़ेड",
}


def letter_code_to_hindi(token):
    """A10 → ए10 ; B-12 → बी-12 ; अन्यथा None।"""
    import re as _re

    match = _re.fullmatch(r"([A-Za-z])([-/]?)(\d+)", token)
    if not match:
        return None
    letter, sep, digits = match.groups()
    hindi = LETTER_NAMES.get(letter.lower())
    if not hindi:
        return None
    return f"{hindi}{sep}{digits}"


# v3.8.46 — आम नाम/पद के अंत जो अक्सर गलत बनते थे
E2H_SUFFIXES = (
    ("kumar", "कुमार"),
    ("prasad", "प्रसाद"),
    ("rani", "रानी"),
    ("devi", "देवी"),
    ("chand", "चंद"),
    ("nath", "नाथ"),
    ("bai", "बाई"),
    ("lal", "लाल"),
    ("das", "दास"),
    ("as", "ास"),      # Vikas → विकास, Kailas → कैलास
    ("esh", "ेश"),
    ("endra", "ेन्द्र"),
    ("indra", "ीन्द्र"),
)


HINDI_MATRAS_ALL = "ािीुूृेैोौॉॅंँः़्"


def fix_final_a(source, hindi):
    """v3.8.49 — अंग्रेज़ी शब्द "a" पर खत्म हो और हिन्दी व्यंजन पर,
    तो अंत में "ा" जोड़ें (online परिणाम भी सुधरें: Kansa → कंसा)।"""
    if not hindi or not source.lower().endswith("a"):
        return hindi

    # v3.8.71 — "र" पर खत्म होने वाले संयुक्त व्यंजन में अंत का "a" मौन है:
    # Hareeshchandra → हरीशचंद्र (हरीशचंद्रा नहीं), Narendra → नरेन्द्र
    if hindi.endswith("र"):
        return hindi

    last = hindi[-1]

    # v3.15.6 — "ा" सिर्फ़ तब जोड़ें जब अंतिम अक्षर देवनागरी व्यंजन हो।
    # स्वतंत्र स्वर (अ–औ), मात्रा, हलंत, अनुस्वार/चन्द्रबिन्दु या विराम-चिह्न पर
    # कभी नहीं (अधरखुआ, महुआ, कुआ, बुआ सही रहें)।
    is_consonant = ("\u0915" <= last <= "\u0939") or ("\u0958" <= last <= "\u095F")
    if is_consonant:
        return hindi + "ा"
    return hindi


# v3.8.73 — आम नामों के शुरुआती अंश (अंग्रेज़ी में "a" का छोटा/लंबा होना
# स्पष्ट नहीं होता, इसलिए आम नामों का रूप यहाँ तय किया गया है)।
NAME_PREFIXES = [
    ("radhakrishna", "राधाकृष्ण"),
    ("radheshyam", "राधेश्याम"),
    ("rajkumar", "राजकुमार"),
    ("rajendra", "राजेन्द्र"),
    ("rajesh", "राजेश"),
    ("rajiv", "राजीव"),
    # v3.13.5 — "raj" prefix की वजह से Rajeev → राजईव बन रहा था
    ("rajeev", "राजीव"),
    ("rajni", "राजनी"),
    ("rakesh", "राकेश"),
    ("radha", "राधा"),
    ("rahul", "राहुल"),
    ("rajan", "राजन"),
    ("raman", "रमन"),
    ("ramesh", "रमेश"),
    ("ratan", "रतन"),
    ("raghu", "रघु"),
    ("ranjan", "रंजन"),
    ("ravi", "रवि"),
    ("raj", "राज"),
    ("ram", "राम"),
]


def name_prefix_split(key):
    """शब्द का शुरुआती नाम-अंश और बाकी हिस्सा लौटाएँ (सबसे लंबा मेल पहले)।"""
    for prefix, hindi in NAME_PREFIXES:
        if key.startswith(prefix):
            rest = key[len(prefix):]
            # बाकी हिस्सा खाली हो या व्यंजन/स्वर से शुरू हो — दोनों ठीक
            if not rest or not rest[0].isdigit():
                return hindi, rest
    return None, ""


# v3.13.1 — ALL-CAPS होने पर भी ये आम शब्द लिप्यंतरित ही हों
ALL_CAPS_EXCEPTIONS = {
    "IN", "OF", "TO", "BY", "OR", "AS", "AT", "ON", "NO", "IS", "IT",
}


def e2h_offline_transliterate_word(word):
    """Offline Roman Hindi/Urdu → Devanagari phonetic fallback।"""

    key = word.strip().lower()

    if not key:
        return word

    # v3.13.0 — छोटे सब-कैपITAL संक्षेप (FIR, IPC, BNS, WP) जैसे हैं वैसे रहें।
    # dictionary में मौजूद संक्षेप पहले ही अनुवाद हो चुके होते हैं।
    # v3.13.1 — आम अंग्रेज़ी शब्द (IN, OF, TO...) इस नियम से बाहर।
    stripped = word.strip()
    if (
        2 <= len(stripped) <= 4
        and stripped.isalpha()
        and stripped.isupper()
        and stripped not in ALL_CAPS_EXCEPTIONS
    ):
        return stripped

    # v3.8.73 — आम नामों का शुरुआती अंश तय रूप में
    # (Rajkumar → राजकुमार, Rakesh → राकेश, Radhakrishna → राधाकृष्ण)
    prefix_hindi, rest = name_prefix_split(key)
    if prefix_hindi:
        if not rest:
            return prefix_hindi
        # v3.13.5 — बीच का space बना रहे (Rajeev Sharma → राजीव शर्मा)
        lead = rest[: len(rest) - len(rest.lstrip())]
        return prefix_hindi + lead + e2h_offline_transliterate_word(rest.strip())

    # v3.8.46 — प्रत्यय पहले देखें (Vikas → विकास, Rani → रानी)
    for suffix, hindi in E2H_SUFFIXES:
        if not key.endswith(suffix) or len(key) < max(len(suffix), 3):
            continue
        stem = key[: -len(suffix)]
        if not stem:
            return hindi
        if stem.endswith(("a", "e", "i", "o", "u")) and suffix[0] in "aeiou":
            continue
        return e2h_offline_transliterate_word(stem) + hindi

    # v3.8.42 — "-indra/-endra" वाले नाम: Ravindra → रवीन्द्र,
    # Narendra → नरेन्द्र, Devendra → देवेन्द्र।
    # (chandra → चंद्र जैसे शब्द पुराने रास्ते से ही चलें।)
    if key.endswith("ndra") and len(key) > 5:
        stem = key[:-4]
        if stem.endswith("i"):
            return e2h_offline_transliterate_word(stem[:-1]) + "ीन्द्र"
        if stem.endswith("e"):
            return e2h_offline_transliterate_word(stem[:-1]) + "ेन्द्र"

    # Roman consonant phonemes.
    consonants = {
        "chh": "छ", "ch": "च",
        "jh": "झ", "sh": "श",
        # v3.13.0 — डिफ़ॉल्ट ख/ग/फ (ख़/ग़/फ़ सिर्फ़ f/q/z के लिए)
        "kh": "ख", "gh": "ग",
        "th": "थ", "dh": "ध",
        "ph": "फ", "bh": "भ",
        # v3.14.6 — "ng" → ंग (Bajrang → बजरंग, Sangam → संगम); अकेला ङ हिन्दी में कम आता है
        "ng": "ंग", "ny": "न्य",
        "ksh": "क्ष", "tr": "त्र",
        "dr": "द्र", "kr": "क्र",
        "gr": "ग्र", "pr": "प्र",
        "br": "ब्र", "fr": "फ़्र",
        "vr": "व्र",
        "kl": "क्ल", "gl": "ग्ल",
        "pl": "प्ल", "bl": "ब्ल",
        "fl": "फ़्ल",
        "st": "स्ट", "sp": "स्प",
        "sk": "स्क", "sm": "स्म",
        "sn": "स्न", "sw": "स्व",
        "tw": "त्व", "dw": "द्व",
        "kw": "क्व",
        "q": "क़",
        "k": "क", "c": "क", "g": "ग",
        "j": "ज", "t": "त", "d": "द",
        "p": "प", "b": "ब",
        "f": "फ़", "v": "व", "w": "व",
        "m": "म", "n": "न", "l": "ल",
        "r": "र", "s": "स", "h": "ह",
        "y": "य", "z": "ज़", "x": "क्स",
    }

    vowels = {
        "aa": ("आ", "ा"),
        "ai": ("ऐ", "ै"),
        "au": ("औ", "ौ"),
        "ee": ("ई", "ी"),
        "ii": ("ई", "ी"),
        "oo": ("ऊ", "ू"),
        "uu": ("ऊ", "ू"),
        "ei": ("ए", "े"),
        "ou": ("औ", "ौ"),
        "a": ("अ", ""),
        "i": ("इ", "ि"),
        "u": ("उ", "ु"),
        "e": ("ए", "े"),
        "o": ("ओ", "ो"),
    }

    consonant_keys = sorted(consonants, key=len, reverse=True)
    vowel_keys = sorted(vowels, key=len, reverse=True)

    def get_consonant(pos):
        for item in consonant_keys:
            if key.startswith(item, pos):
                return item
        return None

    def get_vowel(pos):
        for item in vowel_keys:
            if key.startswith(item, pos):
                return item
        return None

    # ------------------------------------------------------------
    # First pass: Roman phonetic syllable units.
    # syllable = optional consonant onset + vowel nucleus
    # ------------------------------------------------------------

    syllables = []
    i = 0

    while i < len(key):

        # Preserve non-Roman characters.
        if not ("a" <= key[i] <= "z"):
            syllables.append(("raw", key[i]))
            i += 1
            continue

        onset = ""
        onset_text = ""

        first = get_consonant(i)

        if first:
            onset = first
            onset_text = consonants[first]
            i += len(first)

            # Special Roman-Hindi clusters which are one onset.
            second = get_consonant(i)

            # v3.8.48 — "n" + व्यंजन + स्वर → अनुस्वार (ं):
            # Kansa → कंसा, Sansa → संसा। nd/nt में नहीं (Narendra → नरेन्द्र)।
            if first == "n" and second:
                after_second = i + len(second)
                nxt = key[after_second] if after_second < len(key) else ""
                # v3.8.57 — n + एक व्यंजन + स्वर → अनुस्वार (Sandeep → संदीप),
                # पर n + दो व्यंजन (ndr) में नहीं (Narendra → नरेन्द्र)
                if not nxt or nxt in vowels:
                    syllables.append(("closed", "ं"))
                    continue

            if second:
                candidate = first + second

                # v3.13.0 — "chh"/"ndr"/"ntr" यहाँ कभी नहीं पहुँचते
                # (पहले ही consonants/get_consonant खा जाता है)
                cluster_map = {
                    "sh": "श",
                    "jh": "झ",
                    "kh": "ख",
                    "gh": "ग",
                    "th": "थ",
                    "dh": "ध",
                    "ph": "फ",
                    "bh": "भ",
                    "tr": "त्र",
                    "dr": "द्र",
                    "rg": "र्ग",
                    "mp": "म्प",
                    "mb": "म्ब",
                    "kr": "क्र",
                    "gr": "ग्र",
                    "pr": "प्र",
                    "br": "ब्र",
                    "fr": "फ़्र",
                    "vr": "व्र",
                    "pl": "प्ल",
                    "bl": "ब्ल",
                    "cl": "क्ल",
                    "gl": "ग्ल",
                    "fl": "फ़्ल",
                    "st": "स्ट",
                    "sp": "स्प",
                    "sk": "स्क",
                    "sw": "स्व",
                    "tw": "त्व",
                    "dw": "द्व",
                }

                if candidate in cluster_map:
                    onset = candidate
                    onset_text = cluster_map[candidate]
                    i += len(second)

        vowel = get_vowel(i)

        if vowel:
            independent, matra = vowels[vowel]

            # v3.8.45 — शब्द के अंत में "a" बोला जाता है, इसलिए "ा" लगे:
            # Kamla → कमला, Geeta → गीता, Pooja → पूजा
            # (Raman → रमन, Kamal → कमल जैसे बंद शब्द पहले जैसे ही रहें)
            at_end = i + len(vowel) >= len(key)

            # v3.8.45 — शब्द के अंत का "a" बोला जाता है, इसलिए "ा":
            # Kamla → कमला, Geeta → गीता, Pooja → पूजा।
            # संयुक्त व्यंजन (चन्द्र, कृष्ण) पर नहीं — वहाँ अंत का 'a' मौन है।
            # v3.8.58 — अंत का "a" संयुक्त व्यंजन पर भी "ा" (Jagdamba → जगदम्बा),
            # पर "र" पर नहीं (chandra → चंद्र, Narendra → नरेन्द्र)
            if vowel == "a" and at_end and onset_text and not onset_text.endswith("र"):
                matra = "ा"

            # v3.8.47 — अंत का "i" दीर्घ होता है: Tilsani → तिलसनी,
            # अंत का "u" भी: Guru → गुरू
            if vowel == "i" and at_end:
                matra = "ी"
            if vowel == "u" and at_end:
                matra = "ू"

            syllables.append(("syllable", onset_text, independent, matra))
            i += len(vowel)
            continue

        # No vowel after onset — final/closed consonant unit.
        if onset_text:
            syllables.append(("closed", onset_text))
            continue

        # Standalone vowel.
        if vowel:
            independent, _ = vowels[vowel]
            syllables.append(("vowel", independent))
            i += len(vowel)
            continue

        syllables.append(("raw", key[i]))
        i += 1

    # v3.15.6 — स्वर के बाद शब्द "a" पर खत्म हो तो वह "आ" है
    # (Adharkhua → अधरखुआ, Mahua → महुआ, Kua → कुआ, Bua → बुआ)
    if len(syllables) >= 2:
        last_item = syllables[-1]
        if last_item == ("vowel", "अ"):
            syllables[-1] = ("vowel", "आ")
        elif (
            last_item[0] == "syllable"
            and last_item[1] == ""
            and last_item[2] == "अ"
            and not last_item[3]
        ):
            # बिना व्यंजन वाला अंतिम "a" (Adharkhua → अधरखुआ)
            syllables[-1] = ("syllable", "", "आ", "")

    # ------------------------------------------------------------
    # Second pass: render syllables.
    # ------------------------------------------------------------

    output = []

    for item in syllables:
        if item[0] == "raw":
            output.append(item[1])
        elif item[0] == "vowel":
            output.append(item[1])
        elif item[0] == "closed":
            output.append(item[1])
        else:
            _, onset, independent, matra = item
            if onset:
                output.append(onset + matra if matra else onset)
            else:
                output.append(independent)

    value = "".join(output)

    # Word-boundary phonetic corrections.
    for pattern, target in _build_correction_patterns():
        value = pattern.sub(target, value)

    return fix_leading_matra(value)


# ---------------------------------------------------------
# 3. Online fallback — एक ही batched request
# ---------------------------------------------------------

def google_transliterate_batch(words):
    """Google Input Tools को सभी शब्द एक ही request में भेजें।

    लौटाता है: words के क्रम में transliterated list, या failure
    पर None (तब offline fallback चलेगा)।
    """
    try:
        response = requests.get(
            GOOGLE_INPUT_TOOLS_URL,
            params={"itc": "hi-t-i0-und", "num": 1, "text": " ".join(words)},
            timeout=ONLINE_TIMEOUT,
            headers={"User-Agent": f"SOHT-E2H/{APP_VERSION}"},
        )
        response.raise_for_status()

        data = response.json()

        if not (
            isinstance(data, list)
            and len(data) > 1
            and data[0] == "SUCCESS"
            and isinstance(data[1], list)
            and len(data[1]) > 0
            and isinstance(data[1][0], list)
            and len(data[1][0]) > 1
            and isinstance(data[1][0][1], list)
            and len(data[1][0][1]) > 0
        ):
            return None

        converted = data[1][0][1][0]
        parts = converted.split(" ")

        # Input और output के शब्द गिनती मेल खाने चाहिए, वरना
        # offline fallback सुरक्षित रहेगा।
        if len(parts) != len(words):
            return None

        # हिन्दी अंकों को अंग्रेज़ी अंकों में बदलें; मात्रा-से-शुरू
        # output को स्वतंत्र स्वर में ठीक करें (v2.0.10)।
        return [
            fix_leading_matra(part).translate(DEVANAGARI_DIGITS)
            for part in parts
        ]

    except (
        requests.RequestException,
        ValueError,
        IndexError,
        KeyError,
        TypeError,
    ):
        return None


def _chunk_words(unique_words, char_limit=ONLINE_BATCH_CHAR_LIMIT):
    """शब्दों को एक request में जाने लायक chunks में बाँटें।"""
    chunk = []
    size = 0

    for word in unique_words:
        extra = len(word) + (1 if chunk else 0)

        if chunk and size + extra > char_limit:
            yield chunk
            chunk = []
            size = 0

        chunk.append(word)
        size += extra

    if chunk:
        yield chunk


# ---------------------------------------------------------
# 4. Main translation flow
# ---------------------------------------------------------

INFORMAL_TO_FORMAL = (
    ("तुम्हें", "आपको"),
    ("तुमको", "आपको"),
    ("तुम्हारा", "आपका"),
    ("तुम्हारी", "आपकी"),
    ("तुम्हारे", "आपके"),
    ("तुमसे", "आपसे"),
    ("तुमने", "आपने"),
    ("तुम", "आप"),
)


def formal_register(text):
    """कार्यालयीन शिष्टाचार: तुम → आप (v3.2.0)।"""
    if not text:
        return text

    for informal, formal in INFORMAL_TO_FORMAL:
        text = re.sub(
            rf"(?<![\u0900-\u097F]){informal}(?![\u0900-\u097F])",
            formal,
            text,
        )
    return text


def translate_with_meta(text):
    """थ्रेड-सेफ़ अनुवाद pipeline — (result, unknown_words) लौटाता है (v3.13.3)।"""
    unknown_words = []

    # v3.8.53 — Online mode (Alt+T) का मतलब है "अभी ऑनलाइन अनुवाद चाहिए"।
    # तब ऑफलाइन-ओनली अपने आप बंद हो जाता है, वरना Google कभी नहीं चलता।
    if transliteration_mode() and offline_only_mode():
        marker = os.path.join(USER_DATA_DIR, "offline_mode")
        try:
            if os.path.exists(marker):
                os.remove(marker)
            print(
                "[सूचना] Online mode के लिए ऑफलाइन-ओनली अपने आप बंद किया गया।"
            )
        except OSError:
            print(
                "[सूचना] ऑफलाइन-ओनली बंद नहीं हो सका — पहले "
                "dm-office-tools-mode off चलाएँ।"
            )

    if not text or not text.strip():
        print("Clipboard is empty or contains only whitespace.")
        return None, unknown_words

    # v3.0.0 — "Online mode" (Alt+T): dictionary पूरी तरह skip करके
    # पूरा text Google Translate से English → Hindi बदला जाता है।
    # Network न हो तो offline phonetic transliteration fallback चलता है।
    skip_dictionary = transliteration_mode()

    if skip_dictionary:
        print(
            "[सूचना] Online mode सक्रिय है — dictionary skip, "
            "Google translation (English → Hindi)।"
        )

        if not offline_only_mode():
            translated = google_translate_text(text)

            if translated:
                # v3.11.1 — providers कभी-कभी अंत में " -" या बुलेट जोड़ देते हैं
                translated = translated.strip().strip("-–—•*").strip()
                return formal_register(translated), unknown_words

        print(
            "[सूचना] Google उपलब्ध नहीं — offline phonetic "
            "transliteration fallback चल रहा है।"
        )

    output = text

    # Dictionary pass — एक ही combined regex, single sweep।
    combined, key_to_marker, protected = load_dictionary()

    if combined is not None and not skip_dictionary:
        output = combined.sub(
            lambda match: key_to_marker.get(
                match.group(0).lower(), match.group(0)
            ),
            output,
        )

    tokens = re.split(r"(\s+)", output)
    final_tokens = []

    # जिन tokens को transliteration चाहिए, उनकी (index, word_part)
    # सूची पहले बना लें — ताकि सारे शब्द एक ही batch request में जा सकें।
    pending = []

    for token in tokens:
        if token.isspace() or not token:
            continue

        match = trailing_punctuation_pattern.match(token)
        word_part = match.group(1) if match else token

        if not word_part:
            continue
        if hindi_pattern.search(word_part):
            continue
        # v3.8.42 — एक अक्षर + अंक (A10, B12): सीधे offline लिप्यांतरण
        if re.fullmatch(r"[A-Za-z]\d+", word_part):
            continue      # v3.13.1 — नीचे letter_code_to_hindi() संभालता है
        if any(ch.isdigit() for ch in word_part):
            continue
        if not re.search(r"[a-zA-Z]", word_part):
            continue

        # v3.13.4 — छोटे सब-कैपITAL संक्षेप (FIR, IPC, BNS, WP) ऑनलाइन मोड में भी
        # जैसे हैं वैसे रहें (पहले Google उन्हें "फिर" जैसा बदल देता था)।
        stripped_word = word_part.strip()
        if (
            2 <= len(stripped_word) <= 4
            and stripped_word.isalpha()
            and stripped_word.isupper()
        ):
            continue

        pending.append(word_part)

    # Transliteration cache — एक ही शब्द बार-बार API/इंजन से न गुज़रे।
    transliteration_cache = {}
    unique_pending = []

    for word in pending:
        cache_key = word.strip().lower()
        if cache_key not in transliteration_cache and cache_key not in unique_pending:
            unique_pending.append(cache_key)

    offline = offline_only_mode()
    # v3.8.50 — Google Input Tools अब सिर्फ़ साफ़ अनुमति (opt-in) पर
    online_translit = (
        dict_online_mode() or online_transliteration_enabled()
    ) and not offline
    online_used = False

    if pending and online_translit and not skip_dictionary:
        print("[सूचना] Google Input Tools (opt-in) उपलब्ध है।")
    elif offline:
        print("[सूचना] Offline-only मोड सक्रिय है — network उपयोग नहीं होगा।")
    elif pending:
        print("[सूचना] Offline transliteration — Google Input Tools बंद है।")

    if pending and online_translit and not skip_dictionary:
        requests_made = 0

        for chunk in _chunk_words(unique_pending):
            if requests_made >= MAX_ONLINE_REQUESTS:
                break

            requests_made += 1
            converted = google_transliterate_batch(chunk)

            if converted is None:
                # पहली ही failure पर आगे की requests बेकार हैं —
                # network जान बूझकर छोड़ दें।
                break

            online_used = True

            for source, result in zip(chunk, converted):
                transliteration_cache[source] = result

    # अब सारे tokens को बनाएँ।
    for token in tokens:
        if not token or token.isspace():
            final_tokens.append(token)
            continue

        if punctuation_pattern.fullmatch(token):
            final_tokens.append(token)
            continue

        match = trailing_punctuation_pattern.match(token)
        if match:
            word_part = match.group(1)
            punctuation_part = match.group(2)
        else:
            word_part = token
            punctuation_part = ""

        if not word_part:
            final_tokens.append(punctuation_part)
            continue

        # पहले से हिन्दी शब्द न बदलें।
        if hindi_pattern.search(word_part):
            final_tokens.append(word_part + punctuation_part)
            continue

        # v3.8.42 — A10 जैसे कोड: अक्षर का नाम + अंक
        code = letter_code_to_hindi(word_part)
        if code:
            final_tokens.append(code + punctuation_part)
            continue

        # संख्याएँ वैसे ही रखें।
        if any(ch.isdigit() for ch in word_part):
            final_tokens.append(word_part + punctuation_part)
            continue

        cache_key = word_part.strip().lower()

        if cache_key in transliteration_cache:
            produced = fix_final_a(word_part, transliteration_cache[cache_key])
            if re.search(r"[\u0900-\u097F]", produced):
                unknown_words.append(produced.strip())
            final_tokens.append(produced + punctuation_part)
            continue

        # Online miss / offline mode → offline phonetic engine।
        transliteration_cache[cache_key] = e2h_offline_transliterate_word(
            word_part
        )
        if re.search(r"[\u0900-\u097F]", transliteration_cache[cache_key]):
            unknown_words.append(transliteration_cache[cache_key].strip())
        final_tokens.append(
            transliteration_cache[cache_key] + punctuation_part
        )

    result = "".join(final_tokens)

    # Dictionary-generated text को original Hindi replacement से
    # restore करें।
    for marker, hindi_text in protected.items():
        result = result.replace(marker, hindi_text)

    # Clean-up: डबल डॉट और strip।
    result = re.sub(r"(\b[\u0900-\u097F]+)\.\.", r"\1.", result)

    # v3.8.42 — नामों में अनुस्वार की जगह आधा 'न' (Narendra → नरेन्द्र)
    result = re.sub(r"ेंद्र\b", "ेन्द्र", result)
    result = re.sub(r"िंद्र\b", "ीन्द्र", result)

    result = result.strip()

    # v3.8.76 — अतिरिक्त विकल्प (कैपिटलाइजेशन / स्पेस) शॉर्टकट में भी लागू हों
    final = formal_register(result)
    if text_options is not None:
        final = text_options.apply_options(final, lower_when_off=False)   # v3.14.15 — FIR/IPC/BNS बड़े अक्षरों में रहें
    return final, unknown_words


def translate(text):
    """मुख्य अनुवाद pipeline — backward-compatible wrapper।"""
    result, unknown_words = translate_with_meta(text)
    LAST_UNKNOWN_WORDS[:] = unknown_words
    return result


def main():
    # Installed version जाँचने के लिए:
    #   dm-office-tools-e2h --version
    if "--version" in sys.argv:
        print(f"DM Office Translator (English → Hindi) {APP_VERSION}")
        return

    try:
        text = read_clipboard()
        result = translate(text)

        if result is None:
            return

        if write_clipboard(result):
            print("Done! Hindi text copied to clipboard.")

        print("\nResult:\n")
        print(result)

    except Exception as e:  # noqa: BLE001 — top-level safety net
        print("Error:", e)


if __name__ == "__main__":
    main()
