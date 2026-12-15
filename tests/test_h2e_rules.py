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

# =========================================================
# v3.12.x — क्ष cluster, nukta/ZWNJ normalization, नाम-सुरक्षा
# =========================================================

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "stable"))

import hindi_to_english_hybrid as h2e


def tr(word):
    return h2e.translate(word)


def test_ksh_cluster():
    assert tr("दीक्षित") == "Dikshit"
    assert tr("अक्षय") == "Akshay"


def test_no_default_x_rule():
    # "x" कहीं भी automatic नहीं होना चाहिए — Dixit सिर्फ़ dictionary से
    assert "x" not in tr("दीक्षित").lower()


def test_glide_ya_keeps_final_a():
    assert tr("आदित्य") == "Aditya"
    assert tr("सत्य") == "Satya"
    # पुराना व्यवहार बना रहे
    assert tr("विश्व") == "Vishw"


def test_aa_is_a():
    assert tr("आशा") == "Asha"
    assert tr("आनंद") == "Anand"


def test_nukta_decomposed_and_precomposed():
    assert h2e.normalize_text("फ\u093c") == h2e.normalize_text("फ़")
    assert tr("फ\u093c") == tr("फ़")


def test_nukta_ya():
    assert tr("य़") == "Y"
    assert tr("\u095f") == "Y"          # precomposed य़


def test_zero_width_removed():
    assert h2e.normalize_text("दी\u200cक्षित") == "दीक्षित"


def test_word_boundary_replace():
    # "dipak" पूरे शब्द पर ही सुधरे, बड़े शब्द के बीच नहीं
    assert tr("दीपक") == "Deepak"
    assert tr("दीपकपुर") == "Deepakpur"
    assert h2e._h2e_transliterate_single("adipak") == "adipak"


# ---------------- v3.12.1 ----------------

def test_ksh_cluster_unit():
    units = h2e._h2e_units("क्षय")
    assert units[0]["ch"] == "क्ष"
    assert h2e.H2E_CONSONANTS["क्ष"] == "ksh"


def test_ksh_words():
    assert tr("दीक्षित") == "Dikshit"
    assert tr("अक्षय") == "Akshay"


def test_nukta_dictionary_lookup(tmp_path, monkeypatch):
    """dictionary में `फ़` है; इनपुट `फ + ़` से भी वही entry मिले।"""
    dict_dir = tmp_path / "dict"
    dict_dir.mkdir()
    (dict_dir / h2e.H2E_DICT_FILENAME).write_text("फ़=Ph\n", encoding="utf-8")

    monkeypatch.setattr(h2e, "USER_DICT_DIR", str(dict_dir))
    monkeypatch.setattr(h2e, "SYSTEM_DICT_DIR", str(tmp_path / "none"))
    h2e._LOAD_CACHE["signature"] = None
    h2e._LOAD_CACHE["value"] = None

    assert h2e.translate("फ\u093c") == "Ph"      # decomposed
    assert h2e.translate("फ़") == "Ph"           # precomposed


def test_nukta_offline_fallback(tmp_path, monkeypatch):
    """dictionary खाली हो तो भी दोनों रूप एक ही नतीजा दें।"""
    monkeypatch.setattr(h2e, "USER_DICT_DIR", str(tmp_path / "empty"))
    monkeypatch.setattr(h2e, "SYSTEM_DICT_DIR", str(tmp_path / "none"))
    h2e._LOAD_CACHE["signature"] = None
    h2e._LOAD_CACHE["value"] = None

    assert h2e.translate("फ\u093c") == h2e.translate("फ़")


def test_zwnj_input(tmp_path, monkeypatch):
    """ZWNJ वाला इनपुट साफ़ होकर सामान्य शब्द जैसा नतीजा दे।"""
    monkeypatch.setattr(h2e, "USER_DICT_DIR", str(tmp_path / "empty"))
    monkeypatch.setattr(h2e, "SYSTEM_DICT_DIR", str(tmp_path / "none"))
    h2e._LOAD_CACHE["signature"] = None
    h2e._LOAD_CACHE["value"] = None

    assert h2e.normalize_text("दी\u200cक्षित") == "दीक्षित"
    assert h2e.translate("दी\u200cक्षित") == h2e.translate("दीक्षित")


# ------------------------------------------------------------
# v3.15.2 — तीनों मोड अलग-अलग: Online / Dictionary+Online / Dictionary+Offline
# ------------------------------------------------------------
def _set_mode(marker_name):
    """USER_DATA_DIR में मोड मार्कर बनाएँ (conftest ने इसे tmp पर अलग रखा है)।"""
    path = os.path.join(h2e.USER_DATA_DIR, marker_name)
    with open(path, "w", encoding="utf-8"):
        pass
    return path


def _clear_modes():
    for name in ("transliteration_mode", "dict_online_mode", "offline_mode"):
        path = os.path.join(h2e.USER_DATA_DIR, name)
        if os.path.exists(path):
            os.remove(path)


def test_online_mode_uses_google_translation(monkeypatch):
    """मोड 1 — Online: डिक्शनरी skip, पूरा पाठ Google अनुवाद से।"""
    _clear_modes()
    _set_mode("transliteration_mode")

    calls = []

    def fake_translate(text, source, target, session=None, timeout=None):
        calls.append((text, source, target))
        return "Water", "fake"

    monkeypatch.setattr(h2e.translation_providers, "translate", fake_translate)
    monkeypatch.setattr(h2e, "google_cooldown_active", lambda: False)
    monkeypatch.setattr(h2e, "google_temporarily_disabled", False, raising=False)

    result, _unknown = h2e.translate_with_meta("पानी")
    assert calls, "Online मोड में Google अनुवाद कॉल होना चाहिए"
    assert result.strip() == "Water"


def test_dict_online_mode_transliterates_leftovers(monkeypatch):
    """मोड 2 — डिक्शनरी + ऑनलाइन: बचे शब्दों का लिप्यंतरण, अनुवाद नहीं।"""
    _clear_modes()
    _set_mode("dict_online_mode")

    def fail_translate(*_a, **_k):
        raise AssertionError("इस मोड में अनुवाद नहीं होना चाहिए")

    monkeypatch.setattr(h2e.translation_providers, "translate", fail_translate)
    monkeypatch.setattr(h2e, "google_transliterate_h2e", lambda text: "Pani")
    monkeypatch.setattr(h2e, "google_cooldown_active", lambda: False)
    monkeypatch.setattr(h2e, "google_temporarily_disabled", False, raising=False)

    result, unknown = h2e.translate_with_meta("पानी")
    assert result.strip() == "Pani"
    assert "Pani" in unknown, "ऑनलाइन लिप्यंतरण वाले शब्द लाल दिखने चाहिए"


def test_dict_offline_mode_never_calls_network(monkeypatch):
    """मोड 3 — डिक्शनरी + ऑफलाइन: कोई नेटवर्क कॉल नहीं।"""
    _clear_modes()

    def no_network(*_a, **_k):
        raise AssertionError("ऑफलाइन मोड में नेटवर्क नहीं होना चाहिए")

    monkeypatch.setattr(h2e.translation_providers, "translate", no_network)
    monkeypatch.setattr(h2e, "google_transliterate_h2e", no_network)
    monkeypatch.setattr(h2e, "_get_session", no_network)

    result, unknown = h2e.translate_with_meta("पानी")
    assert result.strip().lower() == "pani"
    assert "Pani" in unknown


def test_dict_online_falls_back_to_offline_when_online_fails(monkeypatch):
    """मोड 2 में ऑनलाइन लिप्यंतरण विफल हो तो ऑफलाइन fallback।"""
    _clear_modes()
    _set_mode("dict_online_mode")

    monkeypatch.setattr(h2e, "google_transliterate_h2e", lambda text: "")
    monkeypatch.setattr(h2e, "google_cooldown_active", lambda: False)
    monkeypatch.setattr(h2e, "google_temporarily_disabled", False, raising=False)

    result, _unknown = h2e.translate_with_meta("पानी")
    assert result.strip().lower() == "pani"


def test_google_transliterate_h2e_shapes_output(monkeypatch):
    """helper: Google gtx (dt=rm) से रोमन, Title Case में।"""
    class _Resp:
        def raise_for_status(self):
            return None

        def json(self):
            return [[["निर्भय", "nirbhay", None, "Nirbhay"]]]

    class _Session:
        def get(self, url, params=None, timeout=None):
            assert params["dt"] == "rm" and params["sl"] == "hi" and params["tl"] == "en"
            return _Resp()

    monkeypatch.setattr(h2e, "_get_session", lambda: _Session())
    assert h2e.google_transliterate_h2e("निर्भय") == "Nirbhay"


# ------------------------------------------------------------
# v3.15.4 — Auto-Capitalize बंद हो तो पूरा H2E आउटपुट lowercase
# ------------------------------------------------------------
def _cap_off(monkeypatch, off=True):
    """Auto-Capitalisation का मार्कर सेट करें।"""
    marker = os.path.join(h2e.USER_DATA_DIR, "option_cap_off")
    if off:
        with open(marker, "w", encoding="utf-8"):
            pass
    elif os.path.exists(marker):
        os.remove(marker)
    if hasattr(h2e, "CAP_OFF_MARKER"):
        monkeypatch.setattr(h2e, "CAP_OFF_MARKER", marker, raising=False)
    return marker


def test_cap_off_offline_transliteration_is_lowercase(monkeypatch):
    _clear_modes()
    _cap_off(monkeypatch, True)
    result, _unknown = h2e.translate_with_meta("पानी")
    assert result.strip() == "pani", result


def test_cap_off_dictionary_word_is_lowercase(monkeypatch, tmp_path):
    """डिक्शनरी में सहेजा बड़े अक्षर वाला शब्द भी छोटा हो जाए।"""
    _clear_modes()
    _cap_off(monkeypatch, True)

    dict_dir = tmp_path / "dict"
    dict_dir.mkdir()
    (dict_dir / "hindi_to_english_dictionary.txt").write_text(
        "दिल्ली=Delhi\n", encoding="utf-8"
    )

    monkeypatch.setattr(h2e, "USER_DICT_DIR", str(dict_dir), raising=False)
    monkeypatch.setattr(h2e, "SYSTEM_DICT_DIR", str(dict_dir), raising=False)
    monkeypatch.setattr(h2e, "_LOAD_CACHE", {"signature": None, "value": None}, raising=False)

    result, _unknown = h2e.translate_with_meta("दिल्ली")
    assert result.strip() == "delhi", result


def test_cap_off_online_transliteration_is_lowercase(monkeypatch):
    _clear_modes()
    _cap_off(monkeypatch, True)
    _set_mode("dict_online_mode")
    monkeypatch.setattr(h2e, "google_transliterate_h2e", lambda text: "Nirbhay")
    monkeypatch.setattr(h2e, "google_cooldown_active", lambda: False)
    monkeypatch.setattr(h2e, "google_temporarily_disabled", False, raising=False)

    result, _unknown = h2e.translate_with_meta("निर्भय")
    assert result.strip() == "nirbhay", result


def test_cap_on_still_capitalises(monkeypatch):
    """Auto-Capitalize चालू रहने पर पहला अक्षर बड़ा ही रहे।"""
    _clear_modes()
    _cap_off(monkeypatch, False)
    result, _unknown = h2e.translate_with_meta("पानी")
    assert result.strip() == "Pani", result


# ------------------------------------------------------------
# v3.15.5 — देवनागरी विराम-चिह्न (। ॥ ॰) के साथ dictionary मैचिंग
# ------------------------------------------------------------
@pytest.mark.parametrize("text", ["दिल्ली।", "दिल्ली॥", "दिल्ली,"])
def test_dictionary_matches_with_devanagari_punctuation(monkeypatch, tmp_path, text):
    """विराम-चिह्न लगा होने पर भी dictionary शब्द मिले और चिह्न बचे रहे।"""
    dict_dir = tmp_path / "dict"
    dict_dir.mkdir()
    (dict_dir / "hindi_to_english_dictionary.txt").write_text(
        "दिल्ली=Delhi\n", encoding="utf-8"
    )
    monkeypatch.setattr(h2e, "USER_DICT_DIR", str(dict_dir), raising=False)
    monkeypatch.setattr(h2e, "SYSTEM_DICT_DIR", str(dict_dir), raising=False)
    monkeypatch.setattr(h2e, "_LOAD_CACHE", {"signature": None, "value": None}, raising=False)

    result, _unknown = h2e.translate_with_meta(text)
    # dictionary मिली (dilli नहीं), और विराम-चिह्न जैसा था वैसा ही
    assert result.startswith(("Delhi", "delhi")), result
    assert result.endswith(text[-1]), result


def test_danda_alone_is_not_transliterated():
    """अकेला । या ॥ लिप्यंतरण/अनुवाद के लिए न जाए।"""
    assert h2e.translate("।").strip() in ("।", ".")
    assert h2e.translate("॥").strip() in ("॥", "..")
