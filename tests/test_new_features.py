"""v3.16.0–v3.18.0 की नई सुविधाओं की वायरिंग की जाँच।

GUI यहाँ खुल नहीं सकता, पर यह पक्का होता है कि:
  * नए module मौजूद हैं और import होते हैं
  * ऐप/मैनेजर में बटन वाले मेथड गायब नहीं हैं
  * package में नई फ़ाइलें जाती हैं
"""

import io
import os
import re
import sys

import pytest

from conftest import PROJECT_DIR, STABLE_DIR

sys.path.insert(0, str(STABLE_DIR))

APP_PATH = os.path.join(str(STABLE_DIR), "dm_office_app.py")
MANAGER_PATH = os.path.join(str(STABLE_DIR), "smart_dictionary_manager.py")


def _source(path):
    return io.open(path, encoding="utf-8").read()


@pytest.fixture(scope="module")
def app_module():
    return pytest.importorskip("dm_office_app")


@pytest.fixture(scope="module")
def manager_module():
    return pytest.importorskip("smart_dictionary_manager")


# ---------------------------------------------------------
# Modules
# ---------------------------------------------------------
def test_new_modules_importable():
    for name in ("batch_translate", "translation_history", "dict_tools", "batch_cli"):
        assert (STABLE_DIR / f"{name}.py").is_file(), name


def test_app_exposes_batch_dialog(app_module):
    assert hasattr(app_module, "BatchDialog")


@pytest.mark.parametrize("key", [
    "batch", "batch_title", "batch_column", "batch_preview", "batch_run",
    "history", "history_title", "history_empty", "history_search",
    "clipboard_watch", "clipboard_watch_sub",
])
def test_new_strings_present(app_module, key):
    assert key in app_module.STRINGS
    assert app_module.STRINGS[key].get("hi") and app_module.STRINGS[key].get("en")


# ---------------------------------------------------------
# Dashboard methods
# ---------------------------------------------------------
@pytest.mark.parametrize("name", [
    "batch_translator", "on_batch_translate", "get_output_text", "record_history",
    "on_history_popover", "fill_history_list", "on_history_star",
    "on_history_row_activated", "on_history_clear",
    "clipboard_watch_enabled", "set_clipboard_watch", "start_clipboard_watch",
    "on_clipboard_changed", "_on_popover_clipboard",
])
def test_dashboard_has_method(app_module, name):
    assert hasattr(app_module.Dashboard, name), name


def test_clipboard_watch_marker_defined(app_module):
    assert app_module.CLIPBOARD_WATCH_MARKER.endswith("clipboard_watch")


def test_history_saved_after_translation():
    """_apply_translation में history hook लगा हो।"""
    source = _source(APP_PATH)
    block = source.split("def _apply_translation", 1)[1].split("def ", 1)[0]
    assert "self.record_history(" in block


def test_clipboard_watch_starts_at_startup():
    source = _source(APP_PATH)
    block = source.split("def _deferred_startup", 1)[1].split("def ", 1)[0]
    assert "start_clipboard_watch()" in block


# ---------------------------------------------------------
# Manager methods
# ---------------------------------------------------------
@pytest.mark.parametrize("name", [
    "on_redo", "on_find_replace", "on_statistics", "on_export_csv",
])
def test_manager_has_method(manager_module, name):
    assert hasattr(manager_module.DictionaryPanel, name), name


def test_manager_redo_stack_initialised():
    assert "self.redo_stack = []" in _source(MANAGER_PATH)


def test_undo_pushes_to_redo():
    source = _source(MANAGER_PATH)
    block = source.split("def on_undo", 1)[1].split("def on_redo", 1)[0]
    assert "self.redo_stack.append(" in block


# ---------------------------------------------------------
# Packaging
# ---------------------------------------------------------
def test_build_deb_ships_new_modules():
    build = io.open(os.path.join(str(PROJECT_DIR), "packaging", "build-deb.sh"),
                    encoding="utf-8").read()
    for name in ("batch_translate.py", "translation_history.py", "dict_tools.py", "batch_cli.py"):
        assert name in build, name
    assert "dm-office-tools-batch" in build


def test_batch_cli_wrapper_exists():
    path = os.path.join(str(PROJECT_DIR), "packaging", "usr", "bin", "dm-office-tools-batch")
    assert os.path.isfile(path)
    assert "batch_cli.py" in io.open(path, encoding="utf-8").read()
