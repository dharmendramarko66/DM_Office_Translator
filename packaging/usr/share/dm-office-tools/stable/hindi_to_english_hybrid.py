#!/usr/bin/env python3
# =========================================================
# Smart Office Hybrid Translator - Hindi to English (SOHT - H2E)
# Version : from soht_version.py (single source of truth)
# Platform : Ubuntu (Wayland + X11)
# Purpose : Court & Government Office Data Entry (Hindi to English)
#
# Changelog vs 2.0:
#   - Version अब soht_version.py से (single source of truth)।
#   - SOHT_OFFLINE=1 या ~/.dm_office_tools/offline_mode फ़ाइल से
#     पूरी तरह offline (no-network) मोड।
#   - Dictionary के हज़ारों patterns अब एक ही combined regex में।
#   - X11 के लिए xclip/xsel clipboard fallback।
#   - व्यक्तिगत नाम इंजन से हटाकर dictionary फ़ाइलों में।
#   - सिस्टम dictionary अब base के रूप में मिलती है।
#   - मुख्य logic अब translate() function में — testable।
# =========================================================
import os
import re
import sys
import unicodedata

# v3.14.15 — साथी मॉड्यूल (dict_block, text_options) हर हाल में मिलें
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
import threading
import time
import urllib.parse

import requests

try:
    import translation_providers
except ImportError:  # सीधे चलाने पर (script के जिस फ़ोल्डर में है)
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

H2E_DICT_FILENAME = "hindi_to_english_dictionary.txt"
E2H_DICT_FILENAME = "english_to_hindi_dictionary.txt"

GOOGLE_API = (
    "https://translate.googleapis.com/translate_a/single"
    "?client=gtx&sl=hi&tl=en&dt=t&q="
)

# Regex Patterns को पहले से प्री-कम्पाइल करना
english_pattern = re.compile(r"[a-zA-Z]")
punctuation_pattern = re.compile(r"[,.:;()/-]+")

# HTTP Session बनाना और डायनेमिक User-Agent सेट करना
_DEFAULT_SESSION = requests.Session()
_DEFAULT_SESSION.headers.update({"User-Agent": f"SOHT-H2E/{APP_VERSION}"})
session = _DEFAULT_SESSION
_THREAD_LOCAL = threading.local()


def _get_session():
    """थ्रेड-सेफ़ HTTP Session (टेस्ट में monkeypatched `session` का सम्मान करता है)।"""
    if session is not _DEFAULT_SESSION:
        return session
    local_session = getattr(_THREAD_LOCAL, "session", None)
    if local_session is None:
        local_session = requests.Session()
        local_session.headers.update({"User-Agent": f"SOHT-H2E/{APP_VERSION}"})
        _THREAD_LOCAL.session = local_session
    return local_session

# Google Translate 429/failure के बाद इसी process में
# दोबारा धीमी network request न करें।
google_temporarily_disabled = False

GOOGLE_FAILURE_FILE = os.path.join(USER_DATA_DIR, "google_failure_until")
GOOGLE_FAILURE_COOLDOWN = 10 * 60  # 10 minutes (v3.0.4)

# v3.15.5 — देवनागरी अक्षर (विराम-चिह्न । ॥ ॰ छोड़कर), ताकि "आए।" भी dictionary से मिले
DEVANAGARI_LETTER_CLASS = r"\u0900-\u0963\u0966-\u096F\u0971-\u097F"

ONLINE_TIMEOUT = (3.0, 6.0)   # v3.14.15 — धीमे कार्यालयी नेटवर्क पर भी मौका

# प्रति translation में अधिकतम Google requests (हर unresolved
# Hindi segment के लिए एक — आमतौर पर 1-2 ही होते हैं)।
MAX_ONLINE_REQUESTS = 3


def transliteration_mode():
    """Hindi → English में translation की जगह transliteration।

    उदाहरण: निर्भय → Nirbhay (न कि Fearless)।

    सक्रिय करने के दो तरीके:
      1. Environment variable:  SOHT_TRANSLIT=1
      2. Marker फ़ाइल बनाएँ:     ~/.dm_office_tools/transliteration_mode
         (Alt+T shortcut इसे चालू/बंद करता है)
    """
    value = os.environ.get("SOHT_TRANSLIT", "").strip().lower()
    if value in ("1", "true", "yes", "on"):
        return True
    return os.path.isfile(
        os.path.join(USER_DATA_DIR, "transliteration_mode")
    )


def dict_online_mode():
    """v3.8.55 — मोड 2: डिस्कनरी + ऑनलाइन (बचे शब्द Google से)।"""
    return os.path.isfile(os.path.join(USER_DATA_DIR, "dict_online_mode"))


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
    commands = [
        ["wl-copy"],
        ["xclip", "-selection", "clipboard"],
        ["xsel", "-b", "-i"],
    ]

    for command in commands:
        try:
            subprocess.run(
                command, input=text, text=True, check=True, timeout=5
            )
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
# Google failure cooldown
# ---------------------------------------------------------

def google_cooldown_active():
    try:
        with open(GOOGLE_FAILURE_FILE, encoding="utf-8") as f:
            failure_until = float(f.read().strip())

        return failure_until > time.time()
    except (OSError, ValueError):
        return False


def google_cooldown_remaining_minutes():
    """Cooldown में कितने मिनट बाकी हैं (0 = कोई cooldown नहीं)।"""
    try:
        with open(GOOGLE_FAILURE_FILE, encoding="utf-8") as f:
            failure_until = float(f.read().strip())
        remaining = failure_until - time.time()
        if remaining <= 0:
            return 0
        return int(remaining // 60) + (1 if remaining % 60 else 0)
    except (OSError, ValueError):
        return 0


def notify_user(title, message):
    """Desktop notification — Alt+H से चलने पर यह स्क्रीन पर दिखती है।

    v3.1.8: पहले fallback चुपचाप हो जाता था (सिर्फ़ terminal में संदेश),
    इसलिए उपयोगकर्ता को पता ही नहीं चलता था कि Google क्यों नहीं चला।
    """
    try:
        result = subprocess.run(
            ["notify-send", "-a", "DM Office Translator", "-i", "dialog-information",
             title, message],
            check=False, timeout=5,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        if result.returncode == 0:
            return
    except (OSError, subprocess.SubprocessError):
        pass

    try:
        print(f"[{title}] {message}", file=sys.stderr)
    except OSError:
        pass


def set_google_failure_cooldown():
    try:
        os.makedirs(
            os.path.dirname(GOOGLE_FAILURE_FILE),
            exist_ok=True
        )

        failure_until = (
            time.time() + GOOGLE_FAILURE_COOLDOWN
        )

        temp_file = GOOGLE_FAILURE_FILE + ".tmp"

        with open(temp_file, "w", encoding="utf-8") as f:
            f.write(str(failure_until))
            f.flush()
            os.fsync(f.fileno())

        os.replace(temp_file, GOOGLE_FAILURE_FILE)

    except OSError:
        pass


def clear_google_failure_cooldown():
    try:
        os.remove(GOOGLE_FAILURE_FILE)
    except FileNotFoundError:
        pass
    except OSError:
        pass


# ---------------------------------------------------------
# Offline Roman Transliteration Fallback
# Dictionary और Online translation के बाद केवल unresolved
# Hindi words के लिए उपयोग होगा।
# ---------------------------------------------------------

# v3.12.0 — flap अक्षरों का रोमन रूप यहीं तय है (बदलना आसान)
FLAP_ROMAN = {"ड़": "d", "ढ़": "dh", "ड़": "d", "ढ़": "dh"}

H2E_CONSONANTS = {
    "क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "ng",
    "च": "ch", "छ": "chh", "ज": "j", "झ": "jh", "ञ": "ny",
    "ट": "t", "ठ": "th", "ड": "d", "ढ": "dh", "ण": "n",
    "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n",
    "प": "p", "फ": "ph", "ब": "b", "भ": "bh", "म": "m",
    "ज्ञ": "gy",   # v3.9.1 — ज्ञानेश्वर → Gyaneshwar
    "क्ष": "ksh",  # v3.12.0 — दीक्षित → dikshit, अक्षय → akshay
    "य़": "y",     # v3.12.0 — य़ (nukta) → y
    "य़": "y",      # v3.12.0 — य़ का precomposed रूप
    "य": "y", "र": "r", "ल": "l", "व": "w",
    "श": "sh", "ष": "sh", "स": "s", "ह": "h",
    # v3.12.0 — flap (ड़/ढ़) का रोमन रूप अभी "d"/"dh" रखा है
    # (लड़का → ladka, पढ़ना → padhna)। बदलना हो तो सिर्फ़ FLAP_ROMAN में
    # "r"/"rh" कर दें — बाकी कोड बदलने की ज़रूरत नहीं।
    "ड़": FLAP_ROMAN["ड़"], "ढ़": FLAP_ROMAN["ढ़"],
    "क़": "q", "ख़": "kh", "ग़": "gh", "ज़": "z",
    "फ़": "f", "ड़": FLAP_ROMAN["ड़"], "ढ़": FLAP_ROMAN["ढ़"], "ऱ": "r",
}

H2E_VOWELS = {
    # v3.12.0 — आ → a (आशा → asha, आनंद → anand)
    "अ": "a", "आ": "a", "इ": "i", "ई": "i",
    "उ": "u", "ऊ": "u", "ऋ": "ri",
    "ए": "e", "ऐ": "ai", "ओ": "o", "औ": "au",
    # v3.8.43 — ऑ (candra o), ऍ (candra e) आदि
    "ऑ": "o", "ऍ": "e", "ऒ": "o", "ऎ": "e",
}

H2E_MATRAS = {
    "ा": "a", "ि": "i", "ी": "ee",
    "ु": "u", "ू": "oo", "ृ": "ri",
    "े": "e", "ै": "ai", "ो": "o", "ौ": "au",
    # v3.8.43 — ॉ (candra o मात्रा), ॅ (candra e मात्रा)
    "ॉ": "o", "ॅ": "e",
}

# v3.8.44 — शब्द के अंत में लंबी मात्रा छोटी हो जाती है
H2E_MATRAS_END = {
    "ी": "i",     # रानी → Rani
    "ू": "u",     # गुरू → Guru
    "ा": "a",
    "ि": "i", "ु": "u", "ृ": "ri",
    "े": "e", "ै": "ai", "ो": "o", "ौ": "au",
    "ॉ": "o", "ॅ": "e",
}

H2E_SPECIAL = {
    "ं": "n", "ँ": "n", "ः": "h", "ऽ": "'",
    "।": ".", "॥": "..",
    "०": "0", "१": "1", "२": "2", "३": "3", "४": "4",
    "५": "5", "६": "6", "७": "7", "८": "8", "९": "9",
}

H2E_HALANT = "्"


# v3.8.64 — नुक़्ता अलग codepoint (U+093C) के रूप में आ सकता है
NUKTA = "\u093c"
NUKTA_MAP = {
    "\u0915": "\u0958",  # क + ़ → क़
    "\u0916": "\u0959",  # ख + ़ → ख़
    "\u0917": "\u095a",  # ग + ़ → ग़
    "\u091c": "\u095b",  # ज + ़ → ज़
    "\u0921": "\u095c",  # ड + ़ → ड़
    "\u0922": "\u095d",  # ढ + ़ → ढ़
    "\u092b": "\u095e",  # फ + ़ → फ़
    "\u092f": "\u095f",  # य + ़ → य़
}


def normalize_nukta(word):
    """ड + ़ जैसे दो अक्षरों को ड़ में बदलें।"""
    out = []
    i = 0
    while i < len(word):
        ch = word[i]
        if i + 1 < len(word) and word[i + 1] == NUKTA:
            out.append(NUKTA_MAP.get(ch, ch))
            i += 2
            continue
        out.append(ch)
        i += 1
    return "".join(out)


ZERO_WIDTH_CHARS = ("\u200c", "\u200d")   # ZWNJ, ZWJ


def normalize_text(text):
    """v3.12.0 — पाठ को एक रूप में लाएँ: NFC, ZWNJ/ZWJ हटाएँ, nukta जोड़ें।

    इससे `फ + ़` (दो codepoints) और `फ़` (एक codepoint) एक जैसे माने जाते हैं।
    """
    if not text:
        return text

    text = unicodedata.normalize("NFC", text)
    for zero_width in ZERO_WIDTH_CHARS:
        text = text.replace(zero_width, "")
    return normalize_nukta(text)


def _h2e_units(word):
    """शब्द को अक्षर-इकाइयों में तोड़ें: व्यंजन(+मात्रा/हलंत), स्वर, विशेष।"""
    units = []
    i = 0

    while i < len(word):
        ch = word[i]

        if ch == H2E_HALANT:
            i += 1
            continue

        # v3.9.1 / v3.12.1 — ज + ् + ञ = ज्ञ ("gy"), क + ् + ष = क्ष ("ksh")
        cluster = next(
            (c for c in ("ज्ञ", "क्ष") if word.startswith(c, i)), None
        )
        if cluster:
            i += len(cluster)
            matra = None
            halant = False
            if i < len(word) and word[i] == H2E_HALANT:
                halant = True
                i += 1
            elif i < len(word) and word[i] in H2E_MATRAS:
                matra = word[i]
                i += 1
            units.append(
                {"kind": "cons", "ch": cluster, "matra": matra, "halant": halant}
            )
            continue

        if ch in H2E_CONSONANTS:
            i += 1
            matra = None
            halant = False
            if i < len(word) and word[i] == H2E_HALANT:
                halant = True
                i += 1
            elif i < len(word) and word[i] in H2E_MATRAS:
                matra = word[i]
                i += 1
            units.append({"kind": "cons", "ch": ch, "matra": matra, "halant": halant})
            continue

        if ch in H2E_VOWELS:
            units.append({"kind": "other", "text": H2E_VOWELS[ch]})
            i += 1
            continue

        if ch in ("ं", "ँ"):
            # v3.9.1 — चंपा → Champa, शंभू → Shambhu; बाकी जगह n (पंकज → Pankaj)
            nxt = ""
            j = i + 1
            while j < len(word) and word[j] in (" ", "\u093c"):
                j += 1
            if j < len(word):
                nxt = word[j]
            text = "m" if nxt in ("प", "फ", "ब", "भ", "म") else "n"
            units.append({"kind": "other", "text": text})
            i += 1
            continue

        if ch in H2E_SPECIAL:
            units.append({"kind": "other", "text": H2E_SPECIAL[ch]})
            i += 1
            continue

        units.append({"kind": "other", "text": ch})
        i += 1

    return units


def _v_sounds_w(units, index):
    """व → w कब? जब वह हलंत वाले व्यंजन के बाद आए (स्व → sw, विश्व → Vishw)।

    बाकी सब जगह व → v (विकास → Vikas, देवेन्द्र → Devendra)।
    """
    prev_unit = units[index - 1] if index > 0 else None
    return bool(prev_unit and prev_unit["kind"] == "cons" and prev_unit["halant"])


def _next_has_matra(units, index):
    """अगला व्यंजन किसी मात्रा के साथ है? (शब्द-मध्य का 'a' हटाने के लिए)

    v3.8.64 — अगला व्यंजन ड़/ढ़ (flap) हो तो 'a' न हटे: बड़ा → bada।
    """
    if index + 1 >= len(units):
        return False
    nxt = units[index + 1]
    if nxt["kind"] != "cons":
        return False
    if nxt["ch"] in ("ड़", "ढ़"):
        return False
    return nxt["matra"] is not None


def h2e_offline_transliterate_word(word):
    """v3.8.65 — खाली जगह वाला पाठ हो तो हर शब्द अलग लिप्यंतरित करें।"""
    if word and " " in word.strip():
        pieces = []
        for token in word.split(" "):
            if token:
                pieces.append(h2e_offline_transliterate_word(token))
            else:
                pieces.append("")
        return " ".join(pieces)
    return _h2e_transliterate_single(word)


def _h2e_transliterate_single(word):
    """Offline Hindi → Roman (v3.8.44)।

    नियम:
      • मात्रा → स्वर: ि=i, ी=ee, ु=u, ू=oo, े=e, ै=ai, ो=o, ौ=au
      • शब्द के अंत में ी → i, ू → u
      • बिना मात्रा वाले व्यंजनों के बीच 'a' (कमल → Kamal)
      • अगले व्यंजन पर मात्रा हो तो पिछला 'a' हटे (जगदीश → Jagdeesh)
      • व → v, पर संयुक्त व्यंजन में w (स्व → sw, विश्व → Vishw)
    """

    units = _h2e_units(normalize_text(word))   # v3.12.1 — पूरा normalization
    parts = []

    for index, unit in enumerate(units):
        if unit["kind"] != "cons":
            parts.append(unit["text"])
            continue

        is_last = index == len(units) - 1
        latin = H2E_CONSONANTS[unit["ch"]]

        if unit["ch"] == "व":
            latin = "w" if _v_sounds_w(units, index) else "v"

        if unit["halant"]:
            parts.append(latin)
            continue

        if unit["matra"]:
            # v3.8.44 — संयुक्त व्यंजन (हलंत) से पहले लंबी मात्रा छोटी:
            # रवीन्द्र → Ravindra, पर गीता → Geeta
            short = is_last or (
                index + 1 < len(units)
                and units[index + 1]["kind"] == "cons"
                and (
                    units[index + 1]["halant"]
                    or units[index + 1]["ch"] in ("ज्ञ", "क्ष")   # v3.12.1 — conjunct
                )
            )
            table = H2E_MATRAS_END if short else H2E_MATRAS
            parts.append(latin + table.get(unit["matra"], H2E_MATRAS[unit["matra"]]))
            continue

        if is_last:
            # v3.8.64 — flap के बाद अंत का 'a' बना रहे: सड़क → sadak
            prev_unit = units[index - 1] if index > 0 else None
            if prev_unit and prev_unit["kind"] == "cons" and prev_unit["ch"] in ("ड़", "ढ़"):
                parts.append(latin + "a")
                continue

            # v3.8.44 — संयुक्त व्यंजन के बाद अंत का 'a' बना रहे:
            # पूर्ण → Purna, कृष्ण → Krishna (कमल → Kamal जैसा ही रहे)
            prev_unit = units[index - 1] if index > 0 else None
            # v3.12.0 — य पर अंत का 'a' बना रहे: सत्य → satya, आदित्य → aditya
            # (व/र/ल पर पुराना व्यवहार: विश्व → vishw)
            glide = unit["ch"] in ("व", "र", "ल")
            if (
                prev_unit
                and prev_unit["kind"] == "cons"
                and prev_unit["halant"]
                and not glide
            ):
                parts.append(latin + "a")     # पूर्ण → Purna, कृष्ण → Krishna
            else:
                parts.append(latin)           # विश्व → Vishw
        elif index > 0 and _next_has_matra(units, index):
            parts.append(latin)
        else:
            parts.append(latin + "a")

    value = "".join(parts)

    # सामान्य सुधार
    value = re.sub(r"aa(?=[aeiou])", "a", value)
    value = re.sub(r"([aeiou])\1{2,}", r"\1\1", value)

    # पुराने सुधार (जो अब भी काम के हैं)
    value = value.replace("shvar", "shwar")
    # v3.8.65 — पुराना "jil" → "jila" सुधार हटाया (जिला → jilaa बन रहा था)

    # नामों के अंत में "न्द्र" का अंतिम 'a'
    value = re.sub(r"(ndr|ntr|str|ktr)\b", r"\1a", value)

    # आम नाम-सुधार
    value = value.replace("dharmendr", "dharmendra")
    value = value.replace("jitendr", "jitendra")
    # v3.12.0 — पूरे शब्द पर ही सुधार, बड़े शब्द के बीच नहीं
    value = re.sub(r"\bdipak\b", "deepak", value)
    value = re.sub(r"\bpradip\b", "pradeep", value)
    value = re.sub(r"\bprdeep\b", "pradeep", value)   # v3.12.0 — प्रदीप

    return value


def h2e_offline_transliterate(text):
    if not text:
        return text

    pieces = re.split(r"(\s+)", text)
    result = []

    for piece in pieces:
        if not piece or piece.isspace():
            result.append(piece)
            continue

        # v3.11.3 — "खुशी-खुशी" जैसे टुकड़ों में देवनागरी के कई हिस्से हो सकते हैं;
        # पहले सिर्फ़ एक ही हिस्सा मिलता था, इसलिए ऐसा शब्द ज्यों-का-त्यों रह जाता था।
        converted = re.sub(
            r"[\u0900-\u097F]+",
            lambda m: h2e_offline_transliterate_word(m.group(0)),
            piece,
        )
        result.append(converted)

    return "".join(result)


# ---------------------------------------------------------
# Dictionary loading
#
# पहले हज़ारों अलग regex patterns बनते थे; अब एक ही combined
# regex (longest-match-first alternation, Devanagari boundaries)
# से सारे matches एक ही sweep में मिलते हैं।
# ---------------------------------------------------------

REVERSE_SAFE_PATTERN = re.compile(
    r"^[A-Za-z][A-Za-z.'-]*(?: [A-Za-z][A-Za-z.'-]*){0,2}$"
)


def _safe_for_reverse(eng, hin):
    """v3.12.0 — E2H entry को H2E में उलटना सुरक्षित है या नहीं।

    नियम: अंग्रेज़ी पक्ष में अंक नहीं और 3 शब्द तक; हिन्दी पक्ष में सिर्फ़
    देवनागरी + स्पेस। इससे "A10=ए10" जैसी कोड entries उलटी नहीं होतीं।
    """
    if not eng or not hin:
        return False
    if re.search(r"[0-9]", eng) or re.search(r"[0-9]", hin):
        return False
    if not re.fullmatch(r"[\u0900-\u097F ]+", hin):
        return False
    return bool(REVERSE_SAFE_PATTERN.match(eng))


def _read_dictionary_file(path):
    entries = {}

    try:
        with open(path, encoding="utf-8-sig") as fh:
            for line in fh:
                line = line.strip()

                if not line or line.startswith("#") or "=" not in line:
                    continue

                key, value = line.split("=", 1)
                key = normalize_text(key.strip())   # v3.12.0 — nukta/ZWNJ एक जैसा
                value = value.strip()

                # v3.10.1 — खाली अर्थ (key=) = "हटाया हुआ"; इसे भी रखें
                if key:
                    entries[key] = value
    except (OSError, UnicodeDecodeError) as exc:
        print("Dictionary File Error:", exc)

    return entries


# v3.8.2 — dictionary + compiled regex अब cache होते हैं; हर बार
# फ़ाइलें पढ़ने और regex बनाने में समय नहीं जाता।
_LOAD_CACHE = {"signature": None, "value": None}

# v3.8.11 — dictionary में न मिले शब्दों के लिप्यांतरण यहाँ जमा होते हैं।
LAST_UNKNOWN_WORDS = []


def _dictionary_signature(dict_dirs):
    """फ़ाइलों के mtime/size से हस्ताक्षर — बदलाव हो तभी दोबारा load।"""
    parts = []
    for directory in dict_dirs:
        for name in (H2E_DICT_FILENAME, E2H_DICT_FILENAME):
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
    """Hindi→English dictionary + (reverse of) English→Hindi dictionary
    load करके (combined_regex, key→english map) लौटाता है।"""
    if dict_dirs is None:
        dict_dirs = [USER_DICT_DIR]
        if os.path.isdir(SYSTEM_DICT_DIR):
            dict_dirs.append(SYSTEM_DICT_DIR)

    signature = _dictionary_signature(dict_dirs)
    if _LOAD_CACHE["signature"] == signature and _LOAD_CACHE["value"] is not None:
        return _LOAD_CACHE["value"]

    dictionary = {}

    for dict_dir in dict_dirs:
        # 1. Dedicated Hindi -> English dictionary
        h2e_path = os.path.join(dict_dir, H2E_DICT_FILENAME)
        if os.path.isfile(h2e_path):
            for hin, eng in _read_dictionary_file(h2e_path).items():
                dictionary.setdefault(hin, eng)

        # 2. Main user dictionary भी reverse lookup के लिए
        #    authoritative है। Example: Ashish=आशीष -> आशीष=Ashish
        e2h_path = os.path.join(dict_dir, E2H_DICT_FILENAME)
        if os.path.isfile(e2h_path):
            for eng, hin in _read_dictionary_file(e2h_path).items():
                # v3.12.3 — उलटी key भी normalized (eng="फ + ़" भी एक जैसा बने)
                hin = normalize_text(hin)

                # v3.12.0 — हर entry उलटी नहीं करते; सिर्फ़ साफ़/सुरक्षित entries
                if _safe_for_reverse(eng, hin) and hin not in dictionary:
                    dictionary[hin] = eng

    # v3.9.9 — उपयोगकर्ता ने जिन शब्दों को हटाया है, वे system dictionary से भी न आएँ
    if dict_block is not None:
        for blocked in dict_block.blocked_keys("H2E"):
            dictionary.pop(blocked, None)
            dictionary.pop(normalize_text(blocked), None)   # v3.12.1

    # v3.10.1 — खाली अर्थ वाली (हटाई गई) entries छोड़ दें
    dictionary = {key: value for key, value in dictionary.items() if value}

    if not dictionary:
        _LOAD_CACHE["signature"] = signature
        _LOAD_CACHE["value"] = (None, {})
        return _LOAD_CACHE["value"]

    # Longest Hindi phrases first.
    keys = sorted(dictionary, key=len, reverse=True)

    # v3.15.5 — सीमा में । ॥ ॰ को अक्षर न मानें, वरना "आए।" match नहीं होता
    combined = re.compile(
        r"(?<![" + DEVANAGARI_LETTER_CLASS + r"])(?:"
        + "|".join(re.escape(k) for k in keys)
        + r")(?![" + DEVANAGARI_LETTER_CLASS + r"])"
    )

    _LOAD_CACHE["signature"] = signature
    _LOAD_CACHE["value"] = (combined, dictionary)
    return _LOAD_CACHE["value"]



# ---------------------------------------------------------
# Main translation flow
# ---------------------------------------------------------

def google_transliterate_h2e(text):
    """v3.15.2 — हिन्दी → रोमन ऑनलाइन लिप्यंतरण (Translation नहीं)।

    Google gtx का `dt=rm` रोमनाइज़ेशन लौटाता है: निर्भय → Nirbhay।
    कुछ भी गड़बड़ हो या देवनागरी बच जाए तो खाली स्ट्रिंग लौटती है, ताकि
    कॉलर ऑफलाइन लिप्यंतरण पर गिर सके।
    """
    core = (text or "").strip()
    if not core:
        return ""

    try:
        response = _get_session().get(
            "https://translate.googleapis.com/translate_a/single",
            params={"client": "gtx", "sl": "hi", "tl": "en", "dt": "rm", "q": core},
            timeout=ONLINE_TIMEOUT,
        )
        response.raise_for_status()
        data = response.json()
        roman = "".join(
            item[3]
            for item in (data[0] or [])
            if isinstance(item, list) and len(item) > 3 and item[3]
        ).strip()
    except Exception:
        return ""

    if not roman or re.search(r"[" + DEVANAGARI_LETTER_CLASS + r"]", roman):
        return ""

    return roman.title()


def translate_with_meta(text):
    """थ्रेड-सेफ़ अनुवाद pipeline — (result, unknown_words) लौटाता है (v3.13.3)।"""
    global google_temporarily_disabled

    unknown_words = []
    # v3.13.3 — Cooldown ख़त्म होने पर GUI सेशन में Google फिर से चालू हो जाए
    if google_temporarily_disabled and not google_cooldown_active():
        google_temporarily_disabled = False

    # v3.8.53 — Online mode (Alt+T) पर ऑफलाइन-ओनली अपने आप बंद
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

    # v2.0.12 — "Online mode" (पहले transliteration mode): dictionary
    # पूरी तरह skip करके पूरा text Google से translate किया जाता है।
    # Google नाम transliterate करता है और सामान्य शब्द translate करता
    # है — जैसे "वार्ड क्रमांक" → "Ward No.", "मंदिर के सामने" →
    # "opposite Temple"। Network न हो तो offline phonetic transliteration
    # fallback चलता है।
    skip_dictionary = transliteration_mode()

    if skip_dictionary:
        if google_cooldown_active():
            minutes = google_cooldown_remaining_minutes()
            notify_user(
                "Online mode: Google अभी बंद है",
                f"पिछली विफलता के कारण Google {minutes} मिनट तक रुका हुआ है — "
                "इसलिए transliteration दिखाया गया है।\n"
                "तुरंत अनुवाद चाहिए तो: rm -f ~/.dm_office_tools/google_failure_until",
            )
        else:
            print(
                "[सूचना] Online mode सक्रिय है — dictionary skip, "
                "Google translation (offline में phonetic fallback)।"
            )

    output = normalize_text(text)   # v3.12.1 — nukta/ZWNJ एक जैसा

    # 1. Dictionary pass — एक ही combined regex sweep।
    combined, dictionary = load_dictionary()

    segments = []

    if combined is not None and not skip_dictionary:
        accepted_matches = []
        last_end = -1

        for match in combined.finditer(output):
            start_pos, end_pos = match.start(), match.end()

            if start_pos >= last_end:
                eng = dictionary.get(match.group(0))
                if eng:
                    accepted_matches.append((start_pos, end_pos, eng))
                    last_end = end_pos

        # Dictionary और unresolved segments अलग करें।
        position = 0

        for start_pos, end_pos, eng in accepted_matches:
            if position < start_pos:
                segments.append(("unresolved", output[position:start_pos]))

            segments.append(("dictionary", eng))
            position = end_pos

        if position < len(output):
            segments.append(("unresolved", output[position:]))

    if not segments:
        segments = [("unresolved", output)]

    # 2. केवल unresolved Hindi text देखें।
    unresolved_text = "".join(
        value
        for kind, value in segments
        if kind == "unresolved"
    )

    has_unresolved_hindi = bool(
        re.search(r"[" + DEVANAGARI_LETTER_CLASS + r"]", unresolved_text)
    )

    # 3. अगर कोई unresolved Hindi नहीं है, तो Google को
    #    बिल्कुल call न करें। Offline-only मोड में भी कभी नहीं।
    offline = offline_only_mode()

    if offline:
        print("[सूचना] Offline-only मोड सक्रिय है — network उपयोग नहीं होगा।")

    # v3.0.3 — default (transliteration off) मोड में dictionary में न मिले
    # शब्दों का लिप्यांतरण (transliteration) होता है, भाषांतरण (translation)
    # नहीं। पूरा भाषांतरण केवल Alt+T (Online mode) में Google से होता है —
    # इसीलिए नीचे Google वाला हिस्सा सिर्फ़ skip_dictionary पर चलता है।
    online_results = {}

    # v3.15.2 — तीनों मोड साफ़ अलग:
    #   1. Online (skip_dictionary)            → पूरा पाठ Google से अनुवाद
    #   2. Dictionary + Online (dict_online)   → बचे शब्द Google से लिप्यंतरण
    #   3. Dictionary + Offline                → बचे शब्द सिर्फ़ ऑफलाइन लिप्यंतरण
    mode_online = bool(skip_dictionary)
    mode_dict_online = (
        (not skip_dictionary) and dict_online_mode() and not offline
    )

    if (
        (mode_online or mode_dict_online)
        and has_unresolved_hindi
        and not offline
        and not google_temporarily_disabled
        and not google_cooldown_active()
    ):
        requests_made = 0
        google_failed = False

        for index, (kind, value) in enumerate(segments):
            if kind != "unresolved":
                continue
            if not re.search(r"[" + DEVANAGARI_LETTER_CLASS + r"]", value):
                continue
            if (
                google_temporarily_disabled
                or requests_made >= MAX_ONLINE_REQUESTS
            ):
                break

            requests_made += 1

            # Segment के बीच का Hindi core ही Google को भेजें —
            # आस-पास के spaces output में सुरक्षित रहेंगे।
            core = value.strip()

            # v3.15.2 — मोड 2 में अनुवाद नहीं, लिप्यंतरण चाहिए
            if mode_dict_online:
                roman = google_transliterate_h2e(core)
                if roman:
                    # v3.15.3 — leading/trailing यहाँ नहीं जोड़ते;
                    # नीचे final loop में एक ही बार जुड़ते हैं
                    online_results[index] = roman
                    # लाल हाइलाइट के लिए याद रखें (E2H जैसा)
                    for word in roman.split():
                        clean = word.strip(".,;:!?()[]\"'")
                        if clean and re.search(r"[A-Za-z]", clean):
                            unknown_words.append(clean)
                # विफल → नीचे ऑफलाइन लिप्यंतरण अपने आप चलेगा
                continue

            # v3.1.9 — कई providers क्रम से (Google gtx → clients5 → MyMemory),
            # क्योंकि कुछ नेटवर्क पर Google HTML "Sorry..." पेज लौटाता है।
            translated = None
            last_reason = ""

            for attempt in (1, 2):  # पहली request अक्सर slow/timeout होती है
                try:
                    translated, _provider = translation_providers.translate(
                        core, "hi", "en", session=_get_session(), timeout=ONLINE_TIMEOUT
                    )
                    break
                except translation_providers.TranslationUnavailable as exc:
                    last_reason = str(exc)

            if translated:
                # v3.11.1 — providers कभी-कभी अंत में " -" या बुलेट जोड़ देते हैं
                online_results[index] = translated.strip().strip("-–—•*").strip()
                continue

            # सभी providers विफल — cooldown लगाएँ।
            google_temporarily_disabled = True
            set_google_failure_cooldown()
            google_failed = True

            if "blocked=" in last_reason and not last_reason.startswith("blocked=0"):
                notify_user(
                    "Online mode: Google ने नेटवर्क रोका",
                    "इस नेटवर्क से Google अनुरोध अस्वीकार कर रहा है "
                    "(automated queries) — अभी transliteration दिखाया गया है।",
                )

            break

        if online_results and not google_failed:
            clear_google_failure_cooldown()

        if skip_dictionary and not online_results:
            print(
                "[सूचना] Google से अनुवाद नहीं हो सका — offline "
                "transliteration दिखाया गया है।"
            )
            notify_user(
                "Online mode: Google से संपर्क नहीं हुआ",
                "इंटरनेट/फ़ायरवॉल की जाँच करें — अभी transliteration दिखाया गया है। "
                "10 मिनट बाद अपने आप फिर कोशिश होगी।",
            )

    # 4. Final result — प्रत्येक segment अपनी जगह पर।
    #
    # dictionary segment → English value; successful online
    # segment → Google का अनुवाद; बाकी Hindi → offline phonetic
    # fallback; केवल spaces/punctuation → जस की तस।
    final_parts = []

    for index, (kind, value) in enumerate(segments):
        if kind == "dictionary":
            final_parts.append(value)
        elif index in online_results:
            # Online अनुवाद के साथ segment के original spaces
            # (leading/trailing) वापस जोड़ें।
            leading = value[: len(value) - len(value.lstrip())]
            trailing = value[len(value.rstrip()):]
            final_parts.append(
                leading + online_results[index] + trailing
            )
        elif re.search(r"[" + DEVANAGARI_LETTER_CLASS + r"]", value):
            # v3.2.0 — transliterated नामों का पहला अक्षर बड़ा रहे
            # (ram kumar → Ram Kumar), पर Google के अनुवाद जैसे हैं वैसे।
            transliterated = h2e_offline_transliterate(value)
            transliterated = re.sub(
                r"(?<![A-Za-z])([a-z])",
                lambda m: m.group(1).upper(),
                transliterated,
            )
            # v3.8.11 — लाल दिखाने के लिए शब्द याद रखें
            for word in transliterated.split():
                clean = word.strip(".,;:!?()[]\"'")
                if clean and re.search(r"[A-Za-z]", clean):
                    unknown_words.append(clean)
            final_parts.append(transliterated)
        else:
            final_parts.append(value)

    result = "".join(final_parts)

    # 5. Clean-up (अतिरिक्त स्पेस और strip)
    # v3.14.15 — "Remove Extra Spaces" बंद हो तो स्पेस न छेड़ें
    if text_options is None or text_options.spaces_enabled():
        result = re.sub(r" +", " ", result)
    result = result.strip()

    # v3.15.4 — Auto-Capitalize बंद हो तो पूरा H2E आउटपुट छोटे अक्षरों में,
    # चाहे शब्द डिक्शनरी से आया हो, ऑनलाइन अनुवाद/लिप्यंतरण से, या ऑफलाइन से।
    if text_options is not None:
        result = text_options.apply_options(
            result, lower_when_off=True, keep_caps=None
        )

    return result, unknown_words


def translate(text):
    """मुख्य अनुवाद pipeline — backward-compatible wrapper।"""
    result, unknown_words = translate_with_meta(text)
    LAST_UNKNOWN_WORDS[:] = unknown_words
    return result


def main():
    # Installed version जाँचने के लिए:
    #   dm-office-tools-h2e --version
    if "--version" in sys.argv:
        print(f"DM Office Translator (Hindi → English) {APP_VERSION}")
        return

    try:
        text = read_clipboard()
        result = translate(text)

        if result is None:
            return

        if write_clipboard(result):
            print("Done! English text copied to clipboard.")

        print("\nResult:\n")
        print(result)

    except Exception as e:  # noqa: BLE001 — top-level safety net
        print("Error:", e)
    finally:
        session.close()


if __name__ == "__main__":
    main()
