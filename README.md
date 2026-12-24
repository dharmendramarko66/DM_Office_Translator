# DM Office Translator

**Smart Office Hybrid Translator (SOHT) & Smart Dictionary Manager**\
**स्मार्ट ऑफिस हाइब्रिड ट्रांसलेटर एवं स्मार्ट डिक्शनरी मैनेजर**

[![Version](https://img.shields.io/badge/version-3.17.2-blue)](#version-history)
[![Status](https://img.shields.io/badge/status-stable-success)](#)
[![Platform](https://img.shields.io/badge/platform-Ubuntu%2024.04%2B-orange)](#system-requirements)

> अंग्रेज़ी ↔ हिन्दी डेटा एंट्री के काम को तेज़, आसान और व्यवस्थित बनाने वाला Ubuntu
> आधारित टूल।

| जानकारी | विवरण |
|---|---|
| **वर्तमान संस्करण** | 3.17.2 Stable |
| **स्थिति** | Stable Release |
| **प्लेटफ़ॉर्म** | Ubuntu Linux 24.04 LTS एवं बाद के संस्करण |
| **डेवलपर** | Dharmendra Marko |
| **आर्किटेक्चर** | `all` (amd64 एवं arm64 — एक ही `.deb`) |

## विषय-सूची

-   [परिचय](#परिचय)
-   [मुख्य विशेषताएँ](#मुख्य-विशेषताएँ)
-   [त्वरित शुरुआत](#त्वरित-शुरुआत)
-   [कीबोर्ड शॉर्टकट](#कीबोर्ड-शॉर्टकट)
-   [इंस्टॉलेशन](#इंस्टॉलेशन)
-   [Smart Dictionary Manager](#smart-dictionary-manager)
-   [Dictionary Synchronization](#dictionary-synchronization)
-   [Privacy एवं Offline Mode](#privacy-एवं-offline-mode)
-   [अपग्रेड कैसे करें](#अपग्रेड-कैसे-करें)
-   [अनइंस्टॉलेशन](#अनइंस्टॉलेशन)
-   [समस्या-निवारण](#समस्या-निवारण--troubleshooting)
-   [टेस्ट चलाना](#टेस्ट-चलाना--running-the-tests)
-   [फ़ीडबैक](#फ़ीडबैक--feedback)
-   [सिस्टम आवश्यकताएँ](#सिस्टम-आवश्यकताएँ)
-   [प्रोजेक्ट संरचना](#प्रोजेक्ट-संरचना)
-   [संस्करण इतिहास](#संस्करण-इतिहास)
-   [Roadmap](#roadmap)
-   [डेवलपर एवं Release जानकारी](#डेवलपर-एवं-release-जानकारी)

## परिचय

**DM Office Translator** लिनक्स के लिए एक hybrid productivity toolkit है।
इसमें दो मुख्य घटक शामिल हैं:

-   **Smart Office Hybrid Translator (SOHT):** English → Hindi और Hindi
    → English अनुवाद।
-   **Smart Dictionary Manager:** दोनों दिशाओं की offline dictionaries को
    जोड़ने, खोजने, संपादित करने और हटाने का GUI टूल।

यह टूल विशेष रूप से निजी/शासकीय कार्यालयों में डेटा एंट्री के कार्य को
सरल, सटीक और तेज़ बनाने के उद्देश्य से विकसित किया गया है।

## मुख्य विशेषताएँ

### 1. दो-तरफ़ा अनुवाद

-   **English → Hindi (E2H):** `Alt + Space`
-   **Hindi → English (H2E):** `Alt + H`
-   Dictionary आधारित offline-first अनुवाद।
-   इंटरनेट उपलब्ध होने पर unresolved शब्दों के लिए online fallback।
-   अलग-अलग दिशाओं के लिए समर्पित hybrid dictionaries।

### 2. Smart Dictionary Manager

-   E2H और H2E दोनों dictionaries का प्रबंधन।
-   नए शब्द जोड़ना, मौजूदा शब्द संपादित करना और हटाना।
-   Live Search एवं typing के दौरान suggestions।
-   Ubuntu Applications Menu से सीधे लॉन्च।

### 3. सुविधाजनक शॉर्टकट

इंस्टॉलेशन के दौरान आवश्यक keyboard shortcuts अपने आप configure किए जाते हैं।
शॉर्टकट की स्थिति जाँचने और उन्हें दोबारा configure करने के लिए अलग command भी
उपलब्ध है।

### 4. Online Mode

`Alt + T` से Online mode चालू/बंद किया जा सकता है। इस mode में dictionary को
छोड़कर Google translation का उपयोग किया जाता है।

### 5. पूरी फ़ाइल का अनुवाद (Batch)

एक बार में पूरी फ़ाइल का अनुवाद — मूल फ़ाइल कभी नहीं बदलती, नतीजा नई फ़ाइल में जाता है।

| फ़ॉर्मैट | क्या अनुवाद होता है |
|---|---|
| `.csv` / `.tsv` | चुना हुआ कॉलम या सारे सेल; header वैसा ही रहता है |
| `.xlsx` | चुना हुआ कॉलम, सभी sheets, formatting वैसी ही |
| `.txt` / `.md` | पंक्ति-दर-पंक्ति (खाली पंक्तियाँ वैसी ही) |
| `.docx` | paragraph और table cells, style वैसा ही |
| `.odt` | paragraph और table cells, paragraph style वैसा ही (odfpy से) |
| `.ods` | चुना हुआ कॉलम या सारे सेल, header वैसा ही (odfpy से) |

- ऐप में **फ़ाइल** बटन से: फ़ाइल चुनें → कॉलम (खाली छोड़ें तो सारे सेल) → दिशा →
  **पहले 5 दिखाएँ** → ठीक लगे तो **अनुवाद करें और सहेजें**।
- संख्याएँ, कोड, तारीख़ और सिर्फ़ चिह्न वाले सेल छोड़ दिए जाते हैं।
- Excel/Word के लिए `python3-openpyxl` और `python3-docx`, ODT/ODS के लिए `python3-odf`
  (तीनों Recommends में हैं)। `python3-odf` न हो तो ODT/ODS का काम LibreOffice से चलता है।

टर्मिनल से वही काम:

``` bash
dm-office-tools-batch report.csv --column name
dm-office-tools-batch letter.docx --direction E2H
dm-office-tools-batch list.xlsx --column "नाम" --out /tmp/out.xlsx
dm-office-tools-batch data.csv --preview      # कुछ नहीं लिखता, सिर्फ़ दिखाता है
```

### 6. पुराना फ़ॉन्ट (Kruti Dev 010) → यूनिकोड

बहुत सारी सरकारी फ़ाइलें Kruti Dev 010 जैसे पुराने फ़ॉन्ट में टाइप होती हैं। उनमें
हिंदी देवनागरी में सहेजी ही नहीं होती — फ़ाइल के अंदर `esjk uke jke gSA` जैसे
अंग्रेज़ी अक्षर रहते हैं और फ़ॉन्ट उन पर हिंदी आकार बना देता है।

- बैच अनुवाद में यह पहचान अपने आप होती है: फ़ाइल का फ़ॉन्ट नाम या उसका पाठ
  देखकर पता चलता है कि पुराना एनकोडिंग है, फिर पहले यूनिकोड देवनागरी बनती है
  और उसके बाद अनुवाद होता है।
- ऐप के **फ़ाइल** डायलॉग में "पुराना फ़ॉन्ट (Kruti Dev) → पहले यूनिकोड में बदलें"
  चेकबॉक्स चालू रहता है।
- अलग कमांड भी है (सिर्फ़ यूनिकोड बनाना है, अनुवाद नहीं):

``` bash
dm-office-tools-legacy Application.odt
dm-office-tools-legacy letter.docx --out /tmp/unicode.docx
dm-office-tools-legacy data.csv --preview
```

- बदलाव पूरी तरह offline है (`vendor/krutidev_unicode`, MIT लाइसेंस)।
- सिर्फ़ **Kruti Dev 010** समर्थित है; DevLys 010, चाणक्य आदि की मैपिंग अलग होती है।

### 6. हिस्ट्री, पसंदीदा और क्लिपबोर्ड देखें

- हर सफ़ल अनुवाद अपने आप सहेजा जाता है (`~/.dm_office_tools/history.json`) — कहीं
  नेटवर्क पर नहीं जाता। पुराने अपने आप हटते हैं, ★ लगाई प्रविष्टियाँ कभी नहीं।
- **हिस्ट्री** बटन से पिछले अनुवाद देखें, खोजें, ★ लगाएँ या किसी पुराने अनुवाद को
  एक क्लिक में फिर से खोलें।
- **क्लिपबोर्ड देखें** (Settings में चालू करें): कहीं से भी टेक्स्ट कॉपी करते ही वह
  अपने आप इनपुट में आकर अनुवाद हो जाता है।

### 7. Dictionary Manager में नया

- **खोजें और बदलें:** एक साथ कई प्रविष्टियों में शब्द या अर्थ बदलें (पहले गिनती दिखती है)।
- **रीडू:** Undo के बाद बदलाव फिर लागू करें।
- **आँकड़े:** कुल प्रविष्टियाँ, खाली अर्थ, दोहरे अर्थ, सबसे लंबा शब्द, श्रेणी के अनुसार गिनती।
- **CSV:** पूरी dictionary Excel में खुलने वाली CSV में निर्यात करें।

## त्वरित शुरुआत

इंस्टॉलेशन के बाद सामान्य उपयोग के लिए:

| काम | शॉर्टकट |
|---|---|
| English से Hindi | `Alt + Space` |
| Hindi से English | `Alt + H` |
| Online mode चालू/बंद | `Alt + T` |
**Dictionary में बदलाव करना हो:** Ubuntu Applications Menu से
`DM Office Translator` खोलें — उसी में Dictionary Manager है।
(सिर्फ़ Dictionary Manager अलग window में चाहिए तो `dm-office-tools-dictionary`।)

**संवेदनशील दस्तावेज़ों पर काम करना हो:** [Offline-only
Mode](#privacy-एवं-offline-mode) सक्रिय करें।

## कीबोर्ड शॉर्टकट

| शॉर्टकट | कार्य | Command |
|---|---|---|
| **Alt + Space** | English → Hindi Translation | `/usr/bin/dm-office-tools-e2h` |
| **Alt + H** | Hindi → English Translation | `/usr/bin/dm-office-tools-h2e` |
| **Alt + T** | Online mode चालू/बंद (dictionary skip करके Google अनुवाद) | `/usr/bin/dm-office-tools-translit` |

> शॉर्टकट system-installed translators को
> `/usr/share/dm-office-tools/stable/` से चलाते हैं।

### मोड देखें और बदलें

``` bash
dm-office-tools-mode                  # अभी कौन सा मोड चालू है
dm-office-tools-mode online           # ऑनलाइन (dictionary skip, पूरा Google)
dm-office-tools-mode dict-online      # डिस्कनरी + ऑनलाइन (बचे शब्द Google से)
dm-office-tools-mode dict-offline     # डिस्कनरी + ऑफलाइन (कोई network नहीं)
```

### शॉर्टकट की जाँच और सुधार

``` bash
# मौजूदा shortcut स्थिति देखें
dm-office-tools-shortcuts status

# Shortcuts को configure / दोबारा सेट करें
dm-office-tools-shortcuts

# Shortcuts का परीक्षण करें
dm-office-tools-shortcuts test
```

## इंस्टॉलेशन

### तरीका 1: Double-click से (अनुशंसित)

1.  GitHub Releases से `dm-office-tools_3.17.2_all.deb` डाउनलोड करें।
2.  Downloads फ़ोल्डर खोलें।
3.  `.deb` फ़ाइल पर Double-click करें।
4.  Ubuntu Software / App Center खुलने पर **Install** पर क्लिक करें।
5.  पूछे जाने पर सिस्टम पासवर्ड दर्ज करें।
6.  इंस्टॉलेशन के बाद Applications Menu में **DM Office Translator** उपलब्ध
    होगा।

### तरीका 2: Terminal से

यदि Double-click करने पर graphical installer नहीं खुलता, तो Terminal में
चलाएँ:

``` bash
cd ~/Downloads
sudo apt install ./dm-office-tools_3.17.2_all.deb
```

### इंस्टॉलेशन की पुष्टि

``` bash
dpkg -s dm-office-tools | grep -E "Package:|Version:|Status:"
```

अपेक्षित जानकारी:

``` text
Package: dm-office-tools
Status: install ok installed
Version: 3.17.2
```

संस्करण जाँचने के लिए:

``` bash
dm-office-tools --version
dm-office-tools-e2h --version
dm-office-tools-h2e --version
```

### इंस्टॉलेशन के बाद उपलब्ध घटक

-   English → Hindi Translator (SOHT)
-   Hindi → English Translator (SOHT)
-   English → Hindi Dictionary
-   Hindi → English Dictionary
-   Smart Dictionary Manager (GUI)
-   DM Office Translator और Smart Dictionary Manager के Application Menu
    Launchers
-   `Alt + Space`, `Alt + H` एवं `Alt + T` Keyboard Shortcuts
-   `dm-office-tools-shortcuts` — शॉर्टकट जाँचने/फिर से सेट करने का कमांड

## Smart Dictionary Manager

Smart Dictionary Manager एक GUI आधारित टूल है, जिससे आप अपनी offline
dictionaries को अपनी आवश्यकता के अनुसार प्रबंधित कर सकते हैं।

| Dictionary | फ़ाइल | उपयोग |
|---|---|---|
| **E2H** | `english_to_hindi_dictionary.txt` | English → Hindi शब्द |
| **H2E** | `hindi_to_english_dictionary.txt` | Hindi → English शब्द |
### उपलब्ध कार्य

-   **Add:** नए शब्द और उनके अर्थ जोड़ें।
-   **Edit / Update:** मौजूदा शब्द या अर्थ बदलें।
-   **Delete:** अनुपयोगी entries हटाएँ।
-   **Live Search:** शब्दों को तुरंत खोजें।
-   **Suggestions:** टाइप करते समय सुझाव प्राप्त करें।

**कैसे खोलें:** Ubuntu Applications Menu → `Smart Dictionary Manager`

## Dictionary Synchronization

`sync-dictionaries.sh` प्रोजेक्ट dictionary और user dictionary को सुरक्षित रूप
से synchronize करता है।

### यह क्या करता है?

-   Project dictionary से केवल नई entries जोड़ता है।
-   User dictionary की मौजूदा entries को overwrite नहीं करता।
-   एक ही शब्द के अलग-अलग अर्थ मिलने पर conflict की जानकारी देता है।
-   User द्वारा किए गए custom बदलाव सुरक्षित रखता है।

### चलाने का तरीका

पहले प्रोजेक्ट के मुख्य फ़ोल्डर में जाएँ:

``` bash
cd ~/DM_Office_Translator
```

फिर चलाएँ:

``` bash
./sync-dictionaries.sh
```

यदि script executable नहीं है:

``` bash
bash sync-dictionaries.sh
```

प्रक्रिया के दौरान E2H और H2E दोनों dictionaries में नई entries तथा conflicts
की संख्या दिखाई जाती है।

## Privacy एवं Offline Mode

DM Office Translator में offline dictionary के साथ online fallback की सुविधा
भी है।

### Online fallback कैसे काम करता है?

-   **English → Hindi:** Dictionary में नहीं मिलने वाले शब्द Google Input
    Tools (`inputtools.google.com`) को भेजे जाते हैं।
-   **Hindi → English:** Unresolved हिन्दी text Google Translate
    (`translate.googleapis.com`) को भेजा जाता है।

Online fallback के समय केवल unresolved शब्द भेजे जाते हैं, पूरा दस्तावेज़ नहीं।

> **महत्वपूर्ण सावधानी:** सरकारी कार्यालय के संवेदनशील दस्तावेज़ों के लिए,
> यदि कोई भी शब्द network पर नहीं भेजना है, तो Offline-only Mode सक्रिय करें।

### Offline-only Mode सक्रिय करना

**तरीका 1 --- केवल एक बार चलाने के लिए:**

``` bash
SOHT_OFFLINE=1 dm-office-tools-e2h
```

**तरीका 2 --- स्थायी रूप से सक्रिय करने के लिए:**

``` bash
mkdir -p ~/.dm_office_tools
touch ~/.dm_office_tools/offline_mode
```

### Online fallback दोबारा चालू करना

``` bash
rm ~/.dm_office_tools/offline_mode
```

Offline-only Mode में केवल local dictionary और built-in phonetic engine
उपयोग होते हैं। कोई network request नहीं भेजी जाती।

## अपग्रेड कैसे करें

पुराना संस्करण हटाने की आवश्यकता नहीं है। नया संस्करण सीधे install किया जा सकता है।
सामान्य upgrade प्रक्रिया में user dictionaries, backups और shortcuts सुरक्षित
रहते हैं।

### तरीका 1: apt से (अनुशंसित)

यह एक ही पैकेज Ubuntu 22.04 LTS (jammy), 24.04 LTS (noble), 26.04 LTS (resolute)
और Debian/Ubuntu आधारित हर सिस्टम पर चलता है (`Architecture: all`)।

**पहली बार सेटअप (एक ही कमांड):**

``` bash
./scripts/install-apt-repo.sh
```

यह GPG key को `/usr/share/keyrings/dm-office-translator.gpg` में रखता है और
`/etc/apt/sources.list.d/dm-office-tools.list` में यह पंक्ति जोड़ता है:

``` text
deb [signed-by=/usr/share/keyrings/dm-office-translator.gpg] https://dharmendramarko66.github.io/DM_Office_Translator/apt-repo/ stable main
```

**आगे के अपडेट:**

``` bash
sudo apt update
sudo apt upgrade
```

अगर `dm-office-tools` "kept back" दिखे, तो सीधे यह चलाएँ:

``` bash
sudo apt install --only-upgrade dm-office-tools
```

अपडेट के बाद संस्करण जाँचें:

``` bash
dm-office-tools --version
```

### तरीका 2: नई `.deb` फ़ाइल से

GitHub Releases से नया `dm-office-tools_x.y.z_all.deb` (या पुराना
`..._amd64.deb`) डाउनलोड करें:

``` bash
sudo apt install ~/Downloads/dm-office-tools_x.y.z_all.deb
dm-office-tools --version
```

### तरीका 3: Project ZIP से (विकासकर्ता / अनुरक्षक)

> **ज़रूरी:** zip को सीधे `rsync` से न लगाएँ — उससे आपकी synced dictionary पुरानी हो सकती है।
> इसके लिए `scripts/apply-update.sh` बनाया गया है, जो `dictionary/` को कभी नहीं छूता:
>
> ```bash
> ./scripts/apply-update.sh ~/Downloads/DM_Office_Translator_vX.Y.Z.zip
> ```


``` bash
cd ~/DM_Office_Translator
git pull origin main

rm -rf ~/dmot-new && mkdir ~/dmot-new
unzip -q ~/Downloads/DM_Office_Translator_vX.Y.Z.zip -d ~/dmot-new
rsync -a ~/dmot-new/ ~/DM_Office_Translator/

chmod +x sync-dictionaries.sh scripts/cleanup.sh packaging/build-deb.sh packaging/update-apt-repo.sh \
  stable/run_english_to_hindi.sh stable/run_hindi_to_english.sh stable/hindi_to_english_hybrid.py \
  stable/smart_dictionary_manager.py packaging/DEBIAN/postinst packaging/DEBIAN/postrm \
  packaging/DEBIAN/prerm packaging/usr/bin/dm-office-tools* \
  packaging/usr/share/dm-office-tools/stable/run_english_to_hindi.sh \
  packaging/usr/share/dm-office-tools/stable/run_hindi_to_english.sh \
  packaging/usr/share/dm-office-tools/stable/hindi_to_english_hybrid.py \
  packaging/usr/share/dm-office-tools/stable/smart_dictionary_manager.py \
  packaging/usr/share/dm-office-tools/stable/dm_office_app.py

python3 -m pytest tests -q
sudo apt install ~/Downloads/dm-office-tools_X.Y.Z_all.deb
```

### अपग्रेड के बाद क्या जाँचें?

1.  **Dictionary:** Install के समय project की नई entries user dictionary
    में जुड़ती हैं। आपकी अपनी entries बनी रहती हैं। बदलाव से पहले
    `~/.dm_office_tools/dictionary/*.bak-*` में backup बनता है।

2.  **Shortcuts:** जाँचने के लिए:

    ``` bash
    dm-office-tools-shortcuts status
    ```

    दोबारा configure करने के लिए:

    ``` bash
    dm-office-tools-shortcuts
    ```

3.  **पुराना संस्करण वापस लाना:** Releases पेज से पुरानी `.deb` डाउनलोड करके
    install करें। Dictionary और backups सुरक्षित रहते हैं।

4.  **समस्या आने पर:** `~/.dm_office_tools/last_error.log` देखें और GitHub
    Issues पर समस्या दर्ज करें।

## अनइंस्टॉलेशन

यदि DM Office Translator `.deb` package से install किया गया है, तो
Terminal में चलाएँ:

``` bash
sudo apt remove dm-office-tools
```

इससे installed application components हट जाते हैं:

-   E2H एवं H2E Translator files
-   Smart Dictionary Manager App और Menu Launchers
-   SOHT Keyboard Shortcuts (`Alt + Space` एवं `Alt + H`)
-   Legacy `~/.dm_office_tools/current/` runtime directory, यदि मौजूद हो

### User Data सुरक्षित रहता है

अनइंस्टॉल करने पर निम्न user data हटाया नहीं जाता:

-   `~/.dm_office_tools/dictionary/` --- User dictionaries
-   `~/.dm_office_tools/backup/` --- User backups

## समस्या-निवारण / Troubleshooting

कुछ ठीक न लगे तो पहले ये जाँचें:

``` bash
# 1. संस्करण
dm-office-tools --version

# 2. शॉर्टकट सेट हैं या नहीं
dm-office-tools-shortcuts status

# 3. शॉर्टकट फिर से सेट करें
dm-office-tools-shortcuts

# 4. क्लिपबोर्ड से अनुवाद का परीक्षण
dm-office-tools-shortcuts test
```

**Online mode काम न करे तो:**

``` bash
# पिछली विफलता के कारण Google 10 मिनट तक बंद रह सकता है
cat ~/.dm_office_tools/google_failure_until
rm -f ~/.dm_office_tools/google_failure_until
```

**कोई त्रुटि दिखे तो:** `~/.dm_office_tools/last_error.log` देखें और उसकी
जानकारी GitHub Issues पर भेजें:
https://github.com/dharmendramarko66/DM_Office_Translator/issues

## टेस्ट चलाना / Running the tests

``` bash
cd ~/DM_Office_Translator
python3 -m pytest tests -q
```

72 tests — अनुवाद, dictionary, phonetic engines, CSS और संस्करण की जाँच।

## फ़ीडबैक / Feedback

सुझाव या समस्या GitHub Issues पर लिखें — हम मिलकर समाधान करेंगे:
https://github.com/dharmendramarko66/DM_Office_Translator/issues

## सिस्टम आवश्यकताएँ

| घटक | आवश्यकता |
|---|---|
| Operating System | Ubuntu 24.04 LTS या बाद का संस्करण |
| Architecture | amd64 (64-bit) |
| Python | Python 3.12 या बाद का संस्करण |
| Python Packages | `python3-requests`, `python3-gi`, `gir1.2-gtk-3.0` |
| Desktop Environment | GNOME |
| Clipboard Utility | `wl-clipboard` |
| Disk Space | 20 MB से कम (backup files को छोड़कर) |
| Internet | वैकल्पिक; offline dictionary के लिए आवश्यक नहीं |

## प्रोजेक्ट संरचना

GitHub repository में stable application files, dictionaries और Debian
packaging का ढाँचा:

``` text
DM_Office_Translator/
├── README.md
├── CHANGELOG.md
├── LICENSE
├── sync-dictionaries.sh
├── scripts/
│   └── cleanup.sh
├── stable/
│   ├── soht_version.py
│   ├── dm_office_app.py
│   ├── english_to_hindi_hybrid.py
│   ├── hindi_to_english_hybrid.py
│   ├── translation_providers.py
│   ├── dictionary_mirror.py
│   ├── smart_dictionary_manager.py
│   ├── run_english_to_hindi.sh
│   └── run_hindi_to_english.sh
├── dictionary/
│   ├── english_to_hindi_dictionary.txt
│   └── hindi_to_english_dictionary.txt
├── tests/
│   ├── test_translate.py
│   ├── test_dictionary.py
│   ├── test_phonetic_engines.py
│   ├── test_css.py
│   └── test_version.py
├── apt-repo/
└── packaging/
    ├── DEBIAN/
    │   ├── control
    │   ├── postinst
    │   ├── prerm
    │   └── postrm
    ├── usr/
    │   ├── bin/
    │   │   ├── dm-office-tools
    │   │   ├── dm-office-tools-e2h
    │   │   ├── dm-office-tools-h2e
    │   │   ├── dm-office-tools-dictionary
    │   │   ├── dm-office-tools-translit
    │   │   └── dm-office-tools-shortcuts
    │   └── share/
    │       ├── applications/
    │       │   └── dm-office-tools.desktop
    │       └── dm-office-tools/
    │           ├── stable/
    │           └── dictionary/
    ├── build-deb.sh
    └── update-apt-repo.sh
```

### मुख्य Directories

| Directory | उद्देश्य |
|---|---|
| `stable/` | E2H, H2E Translator runtime और Dictionary Manager |
| `dictionary/` | E2H एवं H2E user dictionary source files |
| `packaging/` | Debian package metadata, launchers और build scripts |
| `packaging/usr/share/dm-office-tools/` | Installed stable runtime और dictionaries का package location |
| `tests/` | Project के automated tests |
| `apt-repo/` | Signed APT repository |

### Runtime Location

Installed translators इस path का उपयोग करते हैं:

``` text
/usr/share/dm-office-tools/stable/
```

## संस्करण इतिहास

| Version | स्थिति | मुख्य बदलाव |
|---|---|---|
| **3.17.2** | Current Stable | देवनागरी फ़ॉन्ट stack, "मोटा पाठ हल्का करें" विकल्प और फ़ॉन्ट रेंडरिंग सुधार |
| **3.17.1** | Previous Release | पुराना फ़ॉन्ट (Kruti Dev 010) → यूनिकोड, फिर अनुवाद |
| **3.17.0** | Previous Release | ODT और ODS फ़ाइलों का अनुवाद (odfpy, न हो तो LibreOffice) |
| **3.16.0** | Previous Release | Batch फ़ाइल अनुवाद, हिस्ट्री/पसंदीदा, क्लिपबोर्ड देखें, Manager में खोजें-बदलें/रीडू/आँकड़े/CSV |
| **3.15.8** | Previous Release | `apply-update.sh`: rsync की ज़रूरत नहीं (tar), wrapper वाली zip भी चलती है |
| **3.15.7** | Previous Release | README की पुरानी version/बैज ठीक, 3.15.6 का commit |
| **3.15.6** | Previous Release | E2H: अंत का "ा" / "a" सुधार (अधरखुआ, महुआ) |
| **3.15.5** | Previous Release | देवनागरी विराम-चिह्न (। ॥ ॰) के साथ dictionary मैचिंग |
| **3.15.4** | Previous Release | Auto-Capitalize बंद हो तो पूरा आउटपुट छोटे अक्षरों में |
| **3.15.3** | Previous Release | H2E online में दोहरा स्पेस; translit status read-only |
| **3.15.2** | Previous Release | तीन मोड अलग: Online / Dictionary+Online / Dictionary+Offline |
| **3.15.1** | Previous Release | H2E: बचे शब्द लिप्यंतरण, अनुवाद नहीं; CI सुधार |
| **3.15.0** | Previous Release | `Architecture: all` — एक `.deb` amd64 + arm64; multi-suite apt |
| **3.14.15** | Previous Release | H2E मोड, timeout, ZIP import, संक्षेप सुरक्षित |
| **3.14.14** | Previous Release | 11 stability fixes (छोटी स्क्रीन, swap, प्रिंट, थ्रेड) |
| **3.14.13** | Previous Release | स्टार्टअप crash (Gio `gtk-theme-name`) ठीक |
| **3.14.12 – 3.13.4** | Previous Releases | विवरण `CHANGELOG.md` में |
| **3.12.3** | Previous Release | उलटी key normalized |
| **3.12.2** | Previous Release | नामों के बड़े अक्षर सुरक्षित |
| **3.12.1** | Previous Release | क्ष cluster, input normalization |
| **3.12.0** | Previous Release | क्ष cluster, nukta सफ़ाई |
| **3.11.3** | Previous Release | जुड़े शब्द लिप्यंतरण |
| **3.11.2** | Previous Release | जुड़े शब्दों में लाल रंग |
| **3.11.1** | Previous Release | डैश सफ़ाई |
| **3.11.0** | Previous Release | duplicate की एक सूची |
| **3.10.9** | Previous Release | वही अर्थ चुपचाप छूटे |
| **3.10.8** | Previous Release | duplicate पर एक सवाल |
| **3.10.7** | Previous Release | सीधे डायलॉग |
| **3.10.6** | Previous Release | मुख्य ऐप में बटन |
| **3.10.5** | Previous Release | फालतू सूचना हटाई |
| **3.10.4** | Previous Release | भाषा पहले, सारांश बाद |
| **3.10.3** | Previous Release | bulk add सुधार |
| **3.10.2** | Previous Release | डायलॉग साफ़ |
| **3.10.1** | Previous Release | हटाया शब्द दबता है |
| **3.10.0** | Previous Release | blocked words |
| **3.9.9** | Previous Release | blocked words |
| **3.9.8** | Previous Release | dictionary सुरक्षित |
| **3.9.7** | Previous Release | हटाया शब्द सुझाव से हटे |
| **3.9.6** | Previous Release | कैपिटलाइजेशन सुधार |
| **3.9.5** | Previous Release | डार्क थीम सुधार |
| **3.9.4** | Previous Release | लाइट योजना |
| **3.9.3** | Previous Release | परिणाम का base रंग |
| **3.9.2** | Previous Release | इनपुट का रंग |
| **3.9.1** | Previous Release | H2E के पाँच नियम |
| **3.9.0** | Previous Release | आँकड़े ताज़ा |
| **3.8.99** | Previous Release | Bulk add सुधार |
| **3.8.98** | Previous Release | Duplicate विकल्प |
| **3.8.97** | Previous Release | Bulk में भाषा पहचान |
| **3.8.96** | Previous Release | Total Entries bold |
| **3.8.95** | Previous Release | दोनों dictionary के आँकड़े |
| **3.8.94** | Previous Release | LANG_FILE सुधार |
| **3.8.93** | Previous Release | द्विभाषी Manager |
| **3.8.92** | Previous Release | बराबर चौड़ाई |
| **3.8.91** | Previous Release | बटन कम, साइज़ आधा |
| **3.8.90** | Previous Release | हेडर बटन हटाए |
| **3.8.89** | Previous Release | हिन्दी preedit सुझाव |
| **3.8.88** | Previous Release | सुझाव पक्के |
| **3.8.87** | Previous Release | GLib import सुधार |
| **3.8.86** | Previous Release | Manager तेज़ |
| **3.8.85** | Previous Release | बैनर गैप |
| **3.8.84** | Previous Release | सुझाव नाम, 76 px |
| **3.8.83** | Previous Release | दूरी कम (92 px) |
| **3.8.82** | Previous Release | नया आइकन, बराबर दूरी |
| **3.8.81** | Previous Release | Feedback एक पंक्ति में |
| **3.8.80** | Previous Release | भाषा के अनुसार नाम |
| **3.8.79** | Previous Release | पारदर्शी PNG लोगो |
| **3.8.78** | Previous Release | Feedback बटन |
| **3.8.77** | Previous Release | Tab से बटनों पर |
| **3.8.76** | Previous Release | विकल्प शॉर्टकट में भी |
| **3.8.75** | Previous Release | शॉर्टकट सूची सुधार |
| **3.8.74** | Previous Release | shortcuts fix |
| **3.8.73** | Previous Release | नाम-उपसर्ग (राजकुमार आदि) |
| **3.8.72** | Previous Release | लाल शब्द फिर दिखने लगे |
| **3.8.71** | Previous Release | Hareeshchandra सुधार |
| **3.8.70** | Previous Release | ऐप खुलने की गड़बड़ ठीक |
| **3.8.69** | Previous Release | About में हाशिया |
| **3.8.68** | Previous Release | दोहरा Online Mode विकल्प हटाया |
| **3.8.67** | Previous Release | तीनों बॉक्स बराबर |
| **3.8.66** | Previous Release | कैपिटलाइजेशन व स्पेस सुधार |
| **3.8.65** | Previous Release | H2E लिप्यंतरण (Bharat Sarkar) |
| **3.8.64** | Previous Release | नुक़्ता (Ladka, Bada) |
| **3.8.63** | Previous Release | स्वतः भाषा पहचान |
| **3.8.62** | Previous Release | श्रेणी बाँटने के नियम |
| **3.8.61** | Previous Release | Manager एक ही बार खुले |
| **3.8.60** | Previous Release | श्रेणी-फ़िल्टर |
| **3.8.59** | Previous Release | तेज़ manager, 7 श्रेणियाँ, श्रेणी बाँटें |
| **3.8.58** | Previous Release | जगदम्बा, दुर्गा |
| **3.8.57** | Previous Release | संदीप, रामदीन |
| **3.8.56** | Previous Release | ऐप खुलने की गड़बड़ ठीक |
| **3.8.55** | Previous Release | तीन स्पष्ट मोड |
| **3.8.54** | Previous Release | footer में मोड सारांश |
| **3.8.53** | Previous Release | Alt+T पर ऑफलाइन-ओनली बंद |
| **3.8.52** | Previous Release | ऑफलाइन-ओनली बटन |
| **3.8.51** | Previous Release | `dm-office-tools-mode` कमांड |
| **3.8.50** | Previous Release | Google Input Tools opt-in |
| **3.8.49** | Previous Release | अंत का 'ा' online परिणाम पर भी |
| **3.8.48** | Previous Release | अनुस्वार (कंसा, संसा) |
| **3.8.47** | Previous Release | अंत का i/u दीर्घ (तिलसनी) |
| **3.8.46** | Previous Release | E2H प्रत्यय-नियम (विकास, रानी, कुमार) |
| **3.8.45** | Previous Release | E2H अंत का स्वर (Kamla → कमला) |
| **3.8.44** | Previous Release | H2E मात्रा-इंजन (Kamla, Jagdeesh, v/w) |
| **3.8.43** | Previous Release | ऑ/ऍ मात्राएँ |
| **3.8.42** | Previous Release | -ndra नाम, A10 → ए10, हिन्दी खोज |
| **3.8.41** | Previous Release | apply-update.sh permissions |
| **3.8.40** | Previous Release | सुरक्षित apply — dictionary सुरक्षित |
| **3.8.39** | Previous Release | आइकन 32 px |
| **3.8.38** | Previous Release | आइकन सही माप में छोटा दिखने लगा |
| **3.8.37** | Previous Release | आइकन का आकार 22 px किया |
| **3.8.36** | Previous Release | बैनर के तीनों बटनों पर रंगीन आइकन |
| **3.8.35** | Previous Release | package में सिर्फ़ 9 ज़रूरी फ़ाइलें |
| 3.8.30 | Previous | विस्तृत README ढाँचा, Version History, shortcuts और project structure वापस |
| 3.8.28 | Previous | मुख्य विशेषताएँ जोड़ी गईं |
| 3.8.27 | Previous | README और CHANGELOG संक्षिप्त किए |
| 3.8.26 | Previous | तेज़ startup |
| 3.8.25 | Previous | Dock में दूसरा icon हटाया |
| 3.8.24 | Previous | Single instance |
| 3.8.23 | Previous | नाम पहले जैसा किया |
| 3.8.22 | Previous | तटस्थ कार्यालय नाम |
| 3.8.21 | Previous | कार्यालय का नाम code से हटाया |
| 3.8.20 | Previous | About में पूरी जानकारी |
| 3.8.19 | Previous | Swap केवल ⇄ icon |
| 3.8.18 | Previous | Swap button बीच में |
| 3.8.17 | Previous | Ctrl+C चयन के अनुसार |
| 3.8.16 | Previous | Shortcut repair command |
| 3.8.15 | Previous | Manager बंद होने पर buttons का अनावश्यक बदलाव रोका |
| 3.8.14 | Previous | Help / About / Language captions ठीक किए |
| 3.8.13 | Previous | White box में कहीं भी क्लिक |
| 3.8.12 | Previous | Input box में कहीं भी क्लिक |
| 3.8.11 | Previous | दोनों दिशाओं में red words |
| 3.8.10 | Previous | Red words का रंग ठीक किया |
| 3.8.9 | Previous | Input और Translation text बड़ा |
| 3.8.8 | Previous | पूरे software में बड़े अक्षर |
| 3.8.7 | Previous | Buttons की भाषा एक जैसी |
| 3.8.6 | Previous | तीनों buttons चित्र के अनुसार |
| 3.8.5 | Previous | Modern theme |
| 3.8.4 | Previous | Banner design ठीक किया |
| 3.8.3 | Previous | Banner design |
| 3.8.2 | Previous | Dictionary cache से तेज़ी |
| 3.8.1 | Previous | Logo और font सुधार |
| 3.8.0 | Previous | Curved tricolour |
| 3.7.2 | Previous | केवल रंग और logo बदले |
| 3.7.1 | Previous | v3.7.0 वापस लिया |
| 3.7.0 | Previous | नया colour scheme |
| 3.6.2 | Previous | अनुपयोगी files हटाईं |
| 3.6.1 | Previous | Project cleanup |
| 3.6.0 | Previous | भाषा button |
| 3.5.0 | Previous | Buttons अधिक रंगीन और पढ़ने योग्य |
| 3.4.2 | Previous | Startup bug ठीक |
| 3.4.1 | Previous | Startup समस्या ठीक |
| 3.4.0 | Previous | नया Dashboard UI |
| 3.3.0 | Previous | एक App में Translator, Dictionary और Shortcuts |
| 3.2.0 | Previous | English output sentence case |
| 3.1.9 | Previous | तीन translation providers और fallback |
| 3.1.8 | Previous | Online mode fallback दिखाई देने लगा |
| 3.1.7 | Previous | Upgrade पर dictionary mirror |
| 3.1.6 | Previous | Bulk Add summary पूरी |
| 3.1.5 | Previous | Bulk Add duplicate पर user का निर्णय |
| 3.1.4 | Previous | Search box ठीक |
| 3.1.3 | Previous | Search box केवल आवश्यकता पर |
| 3.1.2 | Previous | Suggestions की filtering ठीक |
| 3.1.1 | Previous | Typing के दौरान auto-suggestions |
| 3.1.0 | Previous | Dictionary Manager में बड़ा सुधार |
| 3.0.8 | Previous | Dictionary values एकरूप |
| 2.0.12 | Previous | Alt+T Online mode --- dictionary skip |
| 2.0.11 | Previous | Transliteration mode |
| 2.0.10 | Previous | Vowel से शुरू होने वाले शब्द ठीक |
| 2.0.9 | Previous | Alt+Space conflict का समाधान |
| 2.0.8 | Previous | Software का नाम हर जगह DM Office Translator |

## Roadmap

-   Dictionaries में निरंतर सुधार एवं विस्तार।
-   अतिरिक्त भाषाओं का समर्थन।
-   Automation और performance optimization में सुधार।

## लाइसेंस

DM Office Translator, repository की `LICENSE` फ़ाइल में दी गई open license
terms के अंतर्गत उपलब्ध है।

## डेवलपर एवं Release जानकारी

| विवरण | जानकारी |
|---|---|
| **Developer** | Dharmendra Marko |
| **Project** | DM Office Translator |
| **Components** | Smart Office Hybrid Translator (SOHT) एवं Smart Dictionary Manager |
| **Current Version** | 3.17.2 Stable |
| **Package** | `dm-office-tools_3.17.2_all.deb` |
| **Architecture** | `all` (amd64 एवं arm64) |
| **Repository** | `DM_Office_Translator` |

### अनुरक्षक के लिए: APT Repository में Release प्रकाशित करना

नया version apt repository (GitHub Pages) में publish करने के लिए:

**1. `.deb` build करें और repository indexes regenerate करें:**

``` bash
bash packaging/update-apt-repo.sh
```

**2. अपनी GPG key से चारों सूट (stable / jammy / noble / resolute) की Release files sign करें:**

``` bash
KEY_ID=<KEY-ID>
cd apt-repo/dists
for suite in stable jammy noble resolute; do
    ( cd "$suite" \
      && gpg --yes --default-key "$KEY_ID" --clearsign -o InRelease Release \
      && gpg --yes --default-key "$KEY_ID" -abs -o Release.gpg Release \
      && echo "[OK] signed: $suite" )
done
```

हर सूट के लिए `main/binary-amd64` और `main/binary-all` दोनों indexes बनते हैं,
इसलिए पुराने `amd64` यूज़र्स को भी नया `Architecture: all` पैकेज तुरंत दिखता है।

**3. बदलाव commit करके `gh-pages` branch पर push करें।**

इसके बाद users निम्न commands से नया version प्राप्त कर सकेंगे:

``` bash
sudo apt update
sudo apt upgrade
```
