#!/usr/bin/env python3
# =========================================================
# DM Office Translator — Batch file translation (v3.16.0)
#
# एक पूरी फ़ाइल का अनुवाद, layout बनाए रखते हुए:
#   • .txt / .md      — पंक्ति-दर-पंक्ति
#   • .csv / .tsv     — चुना हुआ कॉलम (या सारे सेल)
#   • .xlsx           — चुना हुआ कॉलम, सभी sheets, formatting वैसी ही
#   • .docx           — paragraph + table cells, style वैसा ही
#
# यह module GTK से अलग है, इसलिए बिना display के भी test हो सकता है।
# अनुवाद का काम बाहर से आए `translate_fn(text) -> str` से होता है।
# =========================================================

import csv
import io
import os
import re
import shutil
import subprocess
import tempfile

try:
    import legacy_hindi
except ImportError:  # pragma: no cover
    legacy_hindi = None

__all__ = [
    "SUPPORTED_EXTENSIONS",
    "BatchReport",
    "available_formats",
    "detect_direction",
    "has_devanagari",
    "is_translatable",
    "translate_file",
    "translate_text",
    "read_table",
    "write_table",
]

SUPPORTED_EXTENSIONS = (".txt", ".md", ".csv", ".tsv", ".xlsx", ".docx", ".odt", ".ods")
ODF_EXTENSIONS = (".odt", ".ods")

DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
LATIN_RE = re.compile(r"[A-Za-z]")
# संख्या, कोड, तारीख़, चिह्न — इनका अनुवाद नहीं होता
NUMBERISH_RE = re.compile(r"^[\s\d.,:;/\-–—_+*%#()\[\]{}'\"|]+$")

PREVIEW_ROWS = 5


# ---------------------------------------------------------
# छोटे सहायक
# ---------------------------------------------------------
def has_devanagari(text):
    """पाठ में देवनागरी अक्षर हैं या नहीं।"""
    return bool(DEVANAGARI_RE.search(text or ""))


def detect_direction(text):
    """देवनागरी अक्षर ज़्यादा हों तो H2E, वरना E2H।"""
    text = text or ""
    deva = len(DEVANAGARI_RE.findall(text))
    latin = len(LATIN_RE.findall(text))
    return "H2E" if deva > latin else "E2H"


def is_translatable(value):
    """इस सेल/पंक्ति का अनुवाद करना चाहिए या नहीं।"""
    if value is None:
        return False
    text = str(value).strip()
    if not text:
        return False
    if NUMBERISH_RE.match(text):
        return False
    return bool(DEVANAGARI_RE.search(text) or LATIN_RE.search(text))


def available_formats():
    """कौन-कौन से फ़ॉर्मैट इस मशीन पर चलेंगे (optional libraries के हिसाब से)।"""
    formats = {".txt": True, ".md": True, ".csv": True, ".tsv": True,
               ".xlsx": False, ".docx": False, ".odt": False, ".ods": False}
    try:
        import openpyxl  # noqa: F401

        formats[".xlsx"] = True
    except ImportError:
        pass
    try:
        import docx  # noqa: F401

        formats[".docx"] = True
    except ImportError:
        pass
    if odf_backend() is not None:
        formats[".odt"] = True
        formats[".ods"] = True
    return formats


def odf_backend():
    """ODT/ODS के लिए कौन सा रास्ता चलेगा: 'odfpy', 'soffice' या None।"""
    try:
        import odf  # noqa: F401

        return "odfpy"
    except ImportError:
        pass
    if shutil.which("soffice") or shutil.which("libreoffice"):
        return "soffice"
    return None


# ---------------------------------------------------------
# रिपोर्ट
# ---------------------------------------------------------
class BatchReport:
    """एक फ़ाइल के अनुवाद का सारांश।"""

    def __init__(self, source, output=None, direction="E2H"):
        self.source = source
        self.output = output
        self.direction = direction
        self.cells_total = 0
        self.cells_translated = 0
        self.cells_skipped = 0
        self.samples = []          # [(मूल, अनुवाद), …]
        self.errors = []
        self.notes = []            # किस रास्ते से अनुवाद हुआ (odfpy / LibreOffice)

    # -- गिनती --
    def count(self, translated):
        self.cells_total += 1
        if translated:
            self.cells_translated += 1
        else:
            self.cells_skipped += 1

    def sample(self, source, result, limit=PREVIEW_ROWS):
        if len(self.samples) < limit:
            self.samples.append((source, result))

    def as_text(self):
        """UI/CLI में दिखाने लायक सारांश।"""
        head = f"{os.path.basename(self.source)} → {os.path.basename(self.output or '(preview)')}"
        lines = [
            head,
            f"कुल सेल: {self.cells_total} | अनुवादित: {self.cells_translated} | छोड़े: {self.cells_skipped}",
        ]
        for source, result in self.samples:
            lines.append(f"  • {source[:60]} → {result[:60]}")
        for note in self.notes:
            lines.append(f"  ℹ {note}")
        for error in self.errors:
            lines.append(f"  ⚠ {error}")
        return "\n".join(lines)


# ---------------------------------------------------------
# अनुवाद का एक ही रास्ता
# ---------------------------------------------------------
def translate_text(value, translate_fn, report=None):
    """एक सेल/पंक्ति का अनुवाद; न हो पाए तो मूल लौटाता है।"""
    if not is_translatable(value):
        if report is not None:
            report.count(False)
        return value

    source = str(value)
    try:
        result = translate_fn(source)
    except Exception as exc:  # नेटवर्क/इंजन की गड़बड़ — पूरी फ़ाइल न रुके
        if report is not None:
            report.errors.append(f"'{source[:40]}' पर अनुवाद विफल: {exc}")
            report.count(False)
        return value

    if not result or not str(result).strip():
        if report is not None:
            report.count(False)
        return value

    if report is not None:
        report.count(True)
        report.sample(source, str(result))
    return result


# ---------------------------------------------------------
# CSV / TSV
# ---------------------------------------------------------
def _sniff_delimiter(path, sample):
    if path.lower().endswith(".tsv"):
        return "\t"
    try:
        return csv.Sniffer().sniff(sample, delimiters=",;\t|").delimiter
    except csv.Error:
        return ","


def read_table(path, limit=None):
    """CSV/TSV पढ़ें — (rows, delimiter)। rows में header पहली पंक्ति है।"""
    with io.open(path, "r", encoding="utf-8-sig", newline="") as handle:
        sample = handle.read(4096)
        handle.seek(0)
        delimiter = _sniff_delimiter(path, sample)
        reader = csv.reader(handle, delimiter=delimiter)
        rows = []
        for index, row in enumerate(reader):
            if limit is not None and index >= limit:
                break
            rows.append(row)
    return rows, delimiter


def write_table(rows, path, delimiter=","):
    """CSV/TSV लिखें — Excel में देवनागरी ठीक दिखे, इसलिए utf-8-sig।"""
    with io.open(path, "w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle, delimiter=delimiter)
        writer.writerows(rows)
    return path


def _column_indexes(rows, column):
    """column: None = सभी सेल, int = वही index, str = header का नाम।"""
    if column is None:
        return None
    if isinstance(column, int):
        return [column]
    name = str(column).strip()
    if rows:
        for index, cell in enumerate(rows[0]):
            if str(cell).strip() == name:
                return [index]
        for index, cell in enumerate(rows[0]):
            if str(cell).strip().lower() == name.lower():
                return [index]
    # नाम न मिले तो संख्या मान लें (1-based, header को छोड़कर)
    try:
        return [int(name) - 1]
    except (TypeError, ValueError):
        return None


def translate_rows(rows, column, translate_fn, report, has_header=True):
    """पंक्तियों को जगह पर बदलें (header छोड़कर)।"""
    indexes = _column_indexes(rows, column)
    start = 1 if has_header and rows else 0
    for row_index in range(start, len(rows)):
        row = rows[row_index]
        targets = range(len(row)) if indexes is None else indexes
        for index in targets:
            if index >= len(row):
                continue
            row[index] = translate_text(row[index], translate_fn, report)
    return rows


# ---------------------------------------------------------
# XLSX
# ---------------------------------------------------------
def _xlsx_translate(src, dst, translate_fn, report, column=None, max_rows=None):
    try:
        import openpyxl
    except ImportError:
        report.errors.append("XLSX के लिए python3-openpyxl चाहिए (sudo apt install python3-openpyxl)।")
        return report

    workbook = openpyxl.load_workbook(src)
    for sheet in workbook.worksheets:
        header = [cell.value for cell in sheet[1]] if sheet.max_row else []
        indexes = _column_indexes([header], column)
        for row_index, row in enumerate(sheet.iter_rows(min_row=2), start=2):
            if max_rows is not None and report.cells_total >= max_rows:
                break
            targets = range(len(row)) if indexes is None else indexes
            for index in targets:
                if index >= len(row):
                    continue
                cell = row[index]
                new_value = translate_text(cell.value, translate_fn, report)
                if new_value is not cell.value:
                    cell.value = new_value
    if dst:
        workbook.save(dst)
        report.output = dst
    return report


# ---------------------------------------------------------
# DOCX
# ---------------------------------------------------------
def _replace_paragraph(paragraph, translate_fn, report):
    text = paragraph.text
    if not is_translatable(text):
        report.count(False)
        return
    result = translate_text(text, translate_fn, report)
    if result == text:
        return
    runs = paragraph.runs
    if not runs:
        paragraph.add_run(str(result))
        return
    # पहले run का style बना रहे, बाकी खाली
    runs[0].text = str(result)
    for run in runs[1:]:
        run.text = ""


def _docx_translate(src, dst, translate_fn, report, max_rows=None):
    try:
        import docx
    except ImportError:
        report.errors.append("DOCX के लिए python3-docx चाहिए (sudo apt install python3-docx)।")
        return report

    document = docx.Document(src)
    for paragraph in document.paragraphs:
        if max_rows is not None and report.cells_total >= max_rows:
            break
        _replace_paragraph(paragraph, translate_fn, report)

    for table in document.tables:
        for row in table.rows:
            for cell in row.cells:
                if max_rows is not None and report.cells_total >= max_rows:
                    break
                for paragraph in cell.paragraphs:
                    _replace_paragraph(paragraph, translate_fn, report)

    if dst:
        document.save(dst)
        report.output = dst
    return report


# ---------------------------------------------------------
# ODT / ODS  (v3.17.0)
#
# दो रास्ते:
#   1. odfpy (python3-odf) — सीधे content.xml का text बदलता है, कोई
#      बाहरी प्रोग्राम नहीं; paragraph/cell styles वैसे ही रहते हैं।
#   2. LibreOffice headless — odfpy न हो तो पहले DOCX/XLSX में बदलकर
#      अनुवाद, फिर वापस ODT/ODS।
# ---------------------------------------------------------
def _odf_imports():
    from odf import teletype
    from odf.opendocument import load
    from odf.table import Table, TableCell, TableRow
    from odf.text import P

    return load, P, teletype, Table, TableRow, TableCell


def _set_odf_paragraph_text(paragraph, new_text):
    """paragraph की सारी संतान हटाकर नया पाठ — paragraph style बना रहता है।"""
    for child in list(paragraph.childNodes):
        if getattr(child, "qname", None) is not None:
            paragraph.removeChild(child)      # असली element
        else:
            child.data = ""                   # सादा text node
    paragraph.addText(str(new_text))


def _soffice_binary():
    return shutil.which("soffice") or shutil.which("libreoffice")


def _soffice_convert(source, target_extension, out_dir):
    """LibreOffice से एक फ़ाइल बदलें; नई फ़ाइल का path या None।"""
    binary = _soffice_binary()
    if not binary:
        return None
    try:
        subprocess.run(
            [binary, "--headless", "--convert-to", target_extension.lstrip("."),
             "--outdir", out_dir, source],
            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=180,
        )
    except (subprocess.SubprocessError, OSError):
        return None
    expected = os.path.join(
        out_dir,
        os.path.splitext(os.path.basename(source))[0] + target_extension,
    )
    return expected if os.path.isfile(expected) else None


def _odf_via_soffice(src, dst, translate_fn, report, intermediate_extension,
                     column=None, max_rows=None):
    """odfpy न हो तो: ODT→DOCX / ODS→XLSX, अनुवाद, फिर वापस।"""
    if not _soffice_binary():
        report.errors.append(
            "ODT/ODS के लिए python3-odf या LibreOffice चाहिए "
            "(sudo apt install python3-odf)."
        )
        return report

    with tempfile.TemporaryDirectory(prefix="soht_odf_") as work_dir:
        intermediate = _soffice_convert(src, intermediate_extension, work_dir)
        if not intermediate:
            report.errors.append("LibreOffice फ़ाइल नहीं खोल सका।")
            return report

        translated = os.path.join(work_dir, "translated" + intermediate_extension)
        inner = translate_file(
            intermediate, translated, translate_fn, column=column,
            direction=report.direction, max_rows=max_rows,
        )
        report.cells_total += inner.cells_total
        report.cells_translated += inner.cells_translated
        report.cells_skipped += inner.cells_skipped
        report.samples.extend(inner.samples[:max(0, PREVIEW_ROWS - len(report.samples))])
        report.errors.extend(inner.errors)

        if not dst:
            report.notes.append("LibreOffice से बदलकर (preview)")
            return report

        final_extension = os.path.splitext(dst)[1].lower()
        back = _soffice_convert(translated, final_extension, work_dir)
        if not back:
            report.errors.append("वापस ODT/ODS में बदलना विफल रहा।")
            return report
        shutil.move(back, dst)
        report.output = dst
        report.notes.append("LibreOffice से बदलकर")
    return report


def _odt_translate(src, dst, translate_fn, report, max_rows=None):
    try:
        load, P, teletype, _t, _r, _c = _odf_imports()
    except ImportError:
        return _odf_via_soffice(src, dst, translate_fn, report, ".docx",
                                max_rows=max_rows)

    document = load(src)
    for paragraph in document.getElementsByType(P):
        if max_rows is not None and report.cells_total >= max_rows:
            break
        text = teletype.extractText(paragraph)
        if not text.strip():
            continue
        if not is_translatable(text):
            report.count(False)
            continue
        result = translate_text(text, translate_fn, report)
        if result and result != text:
            _set_odf_paragraph_text(paragraph, result)

    report.notes.append("odfpy")
    if dst:
        document.save(dst)
        report.output = dst
    return report


def _cell_text(cell):
    parts = []
    for paragraph in cell.childNodes:
        if getattr(paragraph, "qname", None) is not None:
            parts.append(_extract_paragraph_text(paragraph))
    return " ".join(part for part in parts if part).strip()


def _extract_paragraph_text(paragraph):
    try:
        from odf import teletype

        return teletype.extractText(paragraph)
    except Exception:  # pragma: no cover - odfpy हमेशा साथ होता है
        return ""


def _ods_translate(src, dst, translate_fn, report, column=None, max_rows=None):
    try:
        load, P, teletype, Table, TableRow, TableCell = _odf_imports()
    except ImportError:
        return _odf_via_soffice(src, dst, translate_fn, report, ".xlsx",
                                column=column, max_rows=max_rows)

    document = load(src)
    for table in document.getElementsByType(Table):
        rows = table.getElementsByType(TableRow)
        if not rows:
            continue

        header_cells = rows[0].getElementsByType(TableCell)
        header = [teletype.extractText(cell) for cell in header_cells]
        indexes = _column_indexes([header], column) if column is not None else None

        for row_index, row in enumerate(rows):
            if row_index == 0:
                continue          # header वैसा ही रहता है
            cells = row.getElementsByType(TableCell)
            targets = range(len(cells)) if indexes is None else indexes
            for index in targets:
                if index >= len(cells):
                    continue
                if max_rows is not None and report.cells_total >= max_rows:
                    break
                for paragraph in cells[index].getElementsByType(P):
                    text = teletype.extractText(paragraph)
                    if not text.strip():
                        continue
                    if not is_translatable(text):
                        report.count(False)
                        continue
                    result = translate_text(text, translate_fn, report)
                    if result and result != text:
                        _set_odf_paragraph_text(paragraph, result)

    report.notes.append("odfpy")
    if dst:
        document.save(dst)
        report.output = dst
    return report


# ---------------------------------------------------------
# TXT / MD
# ---------------------------------------------------------
def _text_translate(src, dst, translate_fn, report, max_rows=None):
    with io.open(src, "r", encoding="utf-8", errors="replace") as handle:
        lines = handle.read().split("\n")

    output = []
    for index, line in enumerate(lines):
        if max_rows is not None and index >= max_rows:
            output.extend(lines[index:])
            break
        if not line.strip():
            # खाली पंक्ति गिनती में नहीं आती — वैसी ही रहती है
            output.append(line)
            continue
        output.append(translate_text(line, translate_fn, report))

    if dst:
        with io.open(dst, "w", encoding="utf-8") as handle:
            handle.write("\n".join(output))
        report.output = dst
    return report


# ---------------------------------------------------------
# सार्वजनिक प्रवेश-द्वार
# ---------------------------------------------------------
def translate_file(src, dst=None, translate_fn=None, column=None,
                   direction=None, max_rows=None, legacy=None):
    """किसी भी समर्थित फ़ाइल का अनुवाद।

    dst=None → सिर्फ़ preview (फ़ाइल नहीं लिखी जाती)।
    max_rows=N → सिर्फ़ पहले N सेल/पंक्ति (preview के लिए)।
    legacy=None → अपने आप पहचानें; True/False → ज़बरदस्ती तय करें।
    """
    if translate_fn is None:
        raise ValueError("translate_fn देना ज़रूरी है")

    extension = os.path.splitext(src)[1].lower()
    report = BatchReport(src, dst, direction or "E2H")

    if not os.path.isfile(src):
        report.errors.append("फ़ाइल नहीं मिली।")
        return report

    if extension not in SUPPORTED_EXTENSIONS:
        report.errors.append(
            f"{extension or 'यह'} फ़ॉर्मैट समर्थित नहीं है। समर्थित: "
            + ", ".join(SUPPORTED_EXTENSIONS)
        )
        return report

    if dst:
        parent = os.path.dirname(os.path.abspath(dst))
        if parent:
            os.makedirs(parent, exist_ok=True)

    # v3.17.1 — पुराना नॉन-यूनिकोड फ़ॉन्ट (Kruti Dev) पहले यूनिकोड में
    if legacy is None:
        legacy = bool(
            legacy_hindi is not None
            and legacy_hindi.available()
            and legacy_hindi.is_legacy_document(src)
        )
    if legacy and legacy_hindi is not None:
        plain_fn = translate_fn

        def translate_fn(text, _plain=plain_fn):  # noqa: F811
            return _plain(legacy_hindi.to_unicode(text))

        report.notes.append("पुराना फ़ॉन्ट (Kruti Dev) → यूनिकोड में बदलकर अनुवाद")
        if str(report.direction).upper() == "E2H":
            report.errors.append(
                "यह पुराने फ़ॉन्ट की फ़ाइल है — दिशा H2E (Hindi → English) रखें।"
            )

    if extension in (".csv", ".tsv"):
        rows, delimiter = read_table(src, limit=None if max_rows is None else max_rows + 1)
        translate_rows(rows, column, translate_fn, report)
        if dst:
            write_table(rows, dst, delimiter)
            report.output = dst
        return report

    if extension == ".xlsx":
        return _xlsx_translate(src, dst, translate_fn, report, column, max_rows)

    if extension == ".docx":
        return _docx_translate(src, dst, translate_fn, report, max_rows)

    if extension == ".odt":
        return _odt_translate(src, dst, translate_fn, report, max_rows)

    if extension == ".ods":
        return _ods_translate(src, dst, translate_fn, report, column, max_rows)

    return _text_translate(src, dst, translate_fn, report, max_rows)


def default_output_path(src, direction="E2H", suffix=None):
    """सुझाया गया आउटपुट नाम — मूल फ़ाइल कभी नहीं बदलती।"""
    base, extension = os.path.splitext(src)
    tag = suffix or f"{direction.lower()}-translated"
    return f"{base}.{tag}{extension}"
