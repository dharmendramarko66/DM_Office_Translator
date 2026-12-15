"""Shared pytest fixtures for SOHT engine tests."""

import importlib.util
import shutil
import sys
from pathlib import Path

import pytest

# v3.15.1 — CI पर PyGObject नहीं होता; तब हल्का `gi` स्टब लगाएँ,
# वरना GTK-आधारित मॉड्यूल import करने वाले टेस्ट collection में ही रुक जाते हैं।
def _install_gi_stub_if_missing():
    import types

    try:
        import gi  # noqa: F401

        return
    except ImportError:
        pass

    gi = types.ModuleType("gi")
    gi.require_version = lambda *a, **k: None
    repo = types.ModuleType("gi.repository")

    class _Any:
        def __init__(self, *a, **k):
            pass

        def __getattr__(self, name):
            return _Any()

        def __call__(self, *a, **k):
            return _Any()

    def _make_class(name):
        return type(name, (object,), {
            "__init__": lambda self, *a, **k: None,
            "__getattr__": lambda self, n: (lambda *a, **k: None),
        })

    class _Mod:
        def __init__(self):
            self._cache = {}

        def __getattr__(self, name):
            if name not in self._cache:
                self._cache[name] = _make_class(name) if name[:1].isupper() else _Any()
            return self._cache[name]

    for name in ("Gtk", "Gdk", "GLib", "Pango", "PangoCairo", "Gio", "GdkPixbuf"):
        setattr(repo, name, _Mod())

    gi.repository = repo
    sys.modules["gi"] = gi
    sys.modules["gi.repository"] = repo


_install_gi_stub_if_missing()

PROJECT_DIR = Path(__file__).resolve().parent.parent
STABLE_DIR = PROJECT_DIR / "stable"
PROJECT_DICT_DIR = PROJECT_DIR / "dictionary"

# ताकि engines का `from soht_version import ...` test में भी
# असली module से resolve हो।
sys.path.insert(0, str(STABLE_DIR))


def _load_module(filename, name):
    spec = importlib.util.spec_from_file_location(name, STABLE_DIR / filename)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="session")
def e2h():
    """English → Hindi engine module."""
    return _load_module("english_to_hindi_hybrid.py", "soht_e2h_under_test")


@pytest.fixture(scope="session")
def h2e():
    """Hindi → English engine module."""
    return _load_module("hindi_to_english_hybrid.py", "soht_h2e_under_test")


@pytest.fixture()
def dict_dir(tmp_path):
    """Project dictionaries की एक अलग copy — tests इसे mutate कर सकें।"""
    target = tmp_path / "dictionary"
    target.mkdir()
    for name in (
        "english_to_hindi_dictionary.txt",
        "hindi_to_english_dictionary.txt",
    ):
        shutil.copy(PROJECT_DICT_DIR / name, target / name)
    return target


@pytest.fixture()
def offline(monkeypatch):
    """Offline-only मोड — network calls बिल्कुल नहीं।"""
    monkeypatch.setenv("SOHT_OFFLINE", "1")


@pytest.fixture(autouse=True)
def isolate_user_modes(monkeypatch, tmp_path):
    """हर test को user की अपनी settings से अलग रखें।

    v3.0.5: अगर developer की मशीन पर Alt+T (Online mode) चालू है या
    SOHT_TRANSLIT environment variable सेट है, तो tests गलत तरीके से
    fail हो रहे थे। अब हर test खाली USER_DATA_DIR के साथ चलता है और
    SOHT_TRANSLIT हटा दिया जाता है — tests हमेशा एक जैसे चलेंगे।
    """
    monkeypatch.delenv("SOHT_TRANSLIT", raising=False)

    for module_name in ("soht_e2h_under_test", "soht_h2e_under_test"):
        module = sys.modules.get(module_name)
        if module is not None:
            monkeypatch.setattr(
                module, "USER_DATA_DIR", str(tmp_path), raising=False
            )

    # v3.13.4 — सीधे import किए गए modules भी user की settings से अलग रहें।
    # (test_h2e_rules.py `importorskip("hindi_to_english_hybrid")` करता है,
    #  इसलिए वहाँ ऊपर वाला fixture लागू नहीं होता था।)
    for module_name in (
        "hindi_to_english_hybrid",
        "english_to_hindi_hybrid",
        "text_options",
        "dict_block",
    ):
        module = sys.modules.get(module_name)
        if module is None:
            continue

        monkeypatch.setattr(module, "USER_DATA_DIR", str(tmp_path), raising=False)
        if hasattr(module, "USER_DICT_DIR"):
            monkeypatch.setattr(
                module, "USER_DICT_DIR", str(tmp_path / "dictionary"), raising=False
            )
        if hasattr(module, "SYSTEM_DICT_DIR"):
            monkeypatch.setattr(
                module, "SYSTEM_DICT_DIR", str(tmp_path / "no_system"), raising=False
            )
        if hasattr(module, "BLOCK_FILE"):
            monkeypatch.setattr(
                module, "BLOCK_FILE", str(tmp_path / "blocked_words.txt"), raising=False
            )
        if hasattr(module, "CAP_OFF_MARKER"):
            monkeypatch.setattr(
                module, "CAP_OFF_MARKER", str(tmp_path / "option_cap_off"), raising=False
            )
        if hasattr(module, "SPACE_OFF_MARKER"):
            monkeypatch.setattr(
                module, "SPACE_OFF_MARKER", str(tmp_path / "option_space_off"), raising=False
            )
        cache = getattr(module, "_LOAD_CACHE", None)
        if isinstance(cache, dict):
            cache["signature"] = None
            cache["value"] = None
