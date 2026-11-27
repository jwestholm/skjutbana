"""Whole-utterance matching and the wake window; shared by worker, app and offline tests."""
from __future__ import annotations
import re
import unicodedata

ALIASES = {'start': 'starta', 'bakåt': 'tillbaka', 'okej': 'välj'}

def normalize(text):
    text = unicodedata.normalize('NFC', str(text)).casefold()
    # Strip punctuation, never discard words or use substring/fuzzy matching.
    return ' '.join(re.sub(r'[^\wåäö]+', ' ', text, flags=re.UNICODE).split())

def canonical(text):
    value = normalize(text)
    return ALIASES.get(value, value)

def match(text, phrases):
    value = canonical(text)
    return value if value in phrases else None

class WakeWindow:
    def __init__(self, seconds=30.0):
        self.seconds = seconds
        self.until = 0.0
    def active(self, now):
        return now < self.until
    def wake(self, now):
        self.until = now + self.seconds
    def accepted(self, now):
        if self.active(now): self.wake(now)
    def candidate(self, text, now, phrases):
        words = normalize(text).split()
        woke = bool(words and words[0] == 'spelet')
        if woke:
            self.wake(now)
            words = words[1:]
        if not self.active(now): return False, None
        return woke, match(' '.join(words), phrases)
