#!/bin/bash
# =========================================================
# DM Office Translator — apt रेपो (GitHub Pages) publish helper
# v3.15.0 — Multi-Suite (stable / jammy / noble / resolute) + Multi-Arch (amd64 + all)
#
#   bash packaging/update-apt-repo.sh
#
# यह करता है:
#   1. नई .deb build करता है (packaging/build-deb.sh)
#   2. उसे apt-repo/pool/main/d/dm-office-tools/ में copy करता है
#   3. हर सूट के लिए main/binary-amd64 और main/binary-all की
#      Packages व Packages.gz बनाता है (ताकि पुराने amd64 यूज़र्स को
#      Architecture: all वाला नया पैकेज भी तुरंत दिखे)
#   4. हर सूट की Release फ़ाइल (Architectures: amd64 all, दोनों
#      binary folders के checksums) atomically लिखता है
#   5. चारों सूट के InRelease / Release.gpg sign करने की कमांड प्रिंट करता है
#
# GPG private key कभी इस स्क्रिप्ट में नहीं रखी जाती — sign आप खुद करते हैं।
# =========================================================
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"

APT_DIR="$PROJECT_DIR/apt-repo"
COMPONENT="main"

# v3.15.0 — चारों सूट एक साथ
SUITES=("stable" "jammy" "noble" "resolute")

# v3.15.0 — Architecture अब DEBIAN/control से (amd64 या all)
CONTROL_FILE="$SCRIPT_DIR/DEBIAN/control"
if [ ! -f "$CONTROL_FILE" ]; then
    echo "[ERROR] DEBIAN/control नहीं मिला: $CONTROL_FILE"
    exit 1
fi
ARCH="$(awk '$1=="Architecture:" {print $2; exit}' "$CONTROL_FILE")"
ARCH="${ARCH:-all}"

VERSION="$(python3 -c "
import sys
sys.path.insert(0, '$PROJECT_DIR/stable')
import soht_version
print(soht_version.APP_VERSION)
")"

DEB_NAME="dm-office-tools_${VERSION}_${ARCH}.deb"
DEB_PATH="$PROJECT_DIR/$DEB_NAME"
POOL_DIR="$APT_DIR/pool/$COMPONENT/d/dm-office-tools"

# v3.13.2 — अधूरी temp फ़ाइलें कभी न छूटें
TEMP_FILES=()
cleanup_temp() {
    local f
    for f in "${TEMP_FILES[@]:-}"; do
        [ -n "$f" ] && rm -f "$f"
    done
}
trap cleanup_temp EXIT INT TERM

make_temp() {
    local target="$1" tmp
    mkdir -p "$(dirname "$target")"
    tmp="$(mktemp "${target}.tmp.XXXXXX")"
    TEMP_FILES+=("$tmp")
    printf '%s\n' "$tmp"
}

echo "========================================"
echo " DM Office Translator — apt repo update"
echo "========================================"
echo "Version : $VERSION"
echo "Arch    : $ARCH"
echo "Suites  : ${SUITES[*]}"
echo

# ---------------------------------------------------------
# 1. Build the .deb (fresh)
# ---------------------------------------------------------
bash "$SCRIPT_DIR/build-deb.sh"

if [[ ! -f "$DEB_PATH" ]]; then
    echo "[ERROR] Build ने .deb नहीं बनाया: $DEB_PATH"
    exit 1
fi

# ---------------------------------------------------------
# 2. Copy into the pool
# ---------------------------------------------------------
mkdir -p "$POOL_DIR"
cp -f "$DEB_PATH" "$POOL_DIR/"
echo "[OK] Copied: $POOL_DIR/$DEB_NAME"

POOL_COUNT="$(find "$POOL_DIR" -maxdepth 1 -name '*.deb' | wc -l)"
echo "[INFO] pool में कुल .deb: $POOL_COUNT"
echo "       पुरानी हटानी हों तो scripts/cleanup.sh --apply चलाएँ।"

# ---------------------------------------------------------
# 3. Index हर सूट के लिए — binary-amd64 और binary-all दोनों
#    (apt-repo के अंदर से scan, इसलिए Filename: pool/... रहेगा
#     और डबल apt-repo/apt-repo/ कभी नहीं बनेगा)
# ---------------------------------------------------------
if ! command -v dpkg-scanpackages >/dev/null 2>&1; then
    echo "[ERROR] dpkg-scanpackages नहीं मिला — पहले install करें:"
    echo "        sudo apt install dpkg-dev"
    exit 1
fi

# v3.15.0 — हर binary folder के लिए एक ही --arch
#   binary-amd64 → --arch amd64 (amd64 + all दोनों आते हैं)
#   binary-all   → --arch all

build_packages() {
    # $1 = suite, $2 = binary dir का नाम (binary-amd64 / binary-all)
    local suite="$1" bindir="$2"
    local dist_bin="$APT_DIR/dists/$suite/$COMPONENT/$bindir"
    local packages="$dist_bin/Packages"
    local packages_gz="$dist_bin/Packages.gz"
    local tmp tmpgz

    mkdir -p "$dist_bin"

    local scan_arch="amd64"
    [ "$bindir" = "binary-all" ] && scan_arch="all"

    tmp="$(make_temp "$packages")"
    if ! ( cd "$APT_DIR" && dpkg-scanpackages \
            --multiversion --arch "$scan_arch" \
            "pool/$COMPONENT" ) > "$tmp" 2>/dev/null; then
        # --arch साथ कुछ पुराने dpkg-dev पर न चले तो सामान्य रूप से
        if ! ( cd "$APT_DIR" && dpkg-scanpackages "pool/$COMPONENT" ) > "$tmp" 2>/dev/null; then
            echo "[ERROR] dpkg-scanpackages विफल ($suite/$bindir) — पुराना index वैसा ही रहेगा।"
            return 1
        fi
    fi

    if [ ! -s "$tmp" ]; then
        echo "[WARN] $suite/$bindir के लिए Packages खाली — पुराना index नहीं बदला।"
        return 0
    fi

    tmpgz="$(make_temp "$packages_gz")"
    gzip -9 -c "$tmp" > "$tmpgz"

    mv -f "$tmp" "$packages"
    mv -f "$tmpgz" "$packages_gz"
    echo "[OK] Regenerated: dists/$suite/$COMPONENT/$bindir/Packages(.gz)"
    return 0
}

for suite in "${SUITES[@]}"; do
    build_packages "$suite" "binary-amd64" || exit 1
    build_packages "$suite" "binary-all" || exit 1
done

# ---------------------------------------------------------
# 4. Release फ़ाइलें (दोनों binary folders के checksums)
# ---------------------------------------------------------
gen_hash() {
    # $1 = algorithm (md5sum/sha1sum/sha256sum), $2 = file, $3 = relative path
    local sum size
    sum="$($1 "$2" | cut -d' ' -f1)"
    size="$(stat -c%s "$2")"
    printf '  %s %s %s\n' "$sum" "$size" "$3"
}

for suite in "${SUITES[@]}"; do
    DIST_DIR="$APT_DIR/dists/$suite"
    RELEASE="$DIST_DIR/Release"
    RELEASE_TMP="$(make_temp "$RELEASE")"

    {
        echo "Architectures: amd64 all"
        echo "Codename: $suite"
        echo "Components: $COMPONENT"
        echo "Date: $(LC_ALL=C date -u '+%a, %d %b %Y %H:%M:%S +0000')"
        echo "Suite: $suite"
        for alg in MD5Sum SHA1 SHA256; do
            echo "$alg:"
            for bindir in binary-amd64 binary-all; do
                for f in Packages Packages.gz; do
                    target="$DIST_DIR/$COMPONENT/$bindir/$f"
                    [ -f "$target" ] || continue
                    case "$alg" in
                        MD5Sum) gen_hash md5sum "$target" "$COMPONENT/$bindir/$f" ;;
                        SHA1)   gen_hash sha1sum "$target" "$COMPONENT/$bindir/$f" ;;
                        SHA256) gen_hash sha256sum "$target" "$COMPONENT/$bindir/$f" ;;
                    esac
                done
            done
        done
    } > "$RELEASE_TMP"

    mv -f "$RELEASE_TMP" "$RELEASE"
    echo "[OK] Regenerated: dists/$suite/Release"

    for sig in InRelease Release.gpg; do
        [ -f "$DIST_DIR/$sig" ] && echo "[WARN] पुरानी signature अब मान्य नहीं: dists/$suite/$sig"
    done
done

echo "[WARN] Sign किए बिना push न करें — वरना apt update पर hash/NO_PUBKEY त्रुटि आएगी।"

# ---------------------------------------------------------
# 5. Signing commands (चारों सूट, एक ही लूप)
# ---------------------------------------------------------
cat <<SIGNING_INFO

========================================
 अब SIGN करना ज़रूरी है (private key से)
========================================

  KEY_ID=<अपनी KEY-ID>
  cd "$APT_DIR/dists"

  for suite in ${SUITES[*]}; do
      ( cd "\$suite" \\
        && gpg --yes --default-key "\$KEY_ID" --clearsign -o InRelease Release \\
        && gpg --yes --default-key "\$KEY_ID" -abs -o Release.gpg Release \\
        && echo "[OK] signed: \$suite" )
  done

  # key मिलान जाँचें (दोनों fingerprint एक ही होने चाहिए):
  gpg --show-keys --with-colons "$APT_DIR/dm-office-translator-apt-public.asc" \\
      | awk -F: '/^fpr:/{print \$10; exit}'
  gpg --list-keys --with-colons "\$KEY_ID" | awk -F: '/^fpr:/{print \$10; exit}'

फिर changes commit करके gh-pages branch पर push करें।
Users को नया version तभी दिखेगा जब वे apt update चलाएँगे।

========================================
 DONE (unsigned)
========================================
SIGNING_INFO
