"""उपयोगकर्ता के पाँच नियम (H2E) — v3.9.1।

1. आधे अक्षर के बाद 'a' नहीं (सत्यम → Satyam)
2. संयुक्त व्यंजन: क्ष=ksh, त्र=tr, ज्ञ=gy, श्र=shr
3. अंत के अक्षर पर 'a' नहीं, बीच के पूरे अक्षर पर 'a' (कमल → Kamal)
4. बिंदी: प/फ/ब/भ/म से पहले m, बाकी जगह n (चंपा → Champa, पंकज → Pankaj)
5. ऋ की मात्रा = ri (ऋषभ → Rishabh)
"""

import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "stable"))

h2e = pytest.importorskip("hindi_to_english_hybrid")


CASES = {
    # नियम 1 — आधा अक्षर
    "सत्यम": "satyam",
    "कृष्णा": "krishna",
    "प्रिया": "priya",
    # नियम 2 — संयुक्त व्यंजन
    "लक्ष्मी": "lakshmi",
    "त्रिलोक": "trilok",
    "ज्ञानेश्वर": "gyaneshwar",
    "श्रवण": "shravan",
    # नियम 3 — अंत में 'a' नहीं
    "कमल": "kamal",
    "सनम": "sanam",
    "जनक": "janak",
    # नियम 4 — बिंदी
    "चंपा": "champa",
    "शंभू": "shambhu",
    "पंकज": "pankaj",
    "संतोष": "santosh",
    # नियम 5 — ऋ
    "ऋषभ": "rishabh",
}


@pytest.mark.parametrize("hindi,english", list(CASES.items()))
def test_rule_examples(hindi, english):
    got = h2e.h2e_offline_transliterate_word(hindi)
    assert got.lower() == english, f"{hindi} → {got} (चाहिए {english})"
