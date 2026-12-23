"""Batch file translation के tests (v3.16.0) — बिना display, बिना network।"""

import io
import os
import sys

import pytest

from conftest import STABLE_DIR

sys.path.insert(0, str(STABLE_DIR))

import batch_translate as bt  # noqa: E402


def fake_translate(text):
    """सरल नक़ली अनुवाद: E2H में हर शब्द के आगे 'हिं.'"""
    return "हिं." + text


# ---------------------------------------------------------
# छोटे सहायक
# ---------------------------------------------------------
@pytest.mark.parametrize("value,expected", [
    ("Hello", True),
    ("नमस्ते", True),
    ("12345", False),
    ("12/03/2025", False),
    ("   ", False),
    ("", False),
    (None, False),
    ("—", False),
    ("A-12/3", True),
])
def test_is_translatable(value, expected):
    assert bt.is_translatable(value) is expected


@pytest.mark.parametrize("text,direction", [
    ("Hello world", "E2H"),
    ("नमस्ते दुनिया", "H2E"),
    ("", "E2H"),
])
def test_detect_direction(text, direction):
    assert bt.detect_direction(text) == direction


def test_available_formats_always_has_text_and_csv():
    formats = bt.available_formats()
    assert formats[".txt"] and formats[".csv"] and formats[".tsv"]


# ---------------------------------------------------------
# CSV
# ---------------------------------------------------------
def test_csv_column_by_header(tmp_path):
    src = tmp_path / "data.csv"
    src.write_text("name,district,remark\nRam,Patna,ok\nSita,Gaya,\n", encoding="utf-8")
    dst = tmp_path / "out.csv"

    report = bt.translate_file(str(src), str(dst), fake_translate, column="name")

    rows, _ = bt.read_table(str(dst))
    assert rows[0] == ["name", "district", "remark"]       # header जैसा था
    assert rows[1] == ["हिं.Ram", "Patna", "ok"]           # सिर्फ़ name बदला
    assert rows[2] == ["हिं.Sita", "Gaya", ""]
    assert report.cells_translated == 2
    assert os.path.isfile(dst)


def test_csv_all_cells_and_numbers_skipped(tmp_path):
    src = tmp_path / "data.csv"
    src.write_text("a,b\nHello,123\nWorld,45\n", encoding="utf-8")
    dst = tmp_path / "out.csv"

    report = bt.translate_file(str(src), str(dst), fake_translate)

    rows, _ = bt.read_table(str(dst))
    assert rows[1] == ["हिं.Hello", "123"]
    assert rows[2] == ["हिं.World", "45"]
    assert report.cells_translated == 2
    assert report.cells_skipped == 2      # दो संख्याएँ


def test_tsv_keeps_tab(tmp_path):
    src = tmp_path / "data.tsv"
    src.write_text("a\tb\nHello\tWorld\n", encoding="utf-8")
    dst = tmp_path / "out.tsv"

    bt.translate_file(str(src), str(dst), fake_translate)

    content = dst.read_text(encoding="utf-8-sig")
    assert "\t" in content
    assert "हिं.Hello" in content


def test_csv_output_is_utf8_sig(tmp_path):
    src = tmp_path / "d.csv"
    src.write_text("a\nHello\n", encoding="utf-8")
    dst = tmp_path / "out.csv"
    bt.translate_file(str(src), str(dst), fake_translate)
    assert dst.read_bytes().startswith(b"\xef\xbb\xbf")


# ---------------------------------------------------------
# TXT
# ---------------------------------------------------------
def test_txt_line_by_line(tmp_path):
    src = tmp_path / "note.txt"
    src.write_text("Hello\n\n12345\nWorld", encoding="utf-8")
    dst = tmp_path / "out.txt"

    report = bt.translate_file(str(src), str(dst), fake_translate)

    lines = dst.read_text(encoding="utf-8").split("\n")
    assert lines[0] == "हिं.Hello"
    assert lines[1] == ""              # खाली पंक्ति वैसी ही
    assert lines[2] == "12345"
    assert lines[3] == "हिं.World"
    assert report.cells_translated == 2


def test_preview_does_not_write(tmp_path):
    src = tmp_path / "note.txt"
    src.write_text("Hello\nWorld\nThird\n", encoding="utf-8")

    report = bt.translate_file(str(src), None, fake_translate, max_rows=2)

    assert report.output is None
    assert report.cells_translated == 2
    assert report.samples == [("Hello", "हिं.Hello"), ("World", "हिं.World")]


# ---------------------------------------------------------
# गड़बड़ के मामले
# ---------------------------------------------------------
def test_unsupported_extension_reports_error(tmp_path):
    src = tmp_path / "photo.png"
    src.write_bytes(b"x")
    report = bt.translate_file(str(src), str(tmp_path / "out.png"), fake_translate)
    assert report.errors and "समर्थित नहीं" in report.errors[0]


def test_missing_file_reports_error(tmp_path):
    report = bt.translate_file(str(tmp_path / "nope.csv"), None, fake_translate)
    assert report.errors


def test_translate_fn_failure_keeps_original(tmp_path):
    src = tmp_path / "d.csv"
    src.write_text("a\nHello\n", encoding="utf-8")
    dst = tmp_path / "out.csv"

    def broken(_text):
        raise RuntimeError("network down")

    report = bt.translate_file(str(src), str(dst), fake_translate if False else broken)

    rows, _ = bt.read_table(str(dst))
    assert rows[1] == ["Hello"]           # मूल पाठ बचा रहा
    assert report.errors and "network down" in report.errors[0]


def test_default_output_path_never_overwrites_source():
    path = bt.default_output_path("/tmp/report.csv", "E2H")
    assert path == "/tmp/report.e2h-translated.csv"
    assert path != "/tmp/report.csv"


def test_report_as_text_has_counts(tmp_path):
    src = tmp_path / "a.txt"
    src.write_text("Hello\n", encoding="utf-8")
    report = bt.translate_file(str(src), None, fake_translate)
    text = report.as_text()
    assert "कुल सेल: 1" in text and "अनुवादित: 1" in text


# ---------------------------------------------------------
# Excel / Word (अगर library मौजूद हो)
# ---------------------------------------------------------
def test_xlsx_column_translation(tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    workbook = openpyxl.Workbook()
    sheet = workbook.active
    sheet.append(["name", "district"])
    sheet.append(["Ram", "Patna"])
    sheet.append(["Sita", "Gaya"])
    src = tmp_path / "data.xlsx"
    workbook.save(src)
    dst = tmp_path / "out.xlsx"

    report = bt.translate_file(str(src), str(dst), fake_translate, column="name")

    result = openpyxl.load_workbook(dst).active
    assert result["A2"].value == "हिं.Ram"
    assert result["B2"].value == "Patna"        # दूसरा कॉलम अछूता
    assert result["A3"].value == "हिं.Sita"
    assert report.cells_translated == 2


def test_docx_paragraph_and_table(tmp_path):
    docx = pytest.importorskip("docx")
    document = docx.Document()
    document.add_paragraph("Hello")
    table = document.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "World"
    table.cell(0, 1).text = "12345"
    src = tmp_path / "letter.docx"
    document.save(src)
    dst = tmp_path / "out.docx"

    bt.translate_file(str(src), str(dst), fake_translate)

    result = docx.Document(str(dst))
    assert result.paragraphs[0].text == "हिं.Hello"
    assert result.tables[0].cell(0, 0).text == "हिं.World"
    assert result.tables[0].cell(0, 1).text == "12345"


def test_docx_keeps_original_untouched(tmp_path):
    docx = pytest.importorskip("docx")
    document = docx.Document()
    document.add_paragraph("Hello")
    src = tmp_path / "letter.docx"
    document.save(src)
    before = src.read_bytes()

    bt.translate_file(str(src), str(tmp_path / "out.docx"), fake_translate)

    assert src.read_bytes() == before
