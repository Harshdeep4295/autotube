"""
Title + thumbnail checks shared by both tracks. The two are one unit: search cuts a title near
60 characters, a thumbnail holds about three words at feed size, and a thumbnail that repeats
the title wastes half of what the viewer sees before clicking.
"""

import re
from typing import List

TITLE_MAX = 60
THUMB_MAX_WORDS = 3
STOP = {"the", "a", "an", "of", "for", "to", "in", "on", "and", "or", "is", "are", "with", "your", "you", "my",
        "i", "this", "that", "it", "how", "what", "why", "do", "does", "so", "like", "explained", "you're"}


def content_words(text: str) -> List[str]:
    return [w for w in re.findall(r"[a-z0-9']+", str(text).lower()) if w not in STOP and len(w) > 1]


# Channel click-rate data (Sep-Dec 2026): thumbnails selling privacy ("DATA STAYS HOME", "CODE STAYS
# HOME", "NO CLOUD") got 0.5-1% of viewers to click; ones naming the hardware or the result ("ZERO GPU",
# "HD VIDEO ANYWHERE") got 7-12%. Privacy may be the small subtext, never the thumbnail's big words.
PRIVACY_THUMB = re.compile(r"\b(stays? (home|local|yours|private)|no cloud|private|privacy|offline|telemetry|"
                           r"your data|data stays|no tracking|no spying)\b", re.I)


# "Can You Run X at Home?" titles: the ones that answer with hardware got clicks ("Not on 16 GB": 3.6%,
# 199 views in 4 days); "The Honest Answer" got 10 views. The answer must be the hardware.
CAN_RUN = re.compile(r"\bcan (you|your (pc|laptop|computer|gpu|mac))\b.{0,40}?\brun\b", re.I)
HARDWARE = re.compile(r"\b\d+(\.\d+)?\s?(gb|tb)\b|\b(no|zero|one|1|a single|any|your) (gpu|graphics card|cpu)s?\b|"
                      r"\b(cpu|gpu|laptop|phone|mac|raspberry pi|data cent(er|re)|server)s?\b", re.I)


def packaging_problems(title: str, thumb: str, thumb_words: int = THUMB_MAX_WORDS, kind: str = "") -> List[str]:
    out = []
    if len(title) > TITLE_MAX:
        out.append(f"the title has {len(title)} characters; the limit is {TITLE_MAX}")
    n = len(str(thumb).split())
    if n > thumb_words:
        out.append(f"thumbnail_text has {n} words; the limit is {thumb_words}")
    if kind and PRIVACY_THUMB.search(str(thumb)):
        out.append(f"thumbnail_text '{thumb}' sells privacy, which few people click; name the hardware or the "
                   "result instead (ZERO GPU, 4 GB RAM, FREE AI VIDEO, ASK YOUR PDFS) and put privacy in the subtext")
    if kind and (m := CAN_RUN.search(str(title))) and not HARDWARE.search(str(title)[m.end():]):
        out.append(f"the title '{title}' asks 'can you run it' but names no hardware; end it "
                   "with the answer the source supports, e.g. 'Not on 16 GB', 'Yes, on an 8 GB GPU', 'Only on a Data Center GPU', never 'The Honest Answer' or 'What It Can Do'")
    shared = sorted(set(content_words(title)) & set(content_words(thumb)))
    if len(shared) >= 2:
        out.append(f"thumbnail_text repeats the title ({', '.join(shared)}); use different words for the same promise")
    return out


def short_thumb(text: str, words: int = THUMB_MAX_WORDS) -> str:
    """Fallback when the model keeps writing a long thumbnail: the first few content words."""
    keep = [w for w in re.findall(r"[A-Za-z0-9']+", str(text)) if w.lower() not in STOP][:words]
    return " ".join(keep) + ("?" if str(text).strip().endswith("?") and keep else "")
