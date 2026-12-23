"""देवनागरी पाठ के धुँधलेपन के fixes के tests (v3.17.2)।

कारण: CSS में सबसे पहले "Inter" था (उसमें देवनागरी नहीं होती), और कई जगह
font-weight 700/800. जिन सिस्टम पर देवनागरी के लिए Lohit/Mangal जैसा
सिर्फ़-regular फ़ॉन्ट मिलता है, वहाँ GTK नक़ली bold बनाता है और हिंदी
धुँधली दिखती है।
"""

import io
import os
import re

import pytest

from conftest import PROJECT_DIR, STABLE_DIR

APP_PATH = os.path.join(str(STABLE_DIR), "dm_office_app.py")
MANAGER_PATH = os.path.join(str(STABLE_DIR), "smart_dictionary_manager.py")


def _source(path):
    return io.open(path, encoding="utf-8").read()


@pytest.fixture(scope="module")
def app_module():
    return pytest.importorskip("dm_office_app")


def _css(app_module, **kwargs):
    css = app_module.build_css(font_px=19, **kwargs)
    return css.decode("utf-8") if isinstance(css, bytes) else css


# ---------------------------------------------------------
# फ़ॉन्ट stack
# ---------------------------------------------------------
def test_devanagari_font_comes_first(app_module):
    stack = app_module.FONT_STACK
    assert stack.strip().startswith('"Noto Sans Devanagari"')
    for name in ("Noto Sans", "Lohit Devanagari", "Mangal", "Inter"):
        assert name in stack


def test_window_uses_the_stack(app_module):
    css = _css(app_module)
    assert "Noto Sans Devanagari" in css
    assert re.search(r"font-family:\s*\"Noto Sans Devanagari\"", css)


def test_manager_css_has_same_stack():
    source = _source(MANAGER_PATH)
    assert '"Noto Sans Devanagari"' in source
    assert '"Lohit Devanagari"' in source


def test_manager_css_stays_ascii():
    """MODERN_CSS bytes है — उसमें हिंदी अक्षर नहीं जा सकते।"""
    source = _source(MANAGER_PATH)
    block = source.split('MODERN_CSS = b"""', 1)[1].split('"""', 1)[0]
    assert block.isascii(), "MODERN_CSS में non-ASCII अक्षर हैं"


# ---------------------------------------------------------
# मोटा पाठ हल्का करना
# ---------------------------------------------------------
def test_bold_present_by_default(app_module):
    css = _css(app_module, dark=False)
    assert "font-weight: 700" in css or "font-weight: 800" in css


def test_no_bold_removes_heavy_weights(app_module):
    for dark in (False, True):
        css = _css(app_module, dark=dark, no_bold=True)
        assert not re.search(r"font-weight:\s*(700|800|900|bold)", css), dark
        assert "font-weight: 500" in css


def test_no_bold_setting_round_trip(app_module, monkeypatch, tmp_path):
    monkeypatch.setattr(app_module, "USER_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(
        app_module, "_write_setting",
        lambda name, value: _fake_write(tmp_path, name, value),
    )
    monkeypatch.setattr(
        app_module, "_read_setting",
        lambda name, default="": _fake_read(tmp_path, name, default),
    )

    assert app_module.no_bold_enabled() is False
    app_module.save_no_bold(True)
    assert app_module.no_bold_enabled() is True
    app_module.save_no_bold(False)
    assert app_module.no_bold_enabled() is False


def _fake_write(directory, name, value):
    path = os.path.join(str(directory), name)
    with io.open(path, "w", encoding="utf-8") as handle:
        handle.write(str(value))
    return path


def _fake_read(directory, name, default=""):
    path = os.path.join(str(directory), name)
    if not os.path.isfile(path):
        return default
    return io.open(path, encoding="utf-8").read()


# ---------------------------------------------------------
# Rendering
# ---------------------------------------------------------
def test_apply_font_rendering_exists_and_is_safe(app_module):
    assert hasattr(app_module, "apply_font_rendering")
    # display न हो तो भी नहीं फटे
    app_module.apply_font_rendering()


def test_rendering_runs_before_css():
    source = _source(APP_PATH)
    init_block = source.split("def __init__(self):", 1)[1]
    init_block = init_block.split("def ", 1)[0]
    assert "apply_font_rendering()" in init_block
    assert init_block.index("apply_font_rendering()") < init_block.index("apply_theme_css()")


def test_no_bold_state_used_in_theme(app_module):
    source = _source(APP_PATH)
    assert "no_bold=self.no_bold_state" in source
    assert hasattr(app_module.Dashboard, "_on_popover_no_bold")


def test_strings_for_no_bold(app_module):
    for key in ("no_bold", "no_bold_sub"):
        assert key in app_module.STRINGS
        assert app_module.STRINGS[key]["hi"] and app_module.STRINGS[key]["en"]
