#!/usr/bin/env python3
"""dm-office-tools-legacy — पुराने फ़ॉन्ट (Kruti Dev 010) से यूनिकोड (v3.17.1)।

    dm-office-tools-legacy Application.odt
    dm-office-tools-legacy letter.docx --out /tmp/unicode.docx
    dm-office-tools-legacy data.csv --preview

फ़ाइल का पाठ सिर्फ़ यूनिकोड देवनागरी में बदला जाता है — अनुवाद नहीं होता।
मूल फ़ाइल कभी नहीं बदलती; नतीजा नई फ़ाइल में जाता है।
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import batch_translate  # noqa: E402
import legacy_hindi  # noqa: E402


def main(argv=None):
    try:
        from soht_version import APP_VERSION
    except ImportError:  # pragma: no cover
        APP_VERSION = "3.17.1"

    parser = argparse.ArgumentParser(
        prog="dm-office-tools-legacy",
        description="पुराने नॉन-यूनिकोड फ़ॉन्ट (Kruti Dev 010) को यूनिकोड देवनागरी में बदलें",
    )
    parser.add_argument("file", help="बदलने वाली फ़ाइल (odt/ods/docx/xlsx/txt/csv)")
    parser.add_argument("--out", "-o", default=None, help="आउटपुट फ़ाइल")
    parser.add_argument("--preview", "-p", action="store_true", help="सिर्फ़ पहले 5 दिखाएँ")
    parser.add_argument("--version", action="version", version=f"%(prog)s {APP_VERSION}")
    args = parser.parse_args(argv)

    if not legacy_hindi.available():
        print("❌ यूनिकोड बदलने वाला हिस्सा नहीं मिला (vendor/krutidev_unicode)।",
              file=sys.stderr)
        return 1

    if not os.path.isfile(args.file):
        print(f"❌ फ़ाइल नहीं मिली: {args.file}", file=sys.stderr)
        return 1

    if not legacy_hindi.is_legacy_document(args.file):
        print("ℹ यह फ़ाइल पुराने फ़ॉन्ट की नहीं लगती (पहले से यूनिकोड या अंग्रेज़ी)।")
        return 0

    convert = legacy_hindi.to_unicode

    if args.preview:
        report = batch_translate.translate_file(
            args.file, None, convert, direction="H2E", max_rows=5, legacy=False,
        )
        print(report.as_text())
        return 0 if not report.errors else 1

    output = args.out or batch_translate.default_output_path(args.file, "unicode")
    if os.path.abspath(output) == os.path.abspath(args.file):
        print("❌ आउटपुट मूल फ़ाइल ही है — दूसरा नाम दें।", file=sys.stderr)
        return 1

    report = batch_translate.translate_file(
        args.file, output, convert, direction="H2E", legacy=False,
    )
    print(report.as_text())
    if report.errors:
        return 1
    print(f"\n✅ यूनिकोड फ़ाइल सहेजी: {output}")
    print("   अब इसे अनुवाद के लिए भी दे सकते हैं: dm-office-tools-batch " + output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
