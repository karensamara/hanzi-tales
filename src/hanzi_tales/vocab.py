"""HSK word lists."""

import json
from functools import cache
from importlib.resources import files

DATA = files("hanzi_tales") / "data"

# Current HSK list. "old-1" is the classic 150-word HSK 1.
DEFAULT_LEVEL = "newest-1"

# Part-of-speech tags: particle, adverb, preposition, conjunction.
GRAMMAR = {"u", "d", "p", "c"}


@cache
def lexicon() -> dict[str, dict]:
    """Every HSK word, with its levels, pinyin and meanings."""
    return json.loads((DATA / "hsk.json").read_text(encoding="utf-8"))


@cache
def transparent_words() -> frozenset[str]:
    """HSK words that can be understood from their parts."""
    lines = (DATA / "transparent.txt").read_text(encoding="utf-8").splitlines()
    return frozenset(s for line in lines if (s := line.strip()) and s[0] != "#")


def words_at(*levels: str) -> frozenset[str]:
    """Words in the given levels, e.g. words_at("newest-1", "newest-2")."""
    found = frozenset(w for w, e in lexicon().items() if set(levels) & set(e["levels"]))
    if not found:
        raise ValueError(f"no words for levels {levels}")
    return found


def next_new_word(level: str, known: set[str] | frozenset[str]) -> str:
    """The most common noun or verb of `level` the learner does not know yet.

    Words that are also particles, adverbs, prepositions or conjunctions
    (得, 就, 跟) are skipped: context alone rarely explains them.
    """
    candidates = [
        w
        for w in words_at(level) - known
        if {"n", "v"} & set(pos := lexicon()[w]["pos"]) and not GRAMMAR & set(pos)
    ]
    if not candidates:
        raise ValueError(f"every {level} word is already known")
    return min(candidates, key=lambda w: (lexicon()[w]["rank"], w))
