"""Weighted log-odds ratio with an informative Dirichlet prior (Monroe, Colaresi and Quinn
2008, "Fightin' Words"). Pure functions; counts in, z-scores out."""

from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Iterable

TOKEN = re.compile(r"[a-z][a-z'-]{2,}")
# Function words plus House procedure, so the signature words are about substance. The last
# line and "fin" are fragments of words left by PDFs whose fonts lose a letter ("whether" -> "hether").
STOP = frozenset("""
the and that this with for are was were have has had not but you your they them their there
which will would shall should could can may might been being from into upon also than then
what when where who whom whose why how all any each other such only same very more most much
many some few its our ours ourselves his her hers him she he it we us me my mine itself these
those about above after again against before below between both down during further here off
once out over own under until while just now too yet one two three said say says sir madam hon
honourable member members minister ministers house speaker chairman chairperson deputy shri
shrimati smt government lok sabha question questions answer reply kindly please know whether
state statement point order bill clause motion also like well make made going want think
english hindi translation interruptions interruption
beg page hon'ble inform introduce propose thereof contained namely originally delivered
dated gazette part-ii moved taken relating respective subsequently fin
ent ing ion ble tion ment oern hether hich hen ith ould ithout ere
""".split())  # noqa: SIM905

# Hindi function words and forms of address.
DEVANAGARI = re.compile(r"[ऀ-ॣ०-ॿ]{2,}")
HINDI_STOP = frozenset("""
के का की को में है हैं से और पर भी यह वह इस उस एक कि जो तो था थी थे ने हो कर लिए नहीं
ही या गया गई किया करने करते रहे रहा होता होती होगा अपने अपनी साथ बात बहुत आप हम मैं जी
श्री माननीय सदस्य मंत्री अध्यक्ष महोदय महोदया सभापति सरकार सदन
""".split())  # noqa: SIM905


def tokens(text: str) -> list[str]:
    return [t for t in TOKEN.findall(text.lower()) if t not in STOP]


def word_tokens(text: str) -> list[str]:
    """English tokens (shared stop list) plus Devanagari words outside a short stop list."""
    return tokens(text) + [w for w in DEVANAGARI.findall(text) if w not in HINDI_STOP]


def counts(texts: Iterable[str]) -> Counter[str]:
    c: Counter[str] = Counter()
    for t in texts:
        c.update(tokens(t))
    return c


def log_odds(a: Counter[str], b: Counter[str], prior: Counter[str],
             prior_size: float = 10_000.0, min_count: int = 10) -> dict[str, float]:
    """z-score of each word's log-odds in `a` versus `b`, shrunk toward `prior`.

    Positive: characteristic of `a`; negative: of `b`. The prior is the pooled vocabulary
    scaled to `prior_size` pseudo-counts.
    """
    n_a, n_b, n_p = sum(a.values()), sum(b.values()), sum(prior.values())
    if not (n_a and n_b and n_p):
        return {}
    scale = prior_size / n_p
    a0 = prior_size
    z = {}
    for w, pc in prior.items():
        if a[w] + b[w] < min_count:
            continue
        aw = pc * scale
        la = math.log((a[w] + aw) / (n_a + a0 - a[w] - aw))
        lb = math.log((b[w] + aw) / (n_b + a0 - b[w] - aw))
        var = 1 / (a[w] + aw) + 1 / (b[w] + aw)
        z[w] = (la - lb) / math.sqrt(var)
    return z
