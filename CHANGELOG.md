# Changelog — DM Office Translator

सभी उल्लेखनीय बदलाव इस फ़ाइल में दर्ज होते हैं।
All notable changes are documented in this file.

## [3.8.58] — 2026-12-03

### Fixed
- **संयुक्त व्यंजन पर अंत का "ा" गिर रहा था:** `Jagdamba → जगदम्ब` आ रहा था; अब
  `जगदम्बा`, `Amba → अम्बा`। "र" पर यह नियम नहीं लगता, इसलिए `chandra → चंद्र`,
  `Narendra → नरेन्द्र` पहले जैसे।
- **"rg" संयुक्त व्यंजन जोड़ा:** `Durga → दुर्गा` (पहले दुरगा)।

## [3.8.57] — 2026-12-03

### Fixed
- **E2H में "n" + व्यंजन:** अब अनुस्वार बनता है जब बाद में स्वर हो — `Sandeep → संदीप`,
  `inder → इंदेर`; पर `Narendra → नरेन्द्र` (n + दो व्यंजन) पहले जैसा।
- **"ram" उपसर्ग:** `Ramdeen → रामदीन`, `Ramkumar → रामकुमार`; `Raman → रमन`,
  `Ramesh → रमेश` पहले जैसे।

## [3.8.56] — 2026-12-03

### Fixed
- **ऐप खुल ही नहीं रहा था:** v3.8.55 में तीन-मोड वाला कोड जोड़ते समय `_deferred_startup()` और
  `reload_dictionary()` दोनों अनजाने में हट गए थे, इसलिए शुरुआत में ही
  `AttributeError: 'Dashboard' object has no attribute '_deferred_startup'` आता था। दोनों वापस जोड़े गए।

## [3.8.55] — 2026-12-03

### Changed
- **तीन स्पष्ट मोड (दोनों दिशाओं में):** अनुवाद-पंक्ति में अब तीन रेडियो बटन —
  1. **ऑनलाइन मोड** — dictionary पूरी तरह skip, पूरा पाठ Google से
  2. **डिस्कनरी + ऑनलाइन** — dictionary पहले, बचे शब्द Google से
  3. **डिस्कनरी + ऑफलाइन** — dictionary पहले, बाकी offline नियमों से (कोई network नहीं)
- एक साथ सिर्फ़ एक मोड चलता है; बदलते ही मौजूदा पाठ दोबारा अनुवाद होता है।
- `dm-office-tools-mode` कमांड भी तीनों मोड के नाम लेता है
  (`online`, `dict-online`, `dict-offline`)।

## [3.8.54] — 2026-12-03

### Changed
- **footer में पूरा मोड सारांश:** पहले सिर्फ़ "Online mode: चालू/बंद" दिखता था; अब साफ़ लिखा आता है —
  `मोड: Online (Google)`, `मोड: ऑफलाइन-ओनली`, `मोड: Dictionary + Google Input Tools`,
  या `मोड: Dictionary (पूरा offline)`। दोनों टिक हटे हों तब भी स्थिति दिखती है।
- **टिक बदलते ही तुरंत असर:** मोड बदलने पर मौजूदा पाठ का अनुवाद तुरंत दोबारा होता है
  (`retranslate_now()`), ऐप बंद-खोलने की ज़रूरत नहीं।
- ऑफलाइन-ओनली का टिक अब हर refresh पर मौजूदा फ़ाइल-स्थिति से मिलाया जाता है।

## [3.8.53] — 2026-12-03

### Fixed
- **ऑफलाइन-ओनली और Online mode का टकराव:** ऑफलाइन-ओनली चालू होने पर Alt+T (Online mode)
  चुपचाप काम नहीं करता था। अब Alt+T दबाने पर ऑफलाइन-ओनली अपने आप बंद हो जाता है और साफ़
  संदेश दिखता है — "Online mode के लिए ऑफलाइन-ओनली अपने आप बंद किया गया।"
- सामान्य (dictionary) मोड में ऑफलाइन-ओनली जैसा है वैसा ही रहता है — कोई network नहीं।

## [3.8.52] — 2026-12-03

### Added
- **ऐप में "ऑफलाइन-ओनली" का बटन:** अनुवाद-दिशा की पंक्ति में, **Online Mode (Google)** के ठीक बाजू।
  टिक लगाते ही `~/.dm_office_tools/offline_mode` बन जाती है — दोनों इंजन उसी फ़ाइल को देखते हैं।
- ऑफलाइन-ओनली और Online Mode एक साथ नहीं चल सकते: एक चालू करने पर दूसरा अपने आप बंद हो जाता है।

## [3.8.51] — 2026-12-03

### Added
- **नया कमांड `dm-office-tools-mode`:** मोड देखने और बदलने के लिए —
  `dm-office-tools-mode` (स्थिति), `on`/`off` (ऑफलाइन-ओनली),
  `google on`/`google off` (Google Input Tools opt-in)।

## [3.8.50] — 2026-12-03

### Changed
- **Google Input Tools अब opt-in (default बंद):** dictionary mode में जो शब्द dictionary में न हों,
  वे अब केवल offline इंजन से लिखे जाते हैं — कोई network call नहीं। पहले यह चुपचाप Google पर
  जाता था (इसी कारण `Kansa` → कंस आ रहा था)।
- चालू करना हो तो: `SOHT_ONLINE_TRANSLIT=1` या `~/.dm_office_tools/online_transliteration` फ़ाइल।
- Alt+T (Online mode) पहले की तरह साफ़ अनुमति पर ही Google translation करता है।

## [3.8.49] — 2026-12-03

### Fixed
- **Online परिणाम में अंत का "ा" गिर रहा था:** Google Input Tools `Kansa` का "कंस" लौटाता है,
  इसलिए offline सुधार के बाद भी कंस दिख रहा था। अब `fix_final_a()` हर परिणाम पर लगता है —
  अंग्रेज़ी शब्द "a" पर खत्म हो और हिन्दी व्यंजन पर, तो "ा" जुड़ जाता है।
  `Kansa → कंसा`, `Sansa → संसा`, पर `Ram → राम` जैसे शब्द वैसे ही।

## [3.8.48] — 2026-12-03

### Fixed
- **E2H में "n" + व्यंजन:** अब अनुस्वार बनता है — `Kansa → कंसा` (पहले कनसा),
  `Sansa → संसा`, `Kans → कंस`, `Kansal → कंसल`।
- `nd`/`nt` में यह नियम नहीं लगता, इसलिए `Narendra → नरेन्द्र`, `Ravindra → रवीन्द्र`
  पहले जैसे ही रहते हैं।

## [3.8.47] — 2026-12-03

### Fixed
- **E2H में अंत का "i" छोटा बन रहा था:** `Tilsani → तिलसनि` आ रहा था, अब `तिलसनी`।
  अंत का "i" दीर्घ (ी) और "u" दीर्घ (ू) होता है — `Guru → गुरू`।
- इसी कारण `bharati → भरती`, `aarti → आरती` (पहला स्वर छोटा ही रहता है)।

## [3.8.46] — 2026-12-03

### Added
- **E2H में प्रत्यय-नियम:** आम नाम/पदों के अंत अब सही बनते हैं —
  `Vikas → विकास`, `Kailas → कैलास`, `Rani → रानी`, `Kumar → कुमार`, `Devi → देवी`,
  `Chand → चंद`, `Lal → लाल`, `Das → दास`, `Nath → नाथ`, `Prasad → प्रसाद`, `Bai → बाई`।
  ये नियम शब्द के अंत पर लगते हैं, इसलिए `Kamal → कमल`, `Raman → रमन`, `Suman → सुमन`
  जैसे शब्द पहले जैसे ही रहते हैं।

## [3.8.45] — 2026-12-03

### Fixed
- **E2H (अंग्रेज़ी → हिन्दी) में अंत का स्वर गिर रहा था:** `Kamla → कमल`, `Geeta → गीत`,
  `Pooja → पूज` आ रहा था। अब शब्द के अंत का "a" बोला हुआ मानकर `ा` लगता है —
  `Kamla → कमला`, `Geeta → गीता`, `Pooja → पूजा`।
- संयुक्त व्यंजन पर यह नियम नहीं लगता, इसलिए `chandra → चंद्र`, `krishna → कृष्ण`,
  `Kamal → कमल`, `Raman → रमन` पहले जैसे ही रहते हैं।

## [3.8.44] — 2026-12-03

### Changed
- **H2E मात्रा-इंजन नया:** शब्द अब अक्षर-इकाइयों में टूटकर लिखा जाता है —
  `ि → i`, `ी → ee`, `ु → u`, `ू → oo`, `े → e`, `ै → ai`, `ो → o`, `ौ → au`;
  शब्द के अंत में `ी → i`, `ू → u` (रानी → Rani, गुरू → Guru)।
- **शब्द-मध्य का 'a':** बिना मात्रा वाले व्यंजनों के बीच 'a' (कमल → Kamal, रमन → Raman),
  पर अगले व्यंजन पर मात्रा हो तो पिछला 'a' हट जाता है (जगदीश → Jagdeesh, कमला → Kamla,
  कमलेश → Kamlesh, राजपूत → Rajpoot)।
- **संयुक्त व्यंजन:** अंत में हलंत-संयुक्त व्यंजन पर 'a' बना रहता है (पूर्ण → Purna,
  कृष्ण → Krishna), पर व/य/र/ल पर नहीं (विश्व → Vishw)।
- **व → v या w:** हलंत वाले व्यंजन के बाद w (स्वर → Swar, विश्व → Vishw), बाकी जगह v
  (विकास → Vikas, देवेन्द्र → Devendra, रवीन्द्र → Ravindra)।

## [3.8.43] — 2026-12-02

### Fixed
- **H2E में "ऑ" देवनागरी में ही रह जाता था:** `ऑबराय → ऑBaray` आ रहा था, क्योंकि `ऑ` (candra o)
  और मात्रा `ॉ` दोनों मैप में नहीं थे। अब `ऑ → o`, `ऍ → e`, `ऒ → o`, `ऎ → e`, `ॉ → o`, `ॅ → e`
  जोड़ दिए गए — `ऑबराय → Obaray`, `बॉक्स → Boks`, `कॉलेज → Kolej`।

## [3.8.42] — 2026-12-02

### Fixed
- **E2H में -ndra नाम:** `Ravindra → रवीन्द्र`, `Narendra → नरेन्द्र`, `Devendra → देवेन्द्र`
  (पहले रविंद्र/नरेंद्र/देवेंद्र)। `chandra → चंद्र` जैसे शब्द पहले जैसे ही रहते हैं।
- **E2H में अक्षर+अंक कोड:** `A10 → ए10`, `B12 → बी12`, `A-10 → ए-10` (पहले जैसा-का-तैसा रहता था)।
- **H2E में न्द्र:** `रवीन्द्र → Ravindra`, `नरेन्द्र → Narendra`, `देवेन्द्र → Devendra`
  (पहले Rawindr/Narendr/Dewendr)।
- **Dictionary Manager में हिन्दी खोज:** सुझाव अब दोनों dictionary के शब्दों से आते हैं;
  दूसरी dictionary का शब्द चुनने पर mode भी अपने आप बदल जाता है।

## [3.8.41] — 2026-11-26

### Changed
- **`scripts/apply-update.sh` अब permissions भी सेट करता है:** zip से निकलते समय `+x` बिट हट जाता था;
  अब apply के बाद 23 फ़ाइलों (launchers, build scripts, maintainer scripts, engines) पर
  `chmod +x` अपने आप लग जाता है — `git status` में mode change नहीं दिखेगा।

## [3.8.40] — 2026-11-26

### Fixed
- **sync-dictionaries.sh हर बार वही शब्द "new" क्यों दिखाता था:** कारण zip नहीं था — version zip
  में बनी `dictionary/` फ़ाइलें पुरानी थीं और `rsync -a` उन्हें आपकी synced dictionary पर लिख देता था।
  इसलिए अगली बार फिर वही 91 + 489 प्रविष्टियाँ नई लगती थीं।

### Added
- **`scripts/apply-update.sh`:** zip को सुरक्षित लगाता है — `dictionary/`, `.git/` और
  `apt-repo/pool/` को कभी नहीं छूता।
- repository की dictionary फ़ाइलें आपकी नवीनतम synced प्रति के अनुसार अद्यतन (E2H 5863, H2E 5595 पंक्तियाँ)।

## [3.8.39] — 2026-11-26

### Changed
- **आइकन 22 → 32 px:** तीनों बटनों के चित्र अब 32 पिक्सेल; बटन की गोल जगह 26 → 36 px।

## [3.8.38] — 2026-11-26

### Fixed
- **आइकन छोटा नहीं हो रहा था:** `Gtk.Image.new_from_file()` के बाद `set_pixel_size()` फ़ाइल-आधारित
  चित्रों पर लागू नहीं होता। अब `GdkPixbuf.Pixbuf.new_from_file_at_scale(..., ICON_PIXELS, ...)` से
  चित्र मापकर लोड होता है; आकार एक ही जगह `ICON_PIXELS = 22` से तय होता है।

## [3.8.37] — 2026-11-26

### Changed
- **आइकन का आकार आधा:** बैनर के तीनों बटनों के चित्र 42px से 22px; बटन की गोल जगह 46px से 26px,
  और नाम से दूरी 4px से 2px।

## [3.8.36] — 2026-11-26

### Added
- **तीनों बैनर बटनों पर चित्र (आइकन):** Help, About और Language के गोल बटन अब रंगीन PNG आइकन
  दिखाते हैं (नीला ?, हरा i, बैंगनी Aअ)। चित्र `icons/` से package में
  `/usr/share/dm-office-tools/icons/` पर जाते हैं; न मिलें तो पुराना अक्षर दिखता है।

## [3.8.35] — 2026-11-19

### Fixed
- **package में अब भी soht_app.py / README.md जा रही थीं:** कारण — वे फ़ाइलें `stable/` में
  बची हुई थीं, इसलिए पुरानी "stale फ़ाइलें हटाओ" विधि उन्हें रख लेती थी। अब `build-deb.sh`
  की सूची निश्चित है (9 फ़ाइलें) और packaging की stable directory पहले खाली की जाती है।

### Removed
- `stable/README.md` (उसकी जानकारी मुख्य README के Project Structure में है)।

## [3.8.34] — 2026-11-19

### Removed
- **अनुपयोगी कोड:** `dm_office_app.py` से `circle_button()`, `two_line_button()`, `_label()`,
  `open_github()`; `hindi_to_english_hybrid.py` से `unresolved_tokens()` (v3.8.11 के बाद अप्रयुक्त)।
- **package से stale फ़ाइलें:** `soht_app.py` (v3.6.2 में हटाई गई थी) और `stable/README.md`
  अब `.deb` में नहीं जातीं; `build-deb.sh` सिर्फ़ `*.py`/`*.sh` copy करता है और stale फ़ाइलें हटाता है।

## [3.8.33] — 2026-11-19

### Changed
- **README की सभी 8 तालिकाएँ markdown रूप में:** pandoc शैली के `-----` separator हटाकर
  `| कॉलम | कॉलम |` वाली तालिकाएँ बनाई गईं — GitHub पर साफ़ दिखती हैं।
- संस्करण संदर्भ, बैज, पैकेज नाम और Version History की पंक्ति अद्यतन।

## [3.8.32] — 2026-11-19

### Changed
- **README नए व्यवस्थित रूप में:** विषय-सूची, त्वरित शुरुआत, बैज और साफ़ तालिकाओं के साथ।

### Added
- **समस्या-निवारण / Troubleshooting:** संस्करण, शॉर्टकट, Google cooldown और error log की जाँच।
- **टेस्ट चलाना / Running the tests** और **फ़ीडबैक / Feedback** अनुभाग।
- "इंस्टॉल के बाद उपलब्ध घटक" में Alt+T और `dm-office-tools-shortcuts` जोड़े गए।

## [3.8.31] — 2026-11-19

### Added
- **README में "Upgrading / अपग्रेड कैसे करें" अनुभाग** (Uninstallation से पहले): apt से, `.deb` से और
  प्रोजेक्ट zip से अपग्रेड; साथ में dictionary के अपने आप मिलने की बात, शॉर्टकट जाँचने का तरीका,
  पुराना संस्करण लौटाने का रास्ता और त्रुटि लॉग की जानकारी।

## [3.8.30] — 2026-11-19

### Changed
- **README अपने पुराने, पूरे ढाँचे में वापस:** Privacy & Offline Mode, Introduction, Features, System
  Requirements, Project Structure, Dictionary Synchronization, Smart Dictionary Manager, Runtime
  Architecture, Keyboard Shortcuts, Installation, Uninstallation, Version History, Roadmap, License,
  Publishing और Download जानकारी — सब एक ही फ़ाइल में।
- **अद्यतन:** शॉर्टकट तालिका में Alt+T और `dm-office-tools-shortcuts`; Project Structure में
  वर्तमान फ़ाइलें (dm_office_app.py, translation_providers.py, dictionary_mirror.py, tests/, scripts/)।
- **Version History:** 2.0.8 से 3.8.30 तक हर संस्करण एक पंक्ति में।

## [3.8.29] — 2026-11-19

### Changed
- **README:** अलग "What's New" अनुभाग हटा दिए; अब **Version History** तालिका में ही हर संस्करण
  एक पंक्ति में दर्ज है (कुल 58 संस्करण), इसलिए पिछला और वर्तमान दोनों वहीं दिख जाते हैं।

## [3.8.28] — 2026-11-19

### Added
- **README में "मुख्य विशेषताएँ / Key features"** — नए उपयोगकर्ता को एक नज़र में पता चले कि ऐप क्या करता है।

## [3.8.27] — 2026-11-19

### Changed
- **README / CHANGELOG छोटे:** सभी पुराने संस्करणों की सूची हटाई; अब केवल वर्तमान और पिछला संस्करण
  रखा जाता है। पुराना इतिहास GitHub Releases में उपलब्ध है।


---

## पुराने संस्करण / Older releases

v3.8.26 से पहले के सभी बदलाव GitHub Releases में देखे जा सकते हैं:
https://github.com/dharmendramarko66/DM_Office_Translator/releases

(पूरा इतिहास git history में भी सुरक्षित है।)
