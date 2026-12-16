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
    shared = sorted(set(content_words(title)) & set(content_words(thumb)))
    if len(shared) >= 2:
        out.append(f"thumbnail_text repeats the title ({', '.join(shared)}); use different words for the same promise")
    return out


def short_thumb(text: str, words: int = THUMB_MAX_WORDS) -> str:
    """Fallback when the model keeps writing a long thumbnail: the first few content words."""
    keep = [w for w in re.findall(r"[A-Za-z0-9']+", str(text)) if w.lower() not in STOP][:words]
    return " ".join(keep) + ("?" if str(text).strip().endswith("?") and keep else "")
