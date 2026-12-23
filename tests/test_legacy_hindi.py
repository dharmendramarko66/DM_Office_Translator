"""पुराने नॉन-यूनिकोड फ़ॉन्ट (Kruti Dev 010) की पहचान और बदलाव के tests (v3.17.1)।"""

import io
import sys
import zipfile

import pytest

from conftest import STABLE_DIR

sys.path.insert(0, str(STABLE_DIR))

import batch_translate as bt  # noqa: E402
import legacy_hindi as lh  # noqa: E402

KRUTI_LINE = "esjk uke jke gSA"
HINDI_LINE = "मेरा नाम राम है।"


# ---------------------------------------------------------
# बदलाव
# ---------------------------------------------------------
def test_engine_available():
    assert lh.available()


@pytest.mark.parametrize("kruti,hindi", [
    ("esjk uke jke gSA", "मेरा नाम राम है।"),
    ("izfr]", "प्रति,"),
    ("ftyk", "जिला"),
    ("U;k;k/kh”k", "न्यायाधीश"),
    ("tcyiqj e-iz-", "जबलपुर म.प्र."),
    ("Jheku", "श्रीमान"),
])
def test_to_unicode_known_pairs(kruti, hindi):
    assert lh.to_unicode(kruti) == hindi


def test_unicode_text_is_not_touched():
    assert lh.to_unicode(HINDI_LINE) == HINDI_LINE


def test_empty_text():
    assert lh.to_unicode("") == ""
    assert lh.to_unicode(None) is None


# ---------------------------------------------------------
# पहचान
# ---------------------------------------------------------
@pytest.mark.parametrize("text,kind", [
    ("esjk uke jke gSA", "kruti"),
    ("मेरा नाम राम है।", "unicode"),
    ("Hello world this is English text", "english"),
])
def test_detect(text, kind):
    assert lh.detect(text) == kind


def test_is_legacy_text():
    assert lh.is_legacy_text(KRUTI_LINE) is True
    assert lh.is_legacy_text(HINDI_LINE) is False
    assert lh.is_legacy_text("Hello world") is False


def test_legacy_font_names():
    assert lh.is_legacy_font_name("Kruti Dev 010")
    assert lh.is_legacy_font_name("DevLys 010")
    assert not lh.is_legacy_font_name("Noto Sans Devanagari")


def test_document_fonts_from_zip(tmp_path):
    path = tmp_path / "fake.odt"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(
            "content.xml",
            '<office:document><style:font-name="Kruti Dev 010"/>'
            '<style:font-name="Liberation Serif"/></office:document>',
        )
    fonts = lh.document_fonts(str(path))
    assert "Kruti Dev 010" in fonts
    assert "Liberation Serif" in fonts


def test_is_legacy_document_by_font(tmp_path):
    path = tmp_path / "fake.docx"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(
            "word/document.xml",
            '<w:document><w:rFonts w:ascii="Kruti Dev 010"/></w:document>',
        )
    assert lh.is_legacy_document(str(path)) is True


def test_is_legacy_document_by_text(tmp_path):
    legacy_file = tmp_path / "old.txt"
    legacy_file.write_text(KRUTI_LINE, encoding="utf-8")
    assert lh.is_legacy_document(str(legacy_file)) is True

    plain = tmp_path / "new.txt"
    plain.write_text(HINDI_LINE, encoding="utf-8")
    assert lh.is_legacy_document(str(plain)) is False

    english = tmp_path / "en.txt"
    english.write_text("Hello world, this is a normal English file.", encoding="utf-8")
    assert lh.is_legacy_document(str(english)) is False


# ---------------------------------------------------------
# Batch में जुड़ाव
# ---------------------------------------------------------
def test_batch_converts_before_translating(tmp_path):
    source = tmp_path / "old.txt"
    source.write_text(KRUTI_LINE, encoding="utf-8")
    target = tmp_path / "out.txt"

    seen = []

    def recorder(text):
        seen.append(text)
        return "EN:" + text

    report = bt.translate_file(str(source), str(target), recorder, direction="H2E")

    assert seen and seen[0] == HINDI_LINE          # इंजन को यूनिकोड हिंदी मिली
    assert "EN:" + HINDI_LINE in target.read_text(encoding="utf-8")
    assert any("Kruti" in note for note in report.notes)


def test_batch_legacy_off_keeps_original(tmp_path):
    source = tmp_path / "old.txt"
    source.write_text(KRUTI_LINE, encoding="utf-8")
    target = tmp_path / "out.txt"

    seen = []

    def recorder(text):
        seen.append(text)
        return text

    bt.translate_file(str(source), str(target), recorder, direction="H2E", legacy=False)

    assert seen == [KRUTI_LINE]


def test_batch_warns_on_wrong_direction(tmp_path):
    source = tmp_path / "old.txt"
    source.write_text(KRUTI_LINE, encoding="utf-8")

    report = bt.translate_file(str(source), None, lambda t: t, direction="E2H")

    assert any("H2E" in error for error in report.errors)


def test_plain_english_file_is_not_treated_as_legacy(tmp_path):
    source = tmp_path / "en.txt"
    source.write_text("Hello world", encoding="utf-8")
    seen = []

    def recorder(text):
        seen.append(text)
        return text

    report = bt.translate_file(str(source), None, recorder, direction="E2H")
    assert seen == ["Hello world"]
    assert not any("Kruti" in note for note in report.notes)


# ---------------------------------------------------------
# CLI
# ---------------------------------------------------------
def test_legacy_cli_converts_file(tmp_path, capsys):
    import legacy_cli

    source = tmp_path / "old.txt"
    source.write_text(KRUTI_LINE, encoding="utf-8")
    target = tmp_path / "unicode.txt"

    code = legacy_cli.main([str(source), "--out", str(target)])

    assert code == 0
    assert target.read_text(encoding="utf-8").strip() == HINDI_LINE
    assert "यूनिकोड फ़ाइल सहेजी" in capsys.readouterr().out


def test_legacy_cli_refuses_unicode_file(tmp_path, capsys):
    import legacy_cli

    source = tmp_path / "new.txt"
    source.write_text(HINDI_LINE, encoding="utf-8")

    assert legacy_cli.main([str(source), "--out", str(tmp_path / "x.txt")]) == 0
    assert "पुराने फ़ॉन्ट की नहीं" in capsys.readouterr().out
