#!/usr/bin/env bash
# ------------------------------------------------------------------
# DM Office Translator — सुरक्षित अपडेट
#
#   ./scripts/apply-update.sh ~/Downloads/DM_Office_Translator_v3.15.8.zip
#   ./scripts/apply-update.sh ~/Downloads/update.zip ~/DM_Office_Translator
#
# यह script version zip को प्रोजेक्ट में लगाता है, पर ये चीज़ें कभी
# नहीं छूता:
#   • dictionary/          — आपकी synced dictionary (सबसे ज़रूरी)
#   • .git/                — commit history
#   • apt-repo/pool/       — पुराने .deb पैकेज
#
# v3.15.8 — दो सुधार:
#   1. rsync की ज़रूरत नहीं (कुछ मशीनों पर rsync नहीं होता) — अब tar
#      से copy होता है, जो हर Ubuntu में पहले से मौजूद रहता है।
#   2. zip के अंदर एक wrapper फ़ोल्डर हो (DM_Office_Translator/…)
#      या फ़ाइलें सीधे root पर — दोनों चलेंगी। पहले wrapper वाली zip
#      प्रोजेक्ट के अंदर एक और फ़ोल्डर बना देती थी।
# ------------------------------------------------------------------
set -euo pipefail

ZIP="${1:-}"
TARGET="${2:-$HOME/DM_Office_Translator}"

if [ -z "$ZIP" ]; then
    echo "उपयोग: $0 <version-zip> [प्रोजेक्ट फ़ोल्डर]"
    exit 1
fi

if [ ! -f "$ZIP" ]; then
    echo "❌ ZIP नहीं मिली: $ZIP"
    exit 1
fi

if [ ! -d "$TARGET/.git" ]; then
    echo "❌ git प्रोजेक्ट नहीं मिला: $TARGET"
    exit 1
fi

TEMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TEMP_DIR"' EXIT

echo "📦 खोल रहे हैं: $ZIP"
unzip -q "$ZIP" -d "$TEMP_DIR"

# v3.15.8 — zip के अंदर एक ही wrapper फ़ोल्डर हो तो उसी को स्रोत मानें
SRC="$TEMP_DIR"
TOP_ENTRIES="$(find "$TEMP_DIR" -mindepth 1 -maxdepth 1 | wc -l)"
TOP_DIRS="$(find "$TEMP_DIR" -mindepth 1 -maxdepth 1 -type d | wc -l)"
if [ "$TOP_ENTRIES" -eq 1 ] && [ "$TOP_DIRS" -eq 1 ]; then
    SRC="$(find "$TEMP_DIR" -mindepth 1 -maxdepth 1 -type d)"
    echo "📂 zip के अंदर का फ़ोल्डर: $(basename "$SRC")"
fi

old_version="$(sed -n 's/^APP_VERSION = "\(.*\)"/\1/p' "$TARGET/stable/soht_version.py" 2>/dev/null || true)"
new_version="$(sed -n 's/^APP_VERSION = "\(.*\)"/\1/p' "$SRC/stable/soht_version.py" 2>/dev/null || true)"

echo "📁 लगा रहे हैं: $TARGET"
echo "   version: ${old_version:-?} → ${new_version:-?}"
echo "   (dictionary/, .git/ और apt-repo/pool/ सुरक्षित रहेंगी)"

# v3.15.8 — tar से copy (rsync की ज़रूरत नहीं); दोनों तरफ़ के exclude एक जैसे
tar -C "$SRC" -cf - \
    --exclude='./dictionary' \
    --exclude='./.git' \
    --exclude='./apt-repo/pool' \
    --exclude='__pycache__' \
    --exclude='*.pyc' \
    . | tar -C "$TARGET" -xf -

# v3.8.41 — zip से निकलते समय +x बिट हट जाता है, उसे वापस लगाएँ
echo "🔧 execute permissions सेट कर रहे हैं..."
cd "$TARGET"

for file in \
    sync-dictionaries.sh \
    scripts/cleanup.sh \
    scripts/apply-update.sh \
    scripts/install-apt-repo.sh \
    packaging/build-deb.sh \
    packaging/update-apt-repo.sh \
    packaging/DEBIAN/postinst \
    packaging/DEBIAN/postrm \
    packaging/DEBIAN/prerm \
    packaging/usr/bin/dm-office-tools \
    packaging/usr/bin/dm-office-tools-e2h \
    packaging/usr/bin/dm-office-tools-h2e \
    packaging/usr/bin/dm-office-tools-dictionary \
    packaging/usr/bin/dm-office-tools-translit \
    packaging/usr/bin/dm-office-tools-mode \
    packaging/usr/bin/dm-office-tools-shortcuts \
    stable/run_english_to_hindi.sh \
    stable/run_hindi_to_english.sh \
    stable/hindi_to_english_hybrid.py \
    stable/smart_dictionary_manager.py \
    stable/dm_office_app.py \
    packaging/usr/share/dm-office-tools/stable/run_english_to_hindi.sh \
    packaging/usr/share/dm-office-tools/stable/run_hindi_to_english.sh \
    packaging/usr/share/dm-office-tools/stable/hindi_to_english_hybrid.py \
    packaging/usr/share/dm-office-tools/stable/smart_dictionary_manager.py \
    packaging/usr/share/dm-office-tools/stable/dm_office_app.py
do
    [ -f "$file" ] && chmod +x "$file"
done

applied_version="$(sed -n 's/^APP_VERSION = "\(.*\)"/\1/p' "$TARGET/stable/soht_version.py" 2>/dev/null || true)"

echo
echo "✅ फ़ाइलें अपडेट हो गईं और permissions भी सेट हो गईं।"
echo "   अब प्रोजेक्ट का version: ${applied_version:-?}"
echo
echo "अब ये चलाएँ:"
echo "  cd $TARGET"
echo "  python3 -m pytest tests -q"
echo "  bash packaging/build-deb.sh"
echo "  sudo apt install ./dm-office-tools_${applied_version:-*}_all.deb"
echo "  dm-office-tools --version"
echo
echo "आपकी dictionary सुरक्षित है — जाँचें:"
echo "  wc -l $TARGET/dictionary/*.txt"
