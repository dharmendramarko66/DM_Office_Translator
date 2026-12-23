#!/usr/bin/env python3
# =========================================================
# DM Office Translator — पुराने नॉन-यूनिकोड फ़ॉन्ट की पहचान (v3.17.1)
#
# बहुत सारे सरकारी दस्तावेज़ "Kruti Dev 010" जैसे पुराने फ़ॉन्ट में टाइप
# होते हैं। उनमें हिंदी देवनागरी में सहेजी ही नहीं जाती — फ़ाइल के अंदर
# साधारण अंग्रेज़ी अक्षर रहते हैं और फ़ॉन्ट उन पर हिंदी आकार बना देता है:
#
#     फ़ाइल में:   esjk uke jke gSA
#     दिखता है:     मेरा नाम राम है।
#
# ऐसी फ़ाइल का अनुवाद करने से पहले उसे यूनिकोड देवनागरी में बदलना
# ज़रूरी है, वरना इंजन अंग्रेज़ी अक्षरों का लिप्यंतरण करके कचरा बना देता है।
#
# बदलने का काम MIT-लाइसेंस वाले `krutidev_unicode` से होता है (vendor/
# फ़ोल्डर में रखा है) — पूरी तरह offline।
# =========================================================

import os
import re
import sys
import zipfile

__all__ = [
    "LEGACY_FONT_MARKERS",
    "available",
    "detect",
    "document_fonts",
    "is_legacy_document",
    "is_legacy_text",
    "to_unicode",
]

# package के साथ जाने वाली नक़ल (vendor) — पहले वही खोजें
_VENDOR_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor")
if os.path.isdir(_VENDOR_DIR) and _VENDOR_DIR not in sys.path:
    sys.path.insert(0, _VENDOR_DIR)

try:
    from krutidev_unicode import KRUTI_FONT_NAMES, detect_encoding, to_unicode as _convert
except ImportError:  # pragma: no cover - vendor फ़ोल्डर के बिना
    _convert = None
    KRUTI_FONT_NAMES = ()
    detect_encoding = None

# फ़ॉन्ट के नाम जो पुराने नॉन-यूनिकोड एनकोडिंग की ओर इशारा करते हैं
LEGACY_FONT_MARKERS = (
    "kruti dev", "krutidev", "kruti-dev", "kruti_dev",
    "devlys", "dev lys", "chanakya", "agra", "shusha", "shree-dev", "shreedev",
    "walkman", "amar ujala", "jagran",
)

_DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
_LATIN_RE = re.compile(r"[A-Za-z]")

# Kruti Dev के कुछ बहुत आम टुकड़े — सिर्फ़ तब काम आते हैं जब
# krutidev_unicode उपलब्ध न हो
_LEGACY_HINTS = ("iz", "dk", "gS", "gks", "ds", "esa", "ks", ";", "A", "vk", "Fk", "/k")

_ZIP_TEXT_MEMBERS = (
    "content.xml",          # ODT / ODS
    "word/document.xml",    # DOCX
    "xl/sharedStrings.xml", # XLSX
    "styles.xml",
)


def available():
    """क्या पुराने फ़ॉन्ट से यूनिकोड बदलने की सुविधा इस मशीन पर है।"""
    return _convert is not None


def to_unicode(text):
    """Kruti Dev 010 का पाठ यूनिकोड देवनागरी में बदलें।

    सुविधा न हो या पाठ पहले से यूनिकोड हो तो मूल पाठ ही लौटता है।
    """
    if not text:
        return text
    if _convert is None:
        return text
    if _DEVANAGARI_RE.search(text):
        # पहले से देवनागरी — छेड़ें नहीं
        return text
    try:
        return _convert(text)
    except Exception:  # pragma: no cover - engine की गड़बड़
        return text


def detect(text):
    """पाठ किस तरह का है: 'kruti', 'unicode', 'english' या 'mixed'।"""
    text = (text or "").strip()
    if not text:
        return "empty"
    if _DEVANAGARI_RE.search(text) and not _LATIN_RE.search(text):
        return "unicode"
    if detect_encoding is not None:
        try:
            return detect_encoding(text).get("kind", "mixed")
        except Exception:  # pragma: no cover
            pass
    # सुरक्षित अनुमान
    hits = sum(1 for hint in _LEGACY_HINTS if hint in text)
    if hits >= 3 and not _DEVANAGARI_RE.search(text):
        return "kruti"
    return "english" if _LATIN_RE.search(text) else "mixed"


def is_legacy_text(text):
    """यह पाठ पुराने फ़ॉन्ट (Kruti Dev जैसा) में लगता है क्या।"""
    return detect(text) == "kruti"


def document_fonts(path):
    """ODT/ODS/DOCX/XLSX के अंदर इस्तेमाल हुए फ़ॉन्ट के नाम।"""
    names = set()
    if not zipfile.is_zipfile(path):
        return names
    try:
        with zipfile.ZipFile(path) as archive:
            for member in archive.namelist():
                base = os.path.basename(member)
                if base not in _ZIP_TEXT_MEMBERS and not member.endswith(".xml"):
                    continue
                try:
                    data = archive.read(member).decode("utf-8", errors="replace")
                except (KeyError, OSError):
                    continue
                for match in re.finditer(r'font-name="([^"]+)"', data):
                    names.add(match.group(1))
                for match in re.finditer(r'w:ascii="([^"]+)"', data):
                    names.add(match.group(1))
    except (zipfile.BadZipFile, OSError):
        return names
    return names


def is_legacy_font_name(name):
    lowered = str(name or "").lower()
    return any(marker in lowered for marker in LEGACY_FONT_MARKERS)


def is_legacy_document(path):
    """फ़ाइल का फ़ॉन्ट या उसका पाठ पुराने एनकोडिंग का है क्या।"""
    if not os.path.isfile(path):
        return False

    for name in document_fonts(path):
        if is_legacy_font_name(name):
            return True

    sample = _text_sample(path)
    return is_legacy_text(sample)


def _text_sample(path, limit=2000):
    """पहले कुछ हज़ार अक्षर — zip फ़ाइलों में से भी।"""
    if zipfile.is_zipfile(path):
        try:
            with zipfile.ZipFile(path) as archive:
                for member in ("content.xml", "word/document.xml", "xl/sharedStrings.xml"):
                    if member not in archive.namelist():
                        continue
                    raw = archive.read(member).decode("utf-8", errors="replace")
                    text = re.sub(r"<[^>]+>", " ", raw)
                    return " ".join(text.split())[:limit]
        except (zipfile.BadZipFile, KeyError, OSError):
            return ""
        return ""

    try:
        with open(path, "r", encoding="utf-8", errors="replace") as handle:
            return handle.read(limit)
    except OSError:
        return ""
