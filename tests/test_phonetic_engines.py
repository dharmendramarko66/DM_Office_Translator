"""Offline phonetic engines के unit tests।"""

import pytest


class TestE2HPhoneticEngine:
    @pytest.mark.parametrize(
        "word,expected",
        [
            ("jabalpur", "जबलपुर"),
            ("prakash", "प्रकाश"),
            ("chandra", "चंद्र"),
            ("krishna", "कृष्ण"),
            ("bharat", "भारत"),
            ("madhy", "मध्य"),
            ("adalat", "अदालत"),
            ("dharmendra", "धरमेन्द्र"),
            ("aage", "आगे"),
            ("nagar", "नगर"),
            ("ramesh", "रमेश"),
            ("pawan", "पवन"),
        ],
    )
    def test_known_words(self, e2h, word, expected):
        assert e2h.e2h_offline_transliterate_word(word) == expected

    @pytest.mark.parametrize(
        "word,expected",
        [
            ("olkar", "ओलकर"),
            ("arjun", "अरजुन"),
            ("inder", "इंदेर"),
            ("umesh", "उमेश"),
            ("amit", "अमित"),
            ("omprakash", "ओमप्रकाश"),
            ("aarti", "आरती"),
        ],
    )
    def test_vowel_start_words(self, e2h, word, expected):
        # v2.0.10: शब्द के आरम्भ में स्वतंत्र स्वर आना चाहिए।
        assert e2h.e2h_offline_transliterate_word(word) == expected

    @pytest.mark.parametrize(
        "raw,expected",
        [
            ("ोल्कर", "ओल्कर"),
            ("ारती", "आरती"),
            ("िन्दर", "इन्दर"),
            ("ूमेश", "ऊमेश"),
            ("ेकता", "एकता"),
            ("ैरावत", "ऐरावत"),
            ("ौरत", "औरत"),
            ("ुमर", "उमर"),
        ],
    )
    def test_leading_matra_normalized(self, e2h, raw, expected):
        assert e2h.fix_leading_matra(raw) == expected

    def test_leading_matra_idempotent(self, e2h):
        once = e2h.fix_leading_matra("ोल्कर")
        assert e2h.fix_leading_matra(once) == once

    def test_compound_correction_still_works(self, e2h):
        # Compound शब्द के भीतर सुधार लागू होना चाहिए।
        assert (
            e2h.e2h_offline_transliterate_word("prakashchandra")
            == "प्रकाशचंद्र"
        )
        assert (
            e2h.e2h_offline_transliterate_word("chandraprakash")
            == "चंद्रप्रकाश"
        )

    def test_matra_suffix_not_corrupted(self, e2h):
        # v2.1.0 fix: "भरत" सुधार अब मात्रा-युक्त शब्दों को नहीं बदलता।
        # नाम "Bharati" (भरति) अब "भारति" नहीं बनता।
        result = e2h.e2h_offline_transliterate_word("bharati")
        # v3.8.47 — अंत का "i" अब दीर्घ (भरती); पहला स्वर छोटा ही रहता है।
        assert result == "भरती"
        assert "भारती" not in result


class TestH2EPhoneticEngine:
    @pytest.mark.parametrize(
        "word,expected",
        [
            ("कृष्ण", "krishna"),  # अंतिम inherent 'a' हट जाता है
            # phonetic output: ज(ba) ब(ba) ल(la) पु(pu) र(r)
            ("जबलपुर", "jabalpur"),
        ],
    )
    def test_known_words(self, h2e, word, expected):
        assert h2e.h2e_offline_transliterate_word(word) == expected

    def test_devanagari_digits_converted(self, h2e):
        result = h2e.h2e_offline_transliterate_word("२०२४")
        assert "2024" in result

    def test_unknown_chars_preserved(self, h2e):
        result = h2e.h2e_offline_transliterate_word("जबलपुर123")
        assert "123" in result


# =========================================================
# v3.13.0 — correction boundary, blocked keys, kh/gh/ph, संक्षेप
# =========================================================

import english_to_hindi_hybrid as e2h
import dict_block


def _temp_dict(tmp_path, monkeypatch, lines):
    (tmp_path / e2h.E2H_DICT_FILENAME).write_text(lines, encoding="utf-8")
    monkeypatch.setattr(e2h, "USER_DICT_DIR", str(tmp_path))
    monkeypatch.setattr(e2h, "SYSTEM_DICT_DIR", str(tmp_path / "none"))
    monkeypatch.setattr(dict_block, "BLOCK_FILE", str(tmp_path / "blocked.txt"))
    e2h._LOAD_CACHE["signature"] = None
    e2h._LOAD_CACHE["value"] = None


def _force_offline(monkeypatch):
    """v3.13.4 — टेस्ट हमेशा ऑफ़लाइन चलें (मशीन पर Google उपलब्ध हो तो भी)।"""
    monkeypatch.setattr(e2h, "offline_only_mode", lambda: True, raising=False)
    monkeypatch.setattr(e2h, "dict_online_mode", lambda: False, raising=False)
    monkeypatch.setattr(e2h, "online_transliteration_enabled", lambda: False, raising=False)


def test_correction_needs_word_boundary():
    assert e2h.e2h_offline_transliterate_word("bharat") == "भारत"
    assert e2h.e2h_offline_transliterate_word("bharatpur") == "भरतपुर"


def test_dict_hit_vs_fallback(tmp_path, monkeypatch):
    _temp_dict(tmp_path, monkeypatch, "Dixit=दीक्षित\n")
    assert e2h.translate("Dixit") == "दीक्षित"        # dictionary
    assert e2h.translate("Saxena") == "सक्सेना"       # fallback


def test_blocked_key_is_case_insensitive(tmp_path, monkeypatch):
    _temp_dict(tmp_path, monkeypatch, "Dixit=दीक्षित\n")
    _force_offline(monkeypatch)

    dict_block.block("E2H", "Dixit")                 # जैसा टाइप किया
    e2h._LOAD_CACHE["signature"] = None
    e2h._LOAD_CACHE["value"] = None

    assert e2h.translate("Dixit") != "दीक्षित"        # हटा हुआ शब्द लागू नहीं


def test_gh_default_is_ga():
    result = e2h.e2h_offline_transliterate_word("Ghanshyam")
    assert result and all("\u0900" <= ch <= "\u097F" for ch in result)
    assert result[0] in "गघ"                          # nukta (ग़) नहीं
    assert "ग़" not in result


def test_acronyms_stay_latin(tmp_path, monkeypatch):
    _temp_dict(tmp_path, monkeypatch, "")
    _force_offline(monkeypatch)
    assert e2h.translate("FIR") == "FIR"
    assert e2h.translate("IPC") == "IPC"
    assert e2h.translate("WP") == "WP"


def test_acronym_from_dictionary(tmp_path, monkeypatch):
    _temp_dict(tmp_path, monkeypatch, "FIR=प्रथम सूचना रिपोर्ट\n")
    assert e2h.translate("FIR") == "प्रथम सूचना रिपोर्ट"


import os  # v3.15.2 — मोड मार्कर के लिए

# ------------------------------------------------------------
# v3.15.2 — E2H के तीन मोड: Online अनुवाद / Dict+Online लिप्यंतरण / Dict+Offline
# ------------------------------------------------------------
def _set_mode(marker_name):
    path = os.path.join(e2h.USER_DATA_DIR, marker_name)
    with open(path, "w", encoding="utf-8"):
        pass
    return path


def _clear_modes():
    for name in ("transliteration_mode", "dict_online_mode", "offline_mode"):
        path = os.path.join(e2h.USER_DATA_DIR, name)
        if os.path.exists(path):
            os.remove(path)


def test_e2h_online_mode_translates(monkeypatch):
    """मोड 1 — Online: डिक्शनरी skip, Google अनुवाद।"""
    _clear_modes()
    _set_mode("transliteration_mode")
    monkeypatch.setattr(e2h, "google_translate_text", lambda text: "पानी")

    result, _unknown = e2h.translate_with_meta("water")
    assert "पानी" in result


def test_e2h_dict_online_transliterates(monkeypatch):
    """मोड 2 — डिक्शनरी + ऑनलाइन: बचे शब्दों का लिप्यंतरण।"""
    _clear_modes()
    _set_mode("dict_online_mode")
    called = {"batch": 0}

    def fake_batch(words):
        called["batch"] += 1
        return ["आरव" for _ in words]

    monkeypatch.setattr(e2h, "google_transliterate_batch", fake_batch)

    result, _unknown = e2h.translate_with_meta("aarav")
    assert called["batch"] >= 1, "डिक्शनरी + ऑनलाइन में लिप्यंतरण कॉल चाहिए"
    assert "आरव" in result


def test_e2h_dict_offline_no_network(monkeypatch):
    """मोड 3 — डिक्शनरी + ऑफलाइन: कोई नेटवर्क कॉल नहीं।"""
    _clear_modes()

    def no_network(*_a, **_k):
        raise AssertionError("ऑफलाइन मोड में नेटवर्क नहीं होना चाहिए")

    monkeypatch.setattr(e2h, "google_transliterate_batch", no_network)
    monkeypatch.setattr(e2h, "google_translate_text", no_network)

    result, _unknown = e2h.translate_with_meta("aarav")
    assert result.strip()


# ------------------------------------------------------------
# v3.15.5 — E2H: अंग्रेज़ी विराम-चिह्न वाले शब्द
# ------------------------------------------------------------
def test_e2h_word_with_period():
    assert e2h.translate("bye.").strip()


def test_e2h_word_in_brackets():
    assert e2h.translate("(bye)").strip()


# ------------------------------------------------------------
# v3.15.6 — अंत का "ा" सिर्फ़ व्यंजन पर; स्वर के बाद "a" = "आ"
# ------------------------------------------------------------
@pytest.mark.parametrize(
    "source, hindi, expected",
    [
        ("Adharkhua", "अधरखुआ", "अधरखुआ"),
        ("Mahua", "महुआ", "महुआ"),
        ("Kua", "कुआ", "कुआ"),
        ("Bua", "बुआ", "बुआ"),
        ("Kansa", "कंस", "कंसा"),
        ("Kamla", "कमला", "कमला"),
    ],
)
def test_fix_final_a_only_after_consonant(source, hindi, expected):
    assert e2h.fix_final_a(source, hindi) == expected


@pytest.mark.parametrize(
    "word, expected",
    [
        ("Adharkhua", "अधरखुआ"),
        ("Mahua", "महुआ"),
        ("Kua", "कुआ"),
        ("Bua", "बुआ"),
        ("Kansa", "कंसा"),
        ("Kamla", "कमला"),
    ],
)
def test_offline_transliteration_final_a_vowel(word, expected):
    assert e2h.e2h_offline_transliterate_word(word) == expected
