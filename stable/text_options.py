"""अतिरिक्त विकल्प — स्वतः कैपिटलाइजेशन और अतिरिक्त स्पेस हटाना।

ये विकल्प ऐप के checkboxes से चलते हैं, पर लागू **इंजन** में होते हैं —
ताकि Alt+Space / Alt+H (क्लिपबोर्ड शॉर्टकट) में भी वही सुधार मिले।

स्थिति marker फ़ाइलों से पढ़ी जाती है (डिफ़ॉल्ट: दोनों चालू):
  ~/.dm_office_tools/option_cap_off    → कैपिटलाइजेशन बंद
  ~/.dm_office_tools/option_space_off  → स्पेस सुधार बंद
"""

import io
import os

USER_DATA_DIR = os.path.expanduser("~/.dm_office_tools")
CAP_OFF_MARKER = os.path.join(USER_DATA_DIR, "option_cap_off")
SPACE_OFF_MARKER = os.path.join(USER_DATA_DIR, "option_space_off")

# बीच में आने पर छोटे ही रहने वाले शब्द (Government of India)
SMALL_WORDS = {
    "of", "in", "the", "and", "to", "for", "a", "an", "on", "at", "by",
    "with", "from", "as", "or", "no", "s/o", "w/o", "d/o",
}


def capitalise_enabled():
    return not os.path.exists(CAP_OFF_MARKER)


def spaces_enabled():
    return not os.path.exists(SPACE_OFF_MARKER)


def set_capitalise(enabled):
    os.makedirs(USER_DATA_DIR, exist_ok=True)
    if enabled:
        if os.path.exists(CAP_OFF_MARKER):
            os.remove(CAP_OFF_MARKER)
    else:
        with io.open(CAP_OFF_MARKER, "w", encoding="utf-8"):
            pass


def set_spaces(enabled):
    os.makedirs(USER_DATA_DIR, exist_ok=True)
    if enabled:
        if os.path.exists(SPACE_OFF_MARKER):
            os.remove(SPACE_OFF_MARKER)
    else:
        with io.open(SPACE_OFF_MARKER, "w", encoding="utf-8"):
            pass


def clean_spaces(text):
    """कई स्पेस → एक; पंक्ति के आगे-पीछे के स्पेस हटाएँ।"""
    if not text:
        return text
    lines = []
    for line in text.splitlines():
        line = " ".join(line.split())
        if line or lines:
            lines.append(line)
    while lines and not lines[-1]:
        lines.pop()
    return "\n".join(lines)


def auto_capitalise(text):
    """हर शब्द का पहला अक्षर बड़ा (छोटे जोड़ने वाले शब्द छोड़कर)।"""
    if not text:
        return text
    out = []
    for line in text.splitlines():
        words = []
        for position, word in enumerate(line.split(" ")):
            if not word:
                continue
            first = word[0]
            if first.isalpha():
                if position > 0 and word.lower() in SMALL_WORDS:
                    words.append(word.lower())
                else:
                    words.append(first.upper() + word[1:])
            else:
                words.append(word)
        out.append(" ".join(words))
    return "\n".join(out)


def _lower_but_keep(text, keep_caps):
    """v3.12.2 — छोटे अक्षर करें, पर नाम (keep_caps) जैसे हैं वैसे रहें।"""
    if not keep_caps:
        return text.lower()

    # v3.14.15 — पंक्ति-दर-पंक्ति, ताकि मल्टी-लाइन में नई पंक्ति के नाम न बिगड़ें
    out_lines = []
    for line in text.splitlines():
        pieces = []
        for token in line.split(" "):
            core = token.strip(".,;:!?()[]\"'")
            if core and core in keep_caps:
                pieces.append(token)
            else:
                pieces.append(token.lower())
        out_lines.append(" ".join(pieces))
    return "\n".join(out_lines)


def apply_options(text, capitalise=None, spaces=None, lower_when_off=True, keep_caps=None):
    """दोनों विकल्प लागू करें (marker से, या दिए गए मान से)।

    v3.9.6 — कैपिटलाइजेशन बंद हो तो शब्द जान-बूझकर छोटे अक्षरों में लाए जाते हैं,
    वरना dictionary में सहेजे बड़े अक्षर (में=In, था=Tha) वैसे ही दिखते रहते थे।
    """
    if not text:
        return text

    if spaces is None:
        spaces = spaces_enabled()
    if capitalise is None:
        capitalise = capitalise_enabled()

    if spaces:
        text = clean_spaces(text)

    if capitalise:
        text = auto_capitalise(text)
    elif lower_when_off:
        text = _lower_but_keep(text, keep_caps)

    return text
