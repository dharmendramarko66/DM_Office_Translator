#!/usr/bin/env python3
"""Translation providers with automatic fallback — DM Office Translator v3.13.3.

समस्या जिसके लिए यह बना:
  कुछ कार्यालय नेटवर्क पर Google `translate.googleapis.com` को
  "automated queries" मानकर HTML वाला "Sorry..." पेज लौटा देता है।
  तब अनुवाद चुपचाप fail होकर transliteration पर चला जाता था।

अब क्रम से तीन providers आज़माए जाते हैं:
  1. Google gtx      — translate.googleapis.com/translate_a/single
  2. Google clients5 — clients5.google.com/translate_a/t (dict-chrome-ex)
  3. MyMemory        — api.mymemory.translated.net (मुफ़्त, बिना key)

किसी एक के सफल होते ही अनुवाद मिल जाता है; सब fail हों तो कारण
`TranslationUnavailable` में लौटता है (UI उसे notification में दिखाता है)।
"""

import re
import requests

USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0 Safari/537.36 DM-Office-Translator"
)

GOOGLE_GTX_URL = "https://translate.googleapis.com/translate_a/single"
GOOGLE_CLIENTS5_URL = "https://clients5.google.com/translate_a/t"
MYMEMORY_URL = "https://api.mymemory.translated.net/get"

GOOGLE_MAX_CHARS = 1500
MYMEMORY_MAX_CHARS = 450

MYMEMORY_ERROR_MARKERS = (
    "mymemory warning",
    "query length limit exceeded",
    "invalid language pair",
    "please select two distinct languages",
    "you used all available free translations",
)


class BlockedError(Exception):
    """Google ने HTML "Sorry..." पेज लौटाया — नेटवर्क/IP ब्लॉक।"""


class TranslationUnavailable(Exception):
    """कोई भी provider काम नहीं कर सका; message में कारण होता है।"""


def looks_blocked(body):
    """HTML ब्लॉक पेज पहचानें।"""
    head = (body or "")[:600].lower()
    return (
        "<html" in head
        or "sorry..." in head
        or "automated queries" in head
        or "unusual traffic" in head
    )


def _split_long_line(line, max_chars):
    """एक लंबी पंक्ति को वाक्य या शब्द की सीमा पर max_chars के अंदर बाँटें।"""
    if len(line) <= max_chars:
        return [line]

    chunks = []
    # पहले वाक्य की सीमा पर बाँटने की कोशिश करें
    parts = re.split(r"(?<=[.!?।])\s+", line)
    current = ""

    for part in parts:
        if not part:
            continue
        if len(part) > max_chars:
            # वाक्य ही max_chars से बड़ा है — शब्दों पर बाँटें
            if current:
                chunks.append(current)
                current = ""
            words = part.split(" ")
            buf = ""
            for word in words:
                if len(word) > max_chars:
                    if buf:
                        chunks.append(buf)
                        buf = ""
                    for i in range(0, len(word), max_chars):
                        chunks.append(word[i : i + max_chars])
                elif not buf:
                    buf = word
                elif len(buf) + 1 + len(word) <= max_chars:
                    buf += " " + word
                else:
                    chunks.append(buf)
                    buf = word
            if buf:
                chunks.append(buf)
            continue

        if not current:
            current = part
        elif len(current) + 1 + len(part) <= max_chars:
            current += " " + part
        else:
            chunks.append(current)
            current = part

    if current:
        chunks.append(current)
    return chunks


def _chunk_text(text, max_chars):
    """लंबे पाठ को नई पंक्तियाँ सुरक्षित रखते हुए max_chars के टुकड़ों में बाँटें।"""
    if not text or len(text) <= max_chars:
        return [text]

    lines = text.splitlines(keepends=True)
    chunks = []
    current = ""

    for line in lines:
        if len(line) > max_chars:
            if current:
                chunks.append(current)
                current = ""
            newline = "\n" if line.endswith("\n") else ""
            core = line[:-1] if newline else line
            sub_chunks = _split_long_line(core, max_chars)
            for idx, sub in enumerate(sub_chunks):
                suffix = newline if (idx == len(sub_chunks) - 1) else ""
                chunks.append(sub + suffix)
            continue

        if len(current) + len(line) <= max_chars:
            current += line
        else:
            if current:
                chunks.append(current)
            current = line

    if current:
        chunks.append(current)
    return chunks


def _get(session, url, params, timeout):
    return session.get(
        url, params=params, timeout=timeout, headers={"User-Agent": USER_AGENT}
    )


def _google_gtx_single(text, source, target, session, timeout):
    response = _get(
        session,
        GOOGLE_GTX_URL,
        {"client": "gtx", "sl": source, "tl": target, "dt": "t", "q": text},
        timeout,
    )

    if response.status_code == 429:
        raise RuntimeError("rate-limit")

    if looks_blocked(getattr(response, "text", "") or ""):
        raise BlockedError("google gtx blocked")

    response.raise_for_status()
    data = response.json()

    parts = []
    if isinstance(data, list) and data and isinstance(data[0], list):
        for item in data[0]:
            if isinstance(item, list) and item and isinstance(item[0], str):
                parts.append(item[0])

    result = "".join(parts).strip()
    if not result:
        raise RuntimeError("empty")
    return result


def google_gtx(text, source, target, session, timeout):
    chunks = _chunk_text(text, GOOGLE_MAX_CHARS)
    if len(chunks) == 1:
        return _google_gtx_single(text, source, target, session, timeout)

    translated_parts = []
    for chunk in chunks:
        if not chunk.strip():
            translated_parts.append(chunk)
            continue
        trailing_nl = "\n" if chunk.endswith("\n") else ""
        translated_parts.append(
            _google_gtx_single(chunk.strip(), source, target, session, timeout)
            + trailing_nl
        )
    return " ".join(p for p in translated_parts if p).replace("\n ", "\n").strip()


def _google_clients5_single(text, source, target, session, timeout):
    response = _get(
        session,
        GOOGLE_CLIENTS5_URL,
        {"client": "dict-chrome-ex", "sl": source, "tl": target, "q": text},
        timeout,
    )

    if response.status_code == 429:
        raise RuntimeError("rate-limit")

    if looks_blocked(getattr(response, "text", "") or ""):
        raise BlockedError("google clients5 blocked")

    response.raise_for_status()
    data = response.json()

    result = ""

    if isinstance(data, list):
        if data and isinstance(data[0], str):
            result = " ".join(part for part in data if isinstance(part, str))
        elif data and isinstance(data[0], list):
            result = " ".join(
                item[0] for item in data
                if isinstance(item, list) and item and isinstance(item[0], str)
            )
    elif isinstance(data, dict):
        sentences = data.get("sentences") or []
        result = " ".join(
            sentence.get("trans", "")
            for sentence in sentences
            if isinstance(sentence, dict)
        )

    result = result.strip()
    if not result:
        raise RuntimeError("empty")
    return result


def google_clients5(text, source, target, session, timeout):
    chunks = _chunk_text(text, GOOGLE_MAX_CHARS)
    if len(chunks) == 1:
        return _google_clients5_single(text, source, target, session, timeout)

    translated_parts = []
    for chunk in chunks:
        if not chunk.strip():
            translated_parts.append(chunk)
            continue
        trailing_nl = "\n" if chunk.endswith("\n") else ""
        translated_parts.append(
            _google_clients5_single(
                chunk.strip(), source, target, session, timeout
            )
            + trailing_nl
        )
    return " ".join(p for p in translated_parts if p).replace("\n ", "\n").strip()


def _mymemory_single(text, source, target, session, timeout):
    response = _get(
        session,
        MYMEMORY_URL,
        {"q": text, "langpair": f"{source}|{target}"},
        timeout,
    )
    if response.status_code == 429:
        raise RuntimeError("rate-limit")

    response.raise_for_status()
    data = response.json()

    # v3.13.3 — MyMemory कोटा ख़त्म होने पर भी HTTP 200 के साथ responseStatus=429
    # या translatedText में MYMEMORY WARNING लौटाता है।
    status = (data or {}).get("responseStatus")
    if status is not None and str(status) != "200":
        raise RuntimeError(f"mymemory status={status}")

    if (data or {}).get("quotaFinished"):
        raise RuntimeError("mymemory quota finished")

    payload = (data or {}).get("responseData") or {}
    result = (payload.get("translatedText") or "").strip()

    if not result:
        raise RuntimeError("empty")

    lowered = result.lower()
    if any(marker in lowered for marker in MYMEMORY_ERROR_MARKERS):
        raise RuntimeError("mymemory error response")

    return result


def mymemory(text, source, target, session, timeout):
    chunks = _chunk_text(text, MYMEMORY_MAX_CHARS)
    if len(chunks) == 1:
        return _mymemory_single(text, source, target, session, timeout)

    translated_parts = []
    for chunk in chunks:
        if not chunk.strip():
            translated_parts.append(chunk)
            continue
        trailing_nl = "\n" if chunk.endswith("\n") else ""
        translated_parts.append(
            _mymemory_single(chunk.strip(), source, target, session, timeout)
            + trailing_nl
        )
    return " ".join(p for p in translated_parts if p).replace("\n ", "\n").strip()


PROVIDERS = (
    ("google", google_gtx),
    ("google-clients5", google_clients5),
    ("mymemory", mymemory),
)


def translate(text, source, target, session=None, timeout=8):
    """क्रम से providers आज़माएँ।

    लौटाता है: (translated_text, provider_name)
    सब fail हों तो TranslationUnavailable उठाता है।
    """
    active_session = session if session is not None else requests
    reasons = []
    blocked = 0

    for name, provider in PROVIDERS:
        try:
            return provider(text, source, target, active_session, timeout), name
        except BlockedError:
            blocked += 1
            reasons.append(f"{name}: blocked")
        except Exception as exc:  # noqa: BLE001 — हर provider अलग तरह से fail हो सकता है
            reasons.append(f"{name}: {type(exc).__name__}")

    raise TranslationUnavailable(
        f"blocked={blocked}; " + "; ".join(reasons)
    )
