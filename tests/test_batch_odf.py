"""ODT / ODS अनुवाद के tests (v3.17.0)।"""

import os
import shutil
import sys

import pytest

from conftest import STABLE_DIR

sys.path.insert(0, str(STABLE_DIR))

import batch_translate as bt  # noqa: E402

odf = pytest.importorskip("odf")


def fake_translate(text):
    return "हिं." + text


def _write_odt(path, lines):
    from odf.opendocument import OpenDocumentText
    from odf.text import P

    document = OpenDocumentText()
    for line in lines:
        document.text.addElement(P(text=line))
    document.save(str(path))
    return path


def _read_odt(path):
    from odf import teletype
    from odf.opendocument import load
    from odf.text import P

    return [teletype.extractText(p) for p in load(str(path)).getElementsByType(P)]


def _write_ods(path, rows):
    from odf.opendocument import OpenDocumentSpreadsheet
    from odf.table import Table, TableCell, TableRow
    from odf.text import P

    sheet = OpenDocumentSpreadsheet()
    table = Table(name="Sheet1")
    for values in rows:
        row = TableRow()
        for value in values:
            cell = TableCell(valuetype="string")
            cell.addElement(P(text=value))
            row.addElement(cell)
        table.addElement(row)
    sheet.spreadsheet.addElement(table)
    sheet.save(str(path))
    return path


def _read_ods(path):
    from odf import teletype
    from odf.opendocument import load
    from odf.table import TableCell, TableRow

    rows = []
    for row in load(str(path)).getElementsByType(TableRow):
        rows.append([teletype.extractText(c) for c in row.getElementsByType(TableCell)])
    return rows


# ---------------------------------------------------------
# रास्ता चुनना
# ---------------------------------------------------------
def test_backend_is_odfpy_here():
    assert bt.odf_backend() in ("odfpy", "soffice", None)


def test_available_formats_include_odt_ods():
    formats = bt.available_formats()
    assert ".odt" in formats and ".ods" in formats


def test_extensions_listed():
    assert ".odt" in bt.SUPPORTED_EXTENSIONS
    assert ".ods" in bt.SUPPORTED_EXTENSIONS


# ---------------------------------------------------------
# ODT
# ---------------------------------------------------------
def test_odt_paragraphs_translated(tmp_path):
    src = _write_odt(tmp_path / "letter.odt", ["Hello", "12345", "World"])
    dst = tmp_path / "out.odt"

    report = bt.translate_file(str(src), str(dst), fake_translate)

    assert _read_odt(dst) == ["हिं.Hello", "12345", "हिं.World"]
    assert report.cells_translated == 2
    assert report.cells_skipped == 1        # संख्या छूटी
    assert os.path.isfile(dst)


def test_odt_source_untouched(tmp_path):
    src = _write_odt(tmp_path / "letter.odt", ["Hello"])
    before = src.read_bytes()

    bt.translate_file(str(src), str(tmp_path / "out.odt"), fake_translate)

    assert src.read_bytes() == before


def test_odt_preview_writes_nothing(tmp_path):
    src = _write_odt(tmp_path / "letter.odt", ["Hello", "World", "Third"])

    report = bt.translate_file(str(src), None, fake_translate, max_rows=2)

    assert report.output is None
    assert len(report.samples) == 2


# ---------------------------------------------------------
# ODS
# ---------------------------------------------------------
def test_ods_column_by_header(tmp_path):
    src = _write_ods(tmp_path / "list.ods",
                     [["name", "district"], ["Ram", "Patna"], ["Sita", "Gaya"]])
    dst = tmp_path / "out.ods"

    report = bt.translate_file(str(src), str(dst), fake_translate, column="name")

    assert _read_ods(dst) == [
        ["name", "district"],
        ["हिं.Ram", "Patna"],
        ["हिं.Sita", "Gaya"],
    ]
    assert report.cells_translated == 2


def test_ods_all_cells(tmp_path):
    src = _write_ods(tmp_path / "list.ods", [["name"], ["Ram"], ["Sita"]])
    dst = tmp_path / "out.ods"

    bt.translate_file(str(src), str(dst), fake_translate)

    assert _read_ods(dst) == [["name"], ["हिं.Ram"], ["हिं.Sita"]]


def test_ods_header_never_translated(tmp_path):
    src = _write_ods(tmp_path / "list.ods", [["नाम"], ["राम"]])
    dst = tmp_path / "out.ods"

    bt.translate_file(str(src), str(dst), fake_translate)

    assert _read_ods(dst)[0] == ["नाम"]


# ---------------------------------------------------------
# LibreOffice fallback (odfpy न हो तो)
# ---------------------------------------------------------
@pytest.mark.skipif(
    not (shutil.which("soffice") or shutil.which("libreoffice")),
    reason="LibreOffice इस मशीन पर नहीं है",
)
def test_odt_without_odfpy_uses_libreoffice(tmp_path, monkeypatch):
    src = _write_odt(tmp_path / "letter.odt", ["Hello", "World"])
    dst = tmp_path / "out.odt"

    def boom():
        raise ImportError("odfpy नहीं है")

    monkeypatch.setattr(bt, "_odf_imports", boom)

    report = bt.translate_file(str(src), str(dst), fake_translate)

    assert os.path.isfile(dst)
    assert any("LibreOffice" in note for note in report.notes)
    assert _read_odt(dst) == ["हिं.Hello", "हिं.World"]
