"""Deterministic vocabulary check: no LLM involved.

Answers two separate questions about a scene:
  - leaks: which words is this learner not supposed to see?
  - new-word density: how much of the text is new, even if allowed?
"""

import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum
from functools import cache

import jieba

from .vocab import lexicon, transparent_words

HAN = r"[\u3400-\u4dbf\u4e00-\u9fff]+"
LATIN = r"[^\W\d_\u3400-\u4dbf\u4e00-\u9fff]+"
RUN = re.compile(f"{HAN}|{LATIN}")
SENTENCE = re.compile(r"[^。！？!?\n]+[。！？!?]*[”’」』\"]*")


class Kind(StrEnum):
    KNOWN = "known"
    NEW = "new"
    NAME = "name"
    LEAK = "leak"


@dataclass(frozen=True)
class Token:
    text: str
    kind: Kind
    sentence: int


@dataclass(frozen=True)
class Report:
    sentences: tuple[str, ...]
    tokens: tuple[Token, ...]
    max_new_density: float

    def _count(self, kind: Kind) -> Counter[str]:
        return Counter(t.text for t in self.tokens if t.kind is kind)

    def _share(self, kind: Kind) -> float:
        # Names are left out: repeating one must not make a scene look easier.
        words = sum(t.kind is not Kind.NAME for t in self.tokens)
        return sum(t.kind is kind for t in self.tokens) / words if words else 0.0

    @property
    def leaks(self) -> Counter[str]:
        return self._count(Kind.LEAK)

    @property
    def new_words(self) -> Counter[str]:
        return self._count(Kind.NEW)

    @property
    def leak_rate(self) -> float:
        return self._share(Kind.LEAK)

    @property
    def new_density(self) -> float:
        return self._share(Kind.NEW)

    @property
    def passed(self) -> bool:
        return (
            bool(self.tokens)
            and not self.leaks
            and self.new_density <= self.max_new_density
        )

    def leaks_by_sentence(self) -> dict[str, list[str]]:
        """What the rewrite step needs: only the broken sentences, and why."""
        found: dict[int, list[str]] = {}
        for t in self.tokens:
            if t.kind is Kind.LEAK and t.text not in found.setdefault(t.sentence, []):
                found[t.sentence].append(t.text)
        return {self.sentences[i]: words for i, words in found.items()}


@cache
def _base_segmenter() -> jieba.Tokenizer:
    jieba.setLogLevel("WARNING")
    segmenter = jieba.Tokenizer()
    segmenter.initialize()
    for word in lexicon():
        if not segmenter.FREQ.get(word):
            segmenter.add_word(word)
    return segmenter


# 看见 (see) splits into 看不见 (cannot see) and 看得见 (can see), but jieba finds
# 不见 (gone) in there. Listed by hand: the same rule on 再见 would break 再不见.
SPLIT_BY_RESULT = ("看见", "听见", "遇见", "遇到", "收到", "得到", "打开", "离开", "分开")
POTENTIAL = {v[0] + mark + v[1]: v for v in SPLIT_BY_RESULT for mark in "不得"}


def _segmenter(words: Iterable[str]) -> jieba.Tokenizer:
    """A private copy, so one learner's words never affect another's."""
    base = _base_segmenter()
    segmenter = jieba.Tokenizer()
    segmenter.FREQ = base.FREQ.copy()
    segmenter.total = base.total
    segmenter.initialized = True
    for word in (*words, *POTENTIAL):
        if not segmenter.FREQ.get(word):
            segmenter.add_word(word)
    return segmenter


class VocabularyValidator:
    def __init__(
        self,
        known: Iterable[str],
        new: Iterable[str] = (),
        names: Iterable[str] = (),
        max_new_density: float = 0.05,
    ):
        self.known = frozenset(known)
        self.new = frozenset(new) - self.known
        self.names = frozenset(names)
        self.max_new_density = max_new_density
        self._allowed = self.known | self.new
        self._segment = _segmenter(self._allowed)
        longest_first = sorted(self.names, key=len, reverse=True)
        self._name_split = (
            re.compile(f"({'|'.join(map(re.escape, longest_first))})")
            if longest_first
            else None
        )

    def check(self, text: str) -> Report:
        return self.check_sentences(
            s for m in SENTENCE.finditer(text) if RUN.search(s := m.group().strip())
        )

    def check_sentences(self, sentences: Iterable[str]) -> Report:
        """Like check(), for text already split. Token.sentence is the index."""
        sentences = tuple(sentences)
        tokens = tuple(
            Token(word, kind, i)
            for i, sentence in enumerate(sentences)
            for word, kind in self._classify_sentence(sentence)
        )
        return Report(sentences, tokens, self.max_new_density)

    def _classify_sentence(self, sentence: str):
        parts = self._name_split.split(sentence) if self._name_split else [sentence]
        for part in parts:
            if part in self.names:
                yield part, Kind.NAME
                continue
            for run in RUN.findall(part):
                if re.fullmatch(HAN, run):
                    for word in self._segment.lcut(run, HMM=False):
                        yield from self._classify(word)
                else:
                    yield run, Kind.LEAK

    def _classify(self, word: str) -> list[tuple[str, Kind]]:
        if word in self.new:
            return [(word, Kind.NEW)]
        if word in self.known or POTENTIAL.get(word) in self.known:
            return [(word, Kind.KNOWN)]
        # A real HSK word the learner does not know is a leak, even when every
        # character is familiar. Anything else may just be jieba gluing words
        # together (三个, 看书), so look at the parts.
        if word not in lexicon() or word in transparent_words():
            if parts := self._split(word):
                return [pair for part in parts for pair in self._classify(part)]
        return [(word, Kind.LEAK)]

    def _split(self, word: str) -> list[str] | None:
        """Fewest smaller words that make up `word`, or None."""
        best: list[list[str] | None] = [[]] + [None] * len(word)
        for end in range(1, len(word) + 1):
            for start in range(end):
                piece, head = word[start:end], best[start]
                if head is None or piece == word:
                    continue
                if piece not in self._allowed and piece not in lexicon():
                    continue
                if best[end] is None or len(head) + 1 < len(best[end]):
                    best[end] = [*head, piece]
        return best[-1]
