"""Dictionary Manager का module import होकर चले — बिना display के।

v3.8.93 में module-level `USER_DATA_DIR` जैसा नाम गायब था, जिससे ऐप खुलता ही नहीं था।
यह टेस्ट ऐसा कोई भी module-स्तरीय नाम पकड़ लेगा।
"""

import os
import subprocess
import sys
import textwrap

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STABLE = os.path.join(REPO, "stable")

STUB = textwrap.dedent(
    '''
    import sys, types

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


    for name in ("Gtk", "Gdk", "GLib", "Pango", "Gio", "GdkPixbuf"):
        setattr(repo, name, _Mod())

    gi.repository = repo
    sys.modules["gi"] = gi
    sys.modules["gi.repository"] = repo
    '''
)


def test_manager_module_imports(tmp_path):
    stub_dir = tmp_path / "stub"
    stub_dir.mkdir()
    (stub_dir / "gi_stub.py").write_text(STUB, encoding="utf-8")

    code = (
        "import gi_stub\n"
        "import smart_dictionary_manager as m\n"
        "assert len(m.EN_TEXT) > 20\n"
        "print('ok')\n"
    )

    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join([str(stub_dir), STABLE])

    result = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True, text=True, env=env, timeout=60,
    )

    assert result.returncode == 0, result.stderr[-800:]
    assert "ok" in result.stdout


def test_manager_uses_only_its_own_methods():
    """Manager में Dashboard वाले मेथड (जैसे set_status) न आ जाएँ — v3.8.97 में यही चूक हुई थी।"""
    path = os.path.join(STABLE, "smart_dictionary_manager.py")
    source = open(path, encoding="utf-8").read()

    forbidden = ("self.set_status(", "self.reload_dictionary(", "self.mode_summary(")
    for name in forbidden:
        assert name not in source, f"Manager में Dashboard का मेथड: {name}"
