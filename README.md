# DM Office Translator

**Smart Office Hybrid Translator (SOHT) & Smart Dictionary Manager**

**स्मार्ट ऑफिस हाइब्रिड ट्रांसलेटर एवं स्मार्ट डिक्शनरी मैनेजर**

[![Version](https://img.shields.io/badge/version-3.15.0-blue)](#version-history)
[![Status](https://img.shields.io/badge/status-stable-success)](#)
[![Platform](https://img.shields.io/badge/platform-Ubuntu%2022.04%20%7C%2024.04%20%7C%2026.04-orange)](#system-requirements)

> अंग्रेज़ी ↔ हिन्दी डेटा एंट्री के काम को तेज़, आसान और व्यवस्थित बनाने वाला Ubuntu/Debian आधारित टूल।

| जानकारी | विवरण | 
| ----- | ----- | 
| **वर्तमान संस्करण** | 3.15.0 Stable | 
| **स्थिति** | Stable Release | 
| **प्लेटफ़ॉर्म** | Ubuntu 22.04 LTS (Jammy), 24.04 LTS (Noble), 26.04 LTS (Resolute) एवं अन्य Debian/Ubuntu आधारित सिस्टम | 
| **डेवलपर** | Dharmendra Marko | 
| **आर्किटेक्चर** | `all` (amd64, arm64 — सभी के लिए एक ही पैकेज) | 

## विषय-सूची

* [परिचय](#परिचय)

* [मुख्य विशेषताएँ](#मुख्य-विशेषताएँ)

* [त्वरित शुरुआत](#त्वरित-शुरुआत)

* [कीबोर्ड शॉर्टकट](#कीबोर्ड-शॉर्टकट)

* [इंस्टॉलेशन](#इंस्टॉलेशन)

* [Smart Dictionary Manager](#smart-dictionary-manager)

* [Dictionary Synchronization](#dictionary-synchronization)

* [Privacy एवं Offline Mode](#privacy-एवं-offline-mode)

* [अपग्रेड कैसे करें](#अपग्रेड-कैसे-करें)

* [अनइंस्टॉलेशन](#अनइंस्टॉलेशन)

* [समस्या-निवारण](#समस्या-निवारण--troubleshooting)

* [टेस्ट चलाना](#टेस्ट-चलाना--running-the-tests)

* [फ़ीडबैक](#फ़ीडबैक--feedback)

* [सिस्टम आवश्यकताएँ](#सिस्टम-आवश्यकताएँ)

* [प्रोजेक्ट संरचना](#प्रोजेक्ट-संरचना)

* [संस्करण इतिहास](#संस्करण-इतिहास)

* [Roadmap](#roadmap)

* [लाइसेंस](#लाइसेंस)

* [डेवलपर एवं Release जानकारी](#डेवलपर-एवं-release-जानकारी)

## परिचय

**DM Office Translator** लिनक्स के लिए एक hybrid productivity toolkit है। इसमें दो मुख्य घटक शामिल हैं:

* **Smart Office Hybrid Translator (SOHT):** English → Hindi और Hindi → English अनुवाद।

* **Smart Dictionary Manager:** दोनों दिशाओं की offline dictionaries को जोड़ने, खोजने, संपादित करने और हटाने का GUI टूल।

यह टूल विशेष रूप से निजी/शासकीय कार्यालयों में डेटा एंट्री के कार्य को सरल, सटीक और तेज़ बनाने के उद्देश्य से विकसित किया गया है।

## मुख्य विशेषताएँ

### 1. दो-तरफ़ा अनुवाद

* **English → Hindi (E2H):** `Alt + Space`

* **Hindi → English (H2E):** `Alt + H`

* Dictionary आधारित offline-first अनुवाद।

* इंटरनेट उपलब्ध होने पर unresolved शब्दों के लिए online fallback।

* अलग-अलग दिशाओं के लिए समर्पित hybrid dictionaries।

### 2. Smart Dictionary Manager

* E2H और H2E दोनों dictionaries का प्रबंधन।

* नए शब्द जोड़ना, मौजूदा शब्द संपादित करना और हटाना।

* Live Search एवं typing के दौरान suggestions।

* Ubuntu Applications Menu से सीधे लॉन्च।

### 3. सुविधाजनक शॉर्टकट

इंस्टॉलेशन के दौरान आवश्यक keyboard shortcuts अपने आप configure किए जाते हैं। शॉर्टकट की स्थिति जाँचने और उन्हें दोबारा configure करने के लिए अलग command भी उपलब्ध है।

### 4. Online Mode

`Alt + T` से Online mode चालू/बंद किया जा सकता है। इस mode में dictionary को छोड़कर Google translation का उपयोग किया जाता है।

## त्वरित शुरुआत

इंस्टॉलेशन के बाद सामान्य उपयोग के लिए:

| काम | शॉर्टकट | 
| ----- | ----- | 
| English से Hindi | `Alt + Space` | 
| Hindi से English | `Alt + H` | 
| Online mode चालू/बंद | `Alt + T` | 

**Dictionary में बदलाव करना हो:** Ubuntu Applications Menu से `DM Office Translator` खोलें — उसी में Dictionary Manager है। (सिर्फ़ Dictionary Manager अलग window में चाहिए तो `dm-office-tools-dictionary` चलाएँ।)

**संवेदनशील दस्तावेज़ों पर काम करना हो:** [Offline-only Mode](#privacy-एवं-offline-mode) सक्रिय करें।

## कीबोर्ड शॉर्टकट

| शॉर्टकट | कार्य | Command | 
| ----- | ----- | ----- | 
| **Alt + Space** | English → Hindi Translation | `/usr/bin/dm-office-tools-e2h` | 
| **Alt + H** | Hindi → English Translation | `/usr/bin/dm-office-tools-h2e` | 
| **Alt + T** | Online mode चालू/बंद (dictionary skip करके Google अनुवाद) | `/usr/bin/dm-office-tools-translit` | 

> शॉर्टकट system-installed translators को `/usr/share/dm-office-tools/stable/` से चलाते हैं।

### मोड देखें और बदलें

```
dm-office-tools-mode                  # अभी कौन सा मोड चालू है
dm-office-tools-mode online           # ऑनलाइन (dictionary skip, पूरा Google)
dm-office-tools-mode dict-online      # डिक्शनरी + ऑनलाइन (बचे शब्द Google से)
dm-office-tools-mode dict-offline     # डिक्शनरी + ऑफलाइन (कोई network नहीं)

```

### शॉर्टकट की जाँच और सुधार

```
# मौजूदा shortcut स्थिति देखें
dm-office-tools-shortcuts status

# Shortcuts को configure / दोबारा सेट करें
dm-office-tools-shortcuts

# Shortcuts का परीक्षण करें
dm-office-tools-shortcuts test

```

## इंस्टॉलेशन

यह एक ही `Architecture: all` पैकेज **Ubuntu 22.04 LTS (Jammy)**, **Ubuntu 24.04 LTS (Noble)**, **Ubuntu 26.04 LTS (Resolute)** और अन्य Debian/Ubuntu आधारित सिस्टम (X11 एवं Wayland दोनों) पर चलता है।

### तरीका 1: GitHub से 1-कमांड इंस्टॉल (अनुशंसित)

नए कंप्यूटर पर बिना repo clone किए या कोई फ़ाइल कॉपी किए सीधे टर्मिनल में यह एक कमांड चलाएँ:

```
curl -fsSL https://raw.githubusercontent.com/dharmendramarko66/DM_Office_Translator/main/scripts/install-apt-repo.sh -o /tmp/install-apt-repo.sh && bash /tmp/install-apt-repo.sh && rm -f /tmp/install-apt-repo.sh

```

यदि `curl` उपलब्ध न हो, तो `wget` का उपयोग करें:

```
wget -qO /tmp/install-apt-repo.sh https://raw.githubusercontent.com/dharmendramarko66/DM_Office_Translator/main/scripts/install-apt-repo.sh && bash /tmp/install-apt-repo.sh && rm -f /tmp/install-apt-repo.sh

```

*(यह कमांड GPG key को आधुनिक `signed-by` विधि से सेव करता है, `stable` APT स्रोत जोड़ता है और `dm-office-tools` को इंस्टॉल/अपग्रेड कर देता है।)*

### तरीका 2: सीधे APT से मैनुअल इंस्टॉल (बिना स्क्रिप्ट के)

1. **GPG पब्लिक key सेव करें:**

```
sudo install -d -m 0755 /usr/share/keyrings
curl -fsSL https://dharmendramarko66.github.io/DM_Office_Translator/apt-repo/dm-office-translator-apt-public.asc | gpg --dearmor | sudo tee /usr/share/keyrings/dm-office-translator.gpg > /dev/null
sudo chmod 0644 /usr/share/keyrings/dm-office-translator.gpg

```

2. **APT रेपो (`stable`) जोड़ें:**

```
echo "deb [signed-by=/usr/share/keyrings/dm-office-translator.gpg] https://dharmendramarko66.github.io/DM_Office_Translator/apt-repo/ stable main" | sudo tee /etc/apt/sources.list.d/dm-office-tools.list > /dev/null

```

3. **पैकेज सूची अपडेट करें और इंस्टॉल करें:**

```
sudo apt update
sudo apt install -y dm-office-tools

```

### तरीका 3: `.deb` फ़ाइल से ऑफलाइन इंस्टॉल

1. GitHub Releases से `dm-office-tools_3.15.0_all.deb` डाउनलोड करें।

2. `.deb` फ़ाइल पर Double-click करके **Install** पर क्लिक करें, या Terminal में चलाएँ:

```
cd ~/Downloads
sudo apt install ./dm-office-tools_3.15.0_all.deb

```

### इंस्टॉलेशन की पुष्टि

```
dpkg -s dm-office-tools | grep -E "Package:|Version:|Architecture:|Status:"

```

अपेक्षित जानकारी:

```
Package: dm-office-tools
Status: install ok installed
Architecture: all
Version: 3.15.0

```

संस्करण जाँचने के लिए:

```
dm-office-tools --version
dm-office-tools-e2h --version
dm-office-tools-h2e --version

```

### इंस्टॉलेशन के बाद उपलब्ध घटक

* English → Hindi Translator (SOHT)

* Hindi → English Translator (SOHT)

* English → Hindi Dictionary

* Hindi → English Dictionary

* Smart Dictionary Manager (GUI)

* DM Office Translator और Smart Dictionary Manager के Application Menu Launchers

* `Alt + Space`, `Alt + H` एवं `Alt + T` Keyboard Shortcuts

* `dm-office-tools-shortcuts` — शॉर्टकट जाँचने/फिर से सेट करने का कमांड

## Smart Dictionary Manager

Smart Dictionary Manager एक GUI आधारित टूल है, जिससे आप अपनी offline dictionaries को अपनी आवश्यकता के अनुसार प्रबंधित कर सकते हैं।

| Dictionary | फ़ाइल | उपयोग | 
| ----- | ----- | ----- | 
| **E2H** | `english_to_hindi_dictionary.txt` | English → Hindi शब्द | 
| **H2E** | `hindi_to_english_dictionary.txt` | Hindi → English शब्द | 

### उपलब्ध कार्य

* **Add:** नए शब्द और उनके अर्थ जोड़ें।

* **Edit / Update:** मौजूदा शब्द या अर्थ बदलें।

* **Delete:** अनुपयोगी entries हटाएँ।

* **Live Search:** शब्दों को तुरंत खोजें।

* **Suggestions:** टाइप करते समय सुझाव प्राप्त करें।

**कैसे खोलें:** Ubuntu Applications Menu → `DM Office Translator` (या सीधे `dm-office-tools-dictionary`)

## Dictionary Synchronization

`sync-dictionaries.sh` प्रोजेक्ट dictionary और user dictionary को सुरक्षित रूप से synchronize करता है।

### यह क्या करता है?

* Project dictionary से केवल नई entries जोड़ता है।

* User dictionary की मौजूदा entries को overwrite नहीं करता।

* एक ही शब्द के अलग-अलग अर्थ मिलने पर conflict की जानकारी देता है।

* User द्वारा किए गए custom बदलाव सुरक्षित रखता है।

### चलाने का तरीका

पहले प्रोजेक्ट के मुख्य फ़ोल्डर में जाएँ:

```
cd ~/DM_Office_Translator
./sync-dictionaries.sh

```

यदि script executable नहीं है:

```
bash sync-dictionaries.sh

```

प्रक्रिया के दौरान E2H और H2E दोनों dictionaries में नई entries तथा conflicts की संख्या दिखाई जाती है।

## Privacy एवं Offline Mode

DM Office Translator में offline dictionary के साथ online fallback की सुविधा भी है।

### Online fallback कैसे काम करता है?

* **English → Hindi:** Dictionary में नहीं मिलने वाले शब्द Google Input Tools (`inputtools.google.com`) को भेजे जाते हैं।

* **Hindi → English:** Unresolved हिन्दी text Google Translate (`translate.googleapis.com`) को भेजा जाता है।

Online fallback के समय केवल unresolved शब्द भेजे जाते हैं, पूरा दस्तावेज़ नहीं।

> **महत्वपूर्ण सावधानी:** सरकारी कार्यालय के संवेदनशील दस्तावेज़ों के लिए, यदि कोई भी शब्द network पर नहीं भेजना है, तो Offline-only Mode सक्रिय करें।

### Offline-only Mode सक्रिय करना

**तरीका 1 — केवल एक बार चलाने के लिए:**

```
SOHT_OFFLINE=1 dm-office-tools-e2h

```

**तरीका 2 — स्थायी रूप से सक्रिय करने के लिए:**

```
dm-office-tools-mode dict-offline

```

*(या मैनुअल रूप से: `mkdir -p ~/.dm_office_tools && touch ~/.dm_office_tools/offline_mode`)*

### Online fallback दोबारा चालू करना

```
dm-office-tools-mode dict-online

```

Offline-only Mode में केवल local dictionary और built-in phonetic engine उपयोग होते हैं। कोई network request नहीं भेजी जाती।

## अपग्रेड कैसे करें

पुराना संस्करण हटाने की आवश्यकता नहीं है। नया संस्करण सीधे install किया जा सकता है। सामान्य upgrade प्रक्रिया में user dictionaries, backups और shortcuts सुरक्षित रहते हैं।

### तरीका 1: APT से (अनुशंसित)

जिन कंप्यूटरों में यह APT रेपो पहले से सेट है, वहाँ बस यह चलाएँ:

```
sudo apt update && sudo apt upgrade

```

अगर `dm-office-tools` **"kept back"** दिखे (जैसे नए वर्ज़न में नई dependency जुड़ने पर), तो सीधे यह चलाएँ:

```
sudo apt install --only-upgrade -y dm-office-tools

```

**पुराने `.deb` या पुराने `noble` रेपो वाले कंप्यूटरों को नए `stable` रेपो पर लाने के लिए** बस एक बार ऊपर दिया गया 1-कमांड सेटअप चला दें:

```
curl -fsSL https://raw.githubusercontent.com/dharmendramarko66/DM_Office_Translator/main/scripts/install-apt-repo.sh -o /tmp/install-apt-repo.sh && bash /tmp/install-apt-repo.sh && rm -f /tmp/install-apt-repo.sh

```

*(यदि आपके पास पहले से प्रोजेक्ट फ़ोल्डर है, तो `./scripts/install-apt-repo.sh` भी चला सकते हैं।)*

अपडेट के बाद संस्करण जाँचें:

```
dm-office-tools --version

```

### तरीका 2: नई `.deb` फ़ाइल से

GitHub Releases से नया `dm-office-tools_3.15.0_all.deb` डाउनलोड करें:

```
sudo apt install ~/Downloads/dm-office-tools_3.15.0_all.deb
dm-office-tools --version

```

### तरीका 3: Project ZIP से (विकासकर्ता / अनुरक्षक)

> **ज़रूरी:** ZIP को सीधे `rsync` से न लगाएँ — उससे आपकी synced `dictionary/` पुरानी हो सकती है। इसके लिए `scripts/apply-update.sh` बनाया गया है, जो `dictionary/`, `.git/` और `apt-repo/pool/` को कभी नहीं छूता और सभी execute permissions भी अपने आप सेट करता है।

```
cd ~/DM_Office_Translator
./scripts/apply-update.sh ~/Downloads/DM_Office_Translator_vX.Y.Z.zip
python3 -m pytest tests -q
bash packaging/build-deb.sh
sudo apt install ./dm-office-tools_*_all.deb

```

### अपग्रेड के बाद क्या जाँचें?

1. **Dictionary:** Install के समय project की नई entries user dictionary में जुड़ती हैं। आपकी अपनी entries और हटाए गए (blocked) शब्द सुरक्षित रहते हैं। बदलाव से पहले `~/.dm_office_tools/dictionary/*.bak-*` में backup बनता है।

2. **Shortcuts:** जाँचने के लिए `dm-office-tools-shortcuts status` और दोबारा configure करने के लिए `dm-office-tools-shortcuts` चलाएँ।

3. **पुराना संस्करण वापस लाना:** Releases पेज से पुरानी `.deb` डाउनलोड करके install करें। Dictionary और backups सुरक्षित रहते हैं।

4. **समस्या आने पर:** `~/.dm_office_tools/last_error.log` देखें और GitHub Issues पर समस्या दर्ज करें।

## अनइंस्टॉलेशन

सॉफ्टवेयर हटाने के लिए Terminal में चलाएँ:

```
sudo apt remove dm-office-tools

```

इससे installed application components हट जाते हैं:

* E2H एवं H2E Translator files

* Smart Dictionary Manager App और Menu Launchers

* SOHT Keyboard Shortcuts (`Alt + Space`, `Alt + H` एवं `Alt + T`)

* Legacy `~/.dm_office_tools/current/` runtime directory, यदि मौजूद हो

**APT स्रोत और GPG key भी हटानी हो तो:**

```
./scripts/install-apt-repo.sh --remove

```

*(या सीधे: `sudo rm -f /etc/apt/sources.list.d/dm-office-tools.list /usr/share/keyrings/dm-office-translator.gpg && sudo apt update`)*

### User Data सुरक्षित रहता है

अनइंस्टॉल करने पर निम्न user data हटाया नहीं जाता:

* `~/.dm_office_tools/dictionary/` — User dictionaries

* `~/.dm_office_tools/backup/` — User backups

## समस्या-निवारण / Troubleshooting

कुछ ठीक न लगे तो पहले ये जाँचें:

```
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

```
# पिछली विफलता के कारण Google कुछ समय के लिए cooldown पर हो सकता है
cat ~/.dm_office_tools/google_failure_until
rm -f ~/.dm_office_tools/google_failure_until

```

**कोई त्रुटि दिखे तो:** `~/.dm_office_tools/last_error.log` देखें और उसकी जानकारी GitHub Issues पर भेजें:

https://github.com/dharmendramarko66/DM_Office_Translator/issues

## टेस्ट चलाना / Running the tests

```
cd ~/DM_Office_Translator
python3 -m pytest tests -q

```

अनुवाद, dictionary, phonetic engines, CSS और संस्करण की स्वचालित जाँच।

## फ़ीडबैक / Feedback

सुझाव या समस्या GitHub Issues पर लिखें — हम मिलकर समाधान करेंगे:

https://github.com/dharmendramarko66/DM_Office_Translator/issues

## सिस्टम आवश्यकताएँ

| घटक | आवश्यकता | 
| ----- | ----- | 
| Operating System | Ubuntu 22.04 LTS (Jammy), 24.04 LTS (Noble), 26.04 LTS (Resolute) या अन्य Debian/Ubuntu आधारित सिस्टम | 
| Architecture | `all` (amd64, arm64 — आर्किटेक्चर-स्वतंत्र) | 
| Python | Python 3.10 या बाद का संस्करण | 
| Python / GTK Packages | `python3-requests`, `python3-gi`, `python3-gi-cairo`, `gir1.2-gtk-3.0`, `gir1.2-pango-1.0` | 
| Desktop Environment | GNOME (X11 एवं Wayland दोनों) | 
| Clipboard Utility | `wl-clipboard` (Wayland) या `xclip` / `xsel` (X11) | 
| Disk Space | 20 MB से कम (backup files को छोड़कर) | 
| Internet | वैकल्पिक; offline dictionary के लिए आवश्यक नहीं | 

## प्रोजेक्ट संरचना

GitHub repository में stable application files, dictionaries और Debian packaging का ढाँचा:

```
DM_Office_Translator/
├── README.md
├── CHANGELOG.md
├── LICENSE
├── sync-dictionaries.sh
├── scripts/
│   ├── apply-update.sh
│   ├── cleanup.sh
│   └── install-apt-repo.sh
├── stable/
│   ├── soht_version.py
│   ├── dm_office_app.py
│   ├── english_to_hindi_hybrid.py
│   ├── hindi_to_english_hybrid.py
│   ├── translation_providers.py
│   ├── text_options.py
│   ├── dict_block.py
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
    │   │   ├── dm-office-tools-mode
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
| ----- | ----- | 
| `stable/` | E2H, H2E Translator runtime और Dictionary Manager | 
| `dictionary/` | E2H एवं H2E user dictionary source files | 
| `scripts/` | 1-क्लिक APT सेटअप, सुरक्षित ZIP अपडेट और cleanup स्क्रिप्ट्स | 
| `packaging/` | Debian package metadata, launchers और build scripts | 
| `packaging/usr/share/dm-office-tools/` | Installed stable runtime और dictionaries का package location | 
| `tests/` | Project के automated tests | 
| `apt-repo/` | Multi-suite (`stable`, `jammy`, `noble`, `resolute`) Signed APT repository | 

### Runtime Location

Installed translators इस path का उपयोग करते हैं:

```
/usr/share/dm-office-tools/stable/

```

## संस्करण इतिहास

| Version | स्थिति | मुख्य बदलाव | 
| ----- | ----- | ----- | 
| **3.15.0** | Current Stable | Multi-Ubuntu सपोर्ट (22.04 / 24.04 / 26.04 LTS), `Architecture: all`, Multi-suite signed APT repo (`stable`/`jammy`/`noble`/`resolute`), `scripts/install-apt-repo.sh` | 
| **3.14.15** | Previous Release | H2E `dict-online` मोड सुधार, धीमे नेटवर्क के लिए `ONLINE_TIMEOUT` `(3.0, 6.0)`, संक्षेप/अतिरिक्त स्पेस/ZIP import व `dictionary_mirror` blocked words सुधार | 
| **3.14.14** | Previous Release | छोटी स्क्रीन (1366×768) सपोर्ट, thread-safe अनुवाद लॉक, single-instance lock race सुधार, Swap/Clear/Print/Theme बग फिक्स | 
| **3.14.13** | Previous Release | System dark theme जाँच में `GLib-GIO-ERROR` क्रैश सुधार | 
| **3.13.2** | Previous Release | apt-repo publish atomic + signature चेतावनी, E2H व `keep_caps` सुधार | 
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
| **3.8.42** | Previous Release | \-ndra नाम, A10 → ए10, हिन्दी खोज | 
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
| 2.0.12 | Previous | Alt+T Online mode — dictionary skip | 
| 2.0.11 | Previous | Transliteration mode | 
| 2.0.10 | Previous | Vowel से शुरू होने वाले शब्द ठीक | 
| 2.0.9 | Previous | Alt+Space conflict का समाधान | 
| 2.0.8 | Previous | Software का नाम हर जगह DM Office Translator | 

## Roadmap

* Dictionaries में निरंतर सुधार एवं विस्तार।

* अतिरिक्त भाषाओं का समर्थन।

* Automation और performance optimization में सुधार।

## लाइसेंस

DM Office Translator, repository की `LICENSE` फ़ाइल में दी गई open license terms के अंतर्गत उपलब्ध है।

## डेवलपर एवं Release जानकारी

| विवरण | जानकारी | 
| ----- | ----- | 
| **Developer** | Dharmendra Marko | 
| **Project** | DM Office Translator | 
| **Components** | Smart Office Hybrid Translator (SOHT) एवं Smart Dictionary Manager | 
| **Current Version** | 3.15.0 Stable | 
| **Package** | `dm-office-tools_3.15.0_all.deb` | 
| **Architecture** | `all` (amd64 / arm64) | 
| **Repository** | `DM_Office_Translator` | 

### अनुरक्षक के लिए: APT Repository में Release प्रकाशित करना

नया version apt repository (GitHub Pages) में publish करने के लिए:

**1. `.deb` build करें और repository indexes regenerate करें:**

```
bash packaging/update-apt-repo.sh

```

**2. अपनी GPG key से चारों सूट (`stable` / `jammy` / `noble` / `resolute`) की Release files sign करें:**

```
KEY_ID=<KEY-ID>
cd apt-repo/dists
for suite in stable jammy noble resolute; do
    ( cd "$suite" \
      && gpg --yes --default-key "$KEY_ID" --clearsign -o InRelease Release \
      && gpg --yes --default-key "$KEY_ID" -abs -o Release.gpg Release \
      && echo "[OK] signed: $suite" )
done

```

हर सूट के लिए `main/binary-amd64` और `main/binary-all` दोनों indexes बनते हैं, इसलिए पुराने `amd64` यूज़र्स को भी नया `Architecture: all` पैकेज तुरंत दिखता है।

**3. बदलाव commit करके `gh-pages` branch पर push करें।**

इसके बाद users निम्न commands से नया version प्राप्त कर सकेंगे:

```
sudo apt update && sudo apt upgrade

```