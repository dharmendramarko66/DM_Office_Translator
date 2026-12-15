"""Dashboard की CSS में वे चीज़ें न हों जिन्हें GTK3 अस्वीकार करता है।

वरना पूरी stylesheet fail हो जाती है और App बिना रंग के खुलता है
(यही समस्या v3.4.0 में हुई थी)।
"""

import io
import os
import re

APP_FILE = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "stable",
    "dm_office_app.py",
)


def dashboard_css():
    """v3.14.0 — CSS अब build_css() से बनती है (दोनों थीम)।"""
    import importlib.util
    import sys

    spec = importlib.util.spec_from_file_location("_app_css_probe", APP_FILE)
    module = importlib.util.module_from_spec(spec)
    sys.modules["_app_css_probe"] = module
    try:
        spec.loader.exec_module(module)
    except ImportError as exc:            # GTK उपलब्ध न हो (headless CI)
        import pytest

        pytest.skip(f"GTK उपलब्ध नहीं: {exc}")

    parts = []
    for dark in (False, True):
        css = module.build_css(dark=dark, font_px=19)
        if isinstance(css, bytes):
            css = css.decode("utf-8")
        parts.append(css)
    return "\n".join(parts)


def test_no_multi_value_radius_or_padding():
    css = dashboard_css()
    offenders = []

    for declaration in css.split(";"):
        if ":" not in declaration:
            continue
        prop, value = declaration.split(":", 1)
        prop = prop.strip().splitlines()[-1].strip()
        value = value.strip().strip("}")
        # v3.15.1 — GTK3 `padding`/`margin` का shorthand (जैसे 10px 18px) स्वीकार करता है;
        # सिर्फ़ multi-value `border-radius` पर पूरी stylesheet fail होती है।
        if prop == "border-radius" and len(value.split()) > 1:
            offenders.append(f"{prop}: {value}")

    assert offenders == [], f"GTK3 अस्वीकार करेगा: {offenders}"


def test_gradients_are_valid_syntax():
    """v3.8.5 — आधुनिक थीम में gradient कई जगह हैं; सिर्फ़ syntax सही होनी चाहिए।"""
    css = dashboard_css()
    for block in re.findall(r"linear-gradient\(([^)]*)\)", css):
        assert block.strip(), "खाली linear-gradient()"
        assert "deg" in block or "to " in block, f"direction गायब: {block}"


def test_button_colours_have_background_image_none():
    """हर रंगीन button वर्ग में background-image: none होना चाहिए,
    वरना थीम का रंग ऊपर आ जाता है और पाठ अदृश्य हो जाता है।"""
    css = dashboard_css()
    for block in re.findall(r"button\.\w+\s*\{([^}]*)\}", css):
        # रंग दिखे इसके लिए या तो थीम का रंग हटाया हो, या gradient लगा हो
        assert (
            "background-image: none" in block
            or "linear-gradient" in block
            or "background-color" not in block
        )
