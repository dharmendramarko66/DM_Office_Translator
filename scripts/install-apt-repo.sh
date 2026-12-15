#!/bin/bash
# =========================================================
# DM Office Translator — 1-क्लिक APT सेटअप
# v3.15.0 — Ubuntu 22.04 (jammy), 24.04 (noble), 26.04 (resolute)
#           और Debian/Ubuntu आधारित सभी सिस्टम के लिए
#
#   ./scripts/install-apt-repo.sh            # सेटअप + install/update
#   ./scripts/install-apt-repo.sh --dry-run  # सिर्फ़ दिखाएँ क्या होगा
#   ./scripts/install-apt-repo.sh --remove   # apt स्रोत हटाएँ (पैकेज रहेगा)
#
# पुराने `apt-key` का उपयोग नहीं होता — `signed-by` वाला आधुनिक तरीका।
# =========================================================
set -e

REPO_URL="https://dharmendramarko66.github.io/DM_Office_Translator/apt-repo/"
SUITE="stable"
COMPONENT="main"
KEYRING="/usr/share/keyrings/dm-office-translator.gpg"
LIST_FILE="/etc/apt/sources.list.d/dm-office-tools.list"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
PUBLIC_KEY="$PROJECT_DIR/apt-repo/dm-office-translator-apt-public.asc"

DRY_RUN=0
REMOVE=0

# v3.15.0 — डाउनलोड की गई अस्थायी key हमेशा साफ़ हो
TMP_KEY=""
cleanup_key() {
    # v3.15.0 — `set -e` में यह शृंखला विफल होने पर exit code 1 न लौटाए
    [ -n "$TMP_KEY" ] && [ -f "$TMP_KEY" ] && rm -f "$TMP_KEY" || true
}
trap cleanup_key EXIT INT TERM
case "${1:-}" in
    --dry-run) DRY_RUN=1 ;;
    --remove)  REMOVE=1 ;;
    "" ) ;;
    --help|-h)
        echo "Usage: ./scripts/install-apt-repo.sh [--dry-run|--remove]"
        exit 0 ;;
    *) echo "अज्ञात option: $1"; exit 1 ;;
esac

run() {
    if [ "$DRY_RUN" -eq 1 ]; then
        echo "   [dry-run] $*"
    else
        "$@"
    fi
}

echo "=========================================="
echo " DM Office Translator — APT सेटअप"
echo "=========================================="
# shellcheck source=/dev/null
. /etc/os-release 2>/dev/null || true
echo " सिस्टम  : ${PRETTY_NAME:-अज्ञात}"
echo " सूट     : $SUITE"
echo " स्रोत   : $REPO_URL"
echo "=========================================="

if [ "$REMOVE" -eq 1 ]; then
    echo "[1/2] apt स्रोत हटा रहे हैं"
    run sudo rm -f "$LIST_FILE"
    run sudo rm -f "$KEYRING"
    echo "[2/2] apt सूची ताज़ा कर रहे हैं"
    run sudo apt update -qq || true
    echo "✔ स्रोत हट गया। पैकेज हटाने के लिए: sudo apt remove dm-office-tools"
    exit 0
fi

# v3.15.0 — standalone PC: स्थानीय key न हो तो repo URL से लाएँ
KEY_URL="${REPO_URL}dm-office-translator-apt-public.asc"
KEY_SOURCE="$PUBLIC_KEY"

if [ ! -f "$PUBLIC_KEY" ]; then
    echo "[INFO] स्थानीय key नहीं मिली — डाउनलोड कर रहे हैं:"
    echo "       $KEY_URL"

    if [ "$DRY_RUN" -eq 1 ]; then
        echo "   [dry-run] curl -fsSL \"$KEY_URL\" -o <temp>  (या wget -qO-)"
        KEY_SOURCE=""
    elif command -v curl >/dev/null 2>&1; then
        TMP_KEY="$(mktemp)"
        if ! curl -fsSL "$KEY_URL" -o "$TMP_KEY"; then
            echo "[ERROR] key डाउनलोड नहीं हो सकी (curl): $KEY_URL"
            exit 1
        fi
        KEY_SOURCE="$TMP_KEY"
    elif command -v wget >/dev/null 2>&1; then
        TMP_KEY="$(mktemp)"
        if ! wget -qO- "$KEY_URL" > "$TMP_KEY"; then
            echo "[ERROR] key डाउनलोड नहीं हो सकी (wget): $KEY_URL"
            exit 1
        fi
        KEY_SOURCE="$TMP_KEY"
    else
        echo "[ERROR] न curl मिला, न wget — key डाउनलोड नहीं हो सकती।"
        echo "        कृपया curl या wget install करें, या repo से key फ़ाइल लाकर"
        echo "        $PUBLIC_KEY पर रखें।"
        exit 1
    fi
fi

# ---- 1) key को dearmer करके keyring में रखें ----
echo "[1/4] GPG key सहेजी जा रही है: $KEYRING"
if [ "$DRY_RUN" -eq 1 ]; then
    echo "   [dry-run] gpg --dearmor < ${KEY_SOURCE:-<डाउनलोड की गई key>} | sudo tee $KEYRING"
else
    sudo install -d -m 0755 /usr/share/keyrings
    DEARMORED="$(mktemp)"
    gpg --dearmor < "$KEY_SOURCE" > "$DEARMORED"
    sudo install -m 0644 "$DEARMORED" "$KEYRING"
    rm -f "$DEARMORED"
fi

# ---- 2) sources.list.d में स्रोत ----
echo "[2/4] apt स्रोत जोड़ा जा रहा है: $LIST_FILE"
LINE="deb [signed-by=$KEYRING] $REPO_URL $SUITE $COMPONENT"
if [ "$DRY_RUN" -eq 1 ]; then
    echo "   [dry-run] echo \"$LINE\" | sudo tee $LIST_FILE"
else
    echo "$LINE" | sudo tee "$LIST_FILE" > /dev/null
    sudo chmod 0644 "$LIST_FILE"
fi
echo "   $LINE"

# ---- 3) apt update ----
echo "[3/4] apt update"
run sudo apt update

# ---- 4) install या only-upgrade ----
echo "[4/4] पैकेज इंस्टॉल/अपडेट"
if dpkg -s dm-office-tools >/dev/null 2>&1; then
    run sudo apt install --only-upgrade -y dm-office-tools
else
    run sudo apt install -y dm-office-tools
fi

echo
echo "=========================================="
if [ "$DRY_RUN" -eq 1 ]; then
    echo " यह सिर्फ़ जाँच थी — कुछ नहीं बदला।"
else
    echo " ✔ तैयार"
    dm-office-tools --version 2>/dev/null || true
fi
echo " आगे अपडेट के लिए:"
echo "   sudo apt update && sudo apt upgrade"
echo " 'kept back' दिखे तो:"
echo "   sudo apt install --only-upgrade dm-office-tools"
echo "=========================================="
