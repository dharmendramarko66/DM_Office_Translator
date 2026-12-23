#!/usr/bin/env python3
"""dm-office-tools-batch — पूरी फ़ाइल का अनुवाद, टर्मिनल से (v3.16.0)।

    dm-office-tools-batch report.csv --column name
    dm-office-tools-batch letter.docx --direction E2H
    dm-office-tools-batch list.xlsx --column "नाम" --out /tmp/out.xlsx
    dm-office-tools-batch data.csv --preview      # कुछ नहीं लिखता

मूल फ़ाइल कभी नहीं बदलती; नतीजा नई फ़ाइल में जाता है।
"""

import argparse
import contextlib
import io
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import batch_translate  # noqa: E402

try:
    import legacy_hindi
except ImportError:  # pragma: no cover
    legacy_hindi = None


def build_translator(direction):
    if str(direction).upper() == "H2E":
        import hindi_to_english_hybrid as engine
    else:
        import english_to_hindi_hybrid as engine

    def run(text):
        # इंजन की "[सूचना] …" पंक्तियाँ हर सेल पर न छपें
        noise = io.StringIO()
        try:
            with contextlib.redirect_stdout(noise):
                result, _unknown = engine.translate_with_meta(text)
        except Exception as exc:  # नेटवर्क/इंजन की गड़बड़
            raise RuntimeError(str(exc))
        return result if result else text

    return run


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="dm-office-tools-batch",
        description="पूरी फ़ाइल का अनुवाद (CSV / Excel / TXT / Word)",
    )
    parser.add_argument("file", help="अनुवाद करने वाली फ़ाइल")
    parser.add_argument(
        "--direction", "-d", default=None, choices=["E2H", "H2E"],
        help="E2H = English → Hindi, H2E = Hindi → English (न दें तो अपने आप पहचान)",
    )
    parser.add_argument(
        "--column", "-c", default=None,
        help="सिर्फ़ यह कॉलम (नाम या नंबर); न दें तो सारे सेल",
    )
    parser.add_argument("--out", "-o", default=None, help="आउटपुट फ़ाइल")
    parser.add_argument(
        "--preview", "-p", action="store_true", help="सिर्फ़ पहले 5 दिखाएँ",
    )
    try:
        from soht_version import APP_VERSION
    except ImportError:  # pragma: no cover
        APP_VERSION = "3.16.0"
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {APP_VERSION}"
    )
    args = parser.parse_args(argv)

    direction = args.direction
    legacy = None
    if direction is None:
        # v3.17.1 — पुराने फ़ॉन्ट (Kruti Dev) की फ़ाइल का अनुवाद H2E ही होता है
        if legacy_hindi is not None and legacy_hindi.available() \
                and legacy_hindi.is_legacy_document(args.file):
            direction = "H2E"
            legacy = True
        else:
            try:
                with open(args.file, "r", encoding="utf-8", errors="replace") as handle:
                    direction = batch_translate.detect_direction(handle.read(2000))
            except OSError:
                direction = "E2H"

    translator = build_translator(direction)

    if args.preview:
        report = batch_translate.translate_file(
            args.file, None, translator, column=args.column,
            direction=direction, max_rows=5, legacy=legacy,
        )
        print(report.as_text())
        return 0 if not report.errors else 1

    output = args.out or batch_translate.default_output_path(args.file, direction)
    if os.path.abspath(output) == os.path.abspath(args.file):
        print("❌ आउटपुट मूल फ़ाइल ही है — दूसरा नाम दें।", file=sys.stderr)
        return 1

    report = batch_translate.translate_file(
        args.file, output, translator, column=args.column, direction=direction,
        legacy=legacy,
    )
    print(report.as_text())
    if report.errors:
        print("\n⚠ कुछ हिस्से अनुवाद नहीं हो सके (ऊपर देखें)।", file=sys.stderr)
        return 1
    print(f"\n✅ सहेजा: {output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
