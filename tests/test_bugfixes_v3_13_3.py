"""v3.13.3 बगफिक्स के लिए यूनिट टेस्ट।"""

import os
import re
import time
from pathlib import Path

import pytest

import dict_block
import dictionary_mirror
import smart_dictionary_manager as sdm
import translation_providers as tp

PROJECT_DIR = Path(__file__).resolve().parent.parent


class _FakeResp:
    def __init__(self, json_data, status_code=200, text=""):
        self._json = json_data
        self.status_code = status_code
        self.text = text

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")

    def json(self):
        return self._json


class _FakeSession:
    def __init__(self, handler):
        self._handler = handler
        self.calls = []

    def get(self, url, params=None, timeout=None, headers=None):
        self.calls.append((url, params))
        return self._handler(url, params)


def test_mymemory_rejects_quota_warning_on_http_200():
    sess = _FakeSession(
        lambda url, params: _FakeResp(
            {
                "responseStatus": 200,
                "responseData": {
                    "translatedText": (
                        "MYMEMORY WARNING: YOU USED ALL AVAILABLE FREE "
                        "TRANSLATIONS FOR TODAY."
                    )
                },
            }
        )
    )
    with pytest.raises(RuntimeError):
        tp.mymemory("Court order", "en", "hi", sess, timeout=2)


def test_mymemory_rejects_non_200_response_status():
    sess = _FakeSession(
        lambda url, params: _FakeResp(
            {
                "responseStatus": 429,
                "responseData": {"translatedText": "कुछ भी"},
            },
            status_code=200,
        )
    )
    with pytest.raises(RuntimeError):
        tp.mymemory("Court order", "en", "hi", sess, timeout=2)


def test_mymemory_chunks_long_text():
    long_text = " ".join(["District Court Jabalpur"] * 40)  # > 900 chars
    sess = _FakeSession(
        lambda url, params: _FakeResp(
            {
                "responseStatus": 200,
                "responseData": {"translatedText": f"OK({len(params['q'])})"},
            }
        )
    )
    out = tp.mymemory(long_text, "en", "hi", sess, timeout=2)
    assert len(sess.calls) >= 2
    assert all(len(params["q"]) <= tp.MYMEMORY_MAX_CHARS for _, params in sess.calls)
    assert "OK(" in out


def test_load_pairs_strips_utf8_bom(tmp_path):
    dict_file = tmp_path / "bom_dict.txt"
    dict_file.write_bytes("\ufeffcourt=न्यायालय\njudge=न्यायाधीश\n".encode("utf-8"))

    sdm_data = sdm.load_pairs(str(dict_file))
    mirror_data = dictionary_mirror.load_pairs(str(dict_file))

    assert "court" in sdm_data and sdm_data["court"] == "न्यायालय"
    assert "\ufeffcourt" not in sdm_data
    assert "court" in mirror_data and mirror_data["court"] == "न्यायालय"


def test_write_pairs_rejects_equals_in_key_without_corrupting_existing(tmp_path):
    dict_file = tmp_path / "e2h.txt"
    dict_file.write_text("court=न्यायालय\n", encoding="utf-8")

    with pytest.raises(ValueError):
        sdm.write_pairs(str(dict_file), {"bad=key": "गलत"})

    # पुरानी फ़ाइल सुरक्षित रहनी चाहिए
    assert sdm.load_pairs(str(dict_file)) == {"court": "न्यायालय"}


def test_backup_and_restore_include_blocked_words(tmp_path):
    dict_dir = tmp_path / "dictionary"
    data_dir = tmp_path / "data"
    dict_dir.mkdir()
    data_dir.mkdir()

    (dict_dir / sdm.E2H_FILENAME).write_text("court=न्यायालय\n", encoding="utf-8")
    (dict_dir / sdm.H2E_FILENAME).write_text("न्यायालय=Court\n", encoding="utf-8")
    (dict_dir / sdm.BLOCKED_FILENAME).write_text("E2H\toldword\n", encoding="utf-8")

    backup_zip = sdm.create_backup(str(dict_dir), str(data_dir), tag="test")

    # हटाएँ और फिर रिस्टोर करें
    (dict_dir / sdm.BLOCKED_FILENAME).unlink()
    restored = sdm.restore_backup(backup_zip, str(dict_dir))

    assert sdm.BLOCKED_FILENAME in restored
    assert "oldword" in (dict_dir / sdm.BLOCKED_FILENAME).read_text(encoding="utf-8")


def test_dict_block_atomic_save(tmp_path, monkeypatch):
    block_path = tmp_path / "dictionary" / "blocked_words.txt"
    monkeypatch.setattr(dict_block, "BLOCK_FILE", str(block_path))

    dict_block.block("E2H", "badword")
    assert "badword" in dict_block.blocked_keys("E2H")
    dict_block.unblock("E2H", "badword")
    assert "badword" not in dict_block.blocked_keys("E2H")


def test_translate_with_meta_returns_local_unknown_words(e2h, h2e, offline):
    res_e2h, unk_e2h = e2h.translate_with_meta("Zyxqwert")
    assert res_e2h is not None
    assert isinstance(unk_e2h, list)

    res_h2e, unk_h2e = h2e.translate_with_meta("ज़्य्क्सवर्ट")
    assert res_h2e is not None
    assert isinstance(unk_h2e, list)


def test_h2e_recovers_after_cooldown_expires(h2e, monkeypatch, tmp_path):
    cooldown_file = tmp_path / "google_failure_until"
    # बीता हुआ समय लिखें (cooldown समाप्त)
    cooldown_file.write_text(str(time.time() - 60), encoding="utf-8")
    monkeypatch.setattr(h2e, "GOOGLE_FAILURE_FILE", str(cooldown_file))
    monkeypatch.setattr(h2e, "google_temporarily_disabled", True)
    monkeypatch.setenv("SOHT_OFFLINE", "1")

    h2e.translate_with_meta("नमस्ते")
    assert h2e.google_temporarily_disabled is False


def test_app_pango_escape_and_print_fixes():
    app_src = (PROJECT_DIR / "stable" / "dm_office_app.py").read_text(encoding="utf-8")
    assert "GLib.markup_escape_text" in app_src
    assert "PangoCairo" in app_src
    assert 'operation.connect("begin-print"' in app_src
    assert "contextlib.redirect_stdout" not in app_src


def test_packaging_scripts_hardened():
    postrm = (PROJECT_DIR / "packaging" / "DEBIAN" / "postrm").read_text(encoding="utf-8")
    assert "remove|purge)" in postrm
    assert "@as []" in postrm

    build_deb = (PROJECT_DIR / "packaging" / "build-deb.sh").read_text(encoding="utf-8")
    assert "dm-office-tools-shortcuts" in build_deb.split("chmod 755")[1]

    shortcuts_bin = PROJECT_DIR / "packaging" / "usr" / "bin" / "dm-office-tools-shortcuts"
    assert os.access(shortcuts_bin, os.X_OK)
