"""हर self.xxx() का मेथड मौजूद हो — बिना display के भी जाँच हो जाए।

v3.8.55 और v3.8.68 में कोड हटाते समय कुछ मेथड अनजाने में हट गए थे और
ऐप खुलते ही रुक गया था। यह टेस्ट उसी गलती को दोबारा होने से रोकता है।
"""

import io
import os
import re

APP_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "stable",
    "dm_office_app.py",
)

# GTK/GObject से मिले मेथड — इनकी घोषणा हमारी फ़ाइल में नहीं होती
GTK_METHODS = {
    "add", "add_events", "add_button", "begin_move_drag", "close", "connect",
    "destroy", "get_content_area", "get_focus", "get_toplevel", "get_window",
    "iconify", "is_maximized", "maximize", "move", "present", "remove", "resize",
    "run", "set_decorated", "set_default_size", "set_icon_from_file",
    "set_keep_above", "set_modal", "set_position", "set_resizable",
    "set_size_request", "set_title", "set_wmclass", "show_all", "unmaximize",
    "set_border_width",
    "get_style_context", "add_class", "remove_class", "get_realized", "realize",
}


def test_every_self_call_has_a_method():
    source = io.open(APP_PATH, encoding="utf-8").read()
    # v3.16.0 — BatchDialog जैसी अलग क्लासेस के अपने attribute होंगे;
    # यह जाँच सिर्फ़ Dashboard विंडो के लिए है।
    marker = "class Dashboard(Gtk.Window):"
    if marker in source:
        source = source.split(marker, 1)[1]

    defined = set(re.findall(r"^    def (\w+)\(", source, re.M))
    called = set(re.findall(r"self\.(\w+)\(", source))

    missing = sorted(
        name for name in called
        if name not in defined and name not in GTK_METHODS
    )

    assert not missing, "ये मेथड गायब हैं: " + ", ".join(missing)


def test_glib_is_imported_where_used():
    """GLib जहाँ इस्तेमाल हो, वहाँ import भी हो — v3.8.86 में यही चूक हुई थी।"""
    base = os.path.dirname(APP_PATH)
    for name in ("dm_office_app.py", "smart_dictionary_manager.py"):
        path = os.path.join(base, name)
        source = io.open(path, encoding="utf-8").read()
        if "GLib." not in source:
            continue
        assert "GLib" in source.split("\n\n")[0] or "import" in source, name
        imported = re.search(r"from gi\.repository import[^\n]*GLib", source)
        assert imported, f"{name}: GLib इस्तेमाल हो रहा है पर import नहीं"
