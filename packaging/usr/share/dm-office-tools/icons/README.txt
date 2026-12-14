DM Office Translator — Modern UI Icon & Logo Pack
===================================================

इस ZIP पैक में आपके DM Office Translator ऐप के नए आधुनिक UI (Light Mode और Dark Mode) के लिए सभी लोगो और आइकन SVG तथा PNG (Transparent) फॉर्मेट में शामिल हैं।

फोल्डर की जानकारी (Folder Structure):
-------------------------------------
1. logo/
   - dm_logo.svg           : मुख्य वेक्टर ऐप लोगो (किसी भी साइज में बिना फटे उपयोग करें)
   - dm_logo_256.png       : 256x256 px PNG (.desktop फाइल और ऐप विंडो के लिए)
   - dm_logo_128.png       : 128x128 px PNG (हेडर और About डायलॉग के लिए)
   - dm_logo_64.png        : 64x64 px PNG (छोटे हेडर और टास्कबार के लिए)

2. svg_light/ & png_light/ (48x48 px)
   - Light Mode UI के सफेद कार्ड्स और आउटलाइन बटनों के लिए गहरे स्लेट रंग (#1E293B) के आइकन।

3. svg_dark/ & png_dark/ (48x48 px)
   - Dark Mode UI के डार्क कार्ड्स और बटनों के लिए हल्के सफेद रंग (#F1F5F9) के आइकन।

4. svg_white/ & png_white/ (48x48 px)
   - ऊपरी नीले हेडर बार (Feedback, Settings, Help, Language) और गहरे रंग के मुख्य बटनों (जैसे Copy) के लिए शुद्ध सफेद (#FFFFFF) आइकन।

5. svg_categories/ & png_categories/ (64x64 px)
   - नीचे के 5 डिक्शनरी कैटेगरी कार्ड्स (Hybrid Dictionary, District/Tehsil, Office Vocabulary, Names & Designations, Local Words) के लिए सॉफ्ट पेस्टल बैज आइकन (Light और Dark दोनों वर्ज़न)।

Python (PyQt6) में उपयोग कैसे करें:
-----------------------------------
from PyQt6.QtGui import QIcon
from PyQt6.QtCore import QSize

# उदाहरण: Copy बटन पर सफेद आइकन लगाना
copy_btn.setIcon(QIcon("svg_white/copy.svg"))
copy_btn.setIconSize(QSize(18, 18))

# ऐप विंडो लोगो सेट करना
window.setWindowIcon(QIcon("logo/dm_logo_256.png"))
