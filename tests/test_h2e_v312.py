"""v3.12.0 — क्ष cluster, nukta/ZWNJ, glide (य), आ, word-boundary सुधार।"""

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
