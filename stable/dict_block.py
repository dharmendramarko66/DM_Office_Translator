"""v3.9.9 — हटाए गए शब्दों की सूची (blocked words)।

दिक्कत: Manager से शब्द हटाने पर वह सिर्फ़ user dictionary से हटता था; वही शब्द
system dictionary (`/usr/share/dm-office-tools/dictionary`) में भी हो तो मिलाने पर
फिर आ जाता था। इसलिए हटाए गए शब्द यहाँ दर्ज होते हैं और load करते समय छोड़ दिए जाते हैं।

फ़ाइल: ~/.dm_office_tools/dictionary/blocked_words.txt
प्रारूप: direction<TAB>key   (direction = E2H या H2E)
"""

import io
import os

USER_DATA_DIR = os.path.expanduser("~/.dm_office_tools")
BLOCK_FILE = os.path.join(USER_DATA_DIR, "dictionary", "blocked_words.txt")


def load_blocked():
    """{(direction, key)} लौटाएँ।"""
    data = set()
    try:
        with io.open(BLOCK_FILE, encoding="utf-8") as handle:
            for line in handle:
                line = line.rstrip("\n")
                if "\t" in line:
                    direction, key = line.split("\t", 1)
                    if direction and key:
                        data.add((direction.strip(), key.strip()))
    except OSError:
        pass
    return data


def save_blocked(items):
    os.makedirs(os.path.dirname(BLOCK_FILE), exist_ok=True)
    with io.open(BLOCK_FILE, "w", encoding="utf-8") as handle:
        for direction, key in sorted(items):
            handle.write(f"{direction}\t{key}\n")


def block(direction, key):
    if not key:
        return
    items = load_blocked()
    items.add((direction, key))
    save_blocked(items)


def unblock(direction, key):
    if not key:
        return
    items = load_blocked()
    items.discard((direction, key))
    save_blocked(items)


def blocked_keys(direction):
    """किसी एक दिशा के लिए छिपाए गए शब्द।"""
    return {key for dir_name, key in load_blocked() if dir_name == direction}
