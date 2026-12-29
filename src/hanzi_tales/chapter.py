"""Turns a loop result into what the reader and the trace panel show."""

import random
import re
from collections.abc import Iterable
from unicodedata import normalize

from pypinyin import Style, lazy_pinyin

from .loop import Attempt, Result
from .planner import cards
from .validator import HAN, Kind, Token
from .vocab import lexicon
from .writer import Brief


# Everyday reading of words with several, where pypinyin picks another one.
USUAL = {
    "得": "de",
    "地": "de",
    "长": "cháng",
    "东西": "dōngxi",
    "多少": "duōshao",
    "告诉": "gàosu",
    "妻子": "qīzi",
}
# 只 counts animals (zhī) after one of these, and means "only" (zhǐ) elsewhere.
BEFORE_MEASURE = set("这那哪几两一二三四五六七八九十百")


def _join(pinyin: str) -> str:
    """'nǚ ér' -> "nǚ'ér", 'péng you' -> 'péngyou'."""
    first, *rest = pinyin.split()
    return first + "".join(
        f"'{s}" if normalize("NFD", s)[0] in "aoe" else s for s in rest
    )


def readings(words: list[str]) -> list[tuple[str, list[str]]]:
    """Pinyin and dictionary meanings for each word of a line.

    The HSK dictionary decides, because pypinyin misses neutral tones (péngyou)
    and prefers formal readings (shuí). pypinyin sees the neighbouring words, so
    it picks between readings when the dictionary has several.
    """
    syllables = iter(lazy_pinyin(words, style=Style.TONE))
    out = []
    for previous, word in zip(["", *words], words, strict=False):
        count = len(word) if re.fullmatch(HAN, word) else 1
        guess = "".join(next(syllables) for _ in range(count))
        guess = USUAL.get(word, guess)
        if word == "只":
            guess = "zhī" if previous and previous[-1] in BEFORE_MEASURE else "zhǐ"
        entry = lexicon().get(word)
        if card := next((c for c in cards().values() if c.said == word), None):
            out.append((card.pinyin, [f"literal: {card.literal}"]))
            continue
        if entry is None:
            out.append((guess, []))
            continue
        forms = [(_join(f["pinyin"]), f["meanings"]) for f in entry["forms"]]
        same = [f for f in forms if f[0] == guess]
        # Capitalized forms are surnames and place names.
        common = [f for f in forms if f[0][0].islower()]
        pinyin, meanings = (same or common or forms)[0]
        out.append((pinyin, meanings[:3]))
    return out


def quiz_words(words: Iterable[str], count: int) -> list[dict]:
    """Random words whose reading does not depend on the sentence."""
    single = sorted(w for w in words if len(lexicon()[w]["forms"]) == 1)
    chosen = random.sample(single, min(count, len(single)))
    return [
        {"text": word, "pinyin": readings([word])[0][0], "kind": Kind.KNOWN}
        for word in chosen
    ]


def segments(line: str, tokens: list[Token]) -> list[dict]:
    """The whole line in order: words with their kind, plain text between them."""
    out: list[dict] = []
    position = 0
    for token in tokens:
        start = line.index(token.text, position)
        if start > position:
            out.append({"text": line[position:start]})
        out.append({"text": token.text, "kind": token.kind})
        position = start + len(token.text)
    if position < len(line):
        out.append({"text": line[position:]})
    return out


def annotate(line: list[dict]) -> list[dict]:
    """Add pinyin and meanings. Done on read, so fixes reach saved stories."""
    found = iter(readings([s["text"] for s in line if "kind" in s]))
    out = []
    for segment in line:
        if "kind" in segment:
            pinyin, meanings = next(found)
            if segment["kind"] == Kind.NAME:
                # A name in Latin letters already shows how it is read.
                han = re.fullmatch(HAN, segment["text"])
                pinyin, meanings = pinyin.capitalize() if han else "", []
            segment = {**segment, "pinyin": pinyin, "meanings": meanings}
        out.append(segment)
    return out


def _trace_attempt(attempt: Attempt, previous: Attempt | None) -> dict:
    lines = attempt.scene.lines
    before = previous.scene.lines if previous else lines
    if attempt.redraft or len(before) != len(lines):
        before = lines  # a new draft has no line by line changes to show
    return {
        "passed": attempt.report.passed,
        "leaks": list(attempt.report.leaks),
        "leak_rate": attempt.report.leak_rate,
        "new_density": attempt.report.new_density,
        "seconds": attempt.seconds,
        "cost": attempt.usage.cost,
        "changes": [
            {"before": b, "after": a}
            for b, a in zip(before, lines, strict=True)
            if a != b
        ],
    }


def _trace_critic(result: Result) -> dict | None:
    if result.review is None:
        return None
    lines = result.attempts[result.review.attempt].scene.lines
    return {
        "attempt": result.review.attempt,
        "seconds": result.review.seconds,
        "cost": result.review.usage.cost,
        "issues": [
            {"line": lines[i], "problem": problem}
            for i, problem in result.review.issues.items()
        ],
    }


def build_chapter(result: Result, brief: Brief, model: str) -> dict:
    best = result.best
    split = len(best.scene.sentences)
    lines = [
        segments(line, [t for t in best.report.tokens if t.sentence == i])
        for i, line in enumerate(best.scene.lines)
    ]
    used = {t.text for t in best.report.tokens}
    previous = (None, *result.attempts)
    return {
        "sentences": lines[:split],
        "choices": lines[split:],
        "trace": {
            "model": model,
            "passed": best.report.passed,
            "error": result.error,
            "critic": _trace_critic(result),
            "new": [{"word": w, "used": w in used} for w in brief.new],
            "review": [{"word": w, "used": w in used} for w in brief.review],
            "attempts": [
                _trace_attempt(a, p)
                for a, p in zip(result.attempts, previous, strict=False)
            ],
        },
    }


def plain_lines(chapter: dict) -> list[str]:
    return [
        "".join(s["text"] for s in line)
        for line in chapter["sentences"] + chapter["choices"]
    ]
