"""Prompts for writing and rewriting scenes."""

import re
from collections.abc import Iterable
from dataclasses import dataclass

from pydantic import Field, field_validator

from .levels import LEVELS
from .llm import LLM, Strict, Usage


class Scene(Strict):
    sentences: list[str] = Field(description="The story, one Chinese sentence per item")
    choices: list[str] = Field(description="2 or 3 short options for what happens next")

    @field_validator("choices")
    @classmethod
    def drop_numbering(cls, choices: list[str]) -> list[str]:
        """The screen has its own markers: '一、回家。' becomes '回家。'

        A note in brackets would tell the reader what the choice leads to.
        """
        choices = [re.sub(r"[（(][^（()）]*[)）]", "", c) for c in choices]
        return [re.sub(r"^[一二三1-3][、。.．\s]\s*", "", c).strip() for c in choices]

    @property
    def lines(self) -> list[str]:
        """Everything the learner reads, choices included."""
        return self.sentences + self.choices


class Rewrite(Strict):
    line: int = Field(description="Number of the line being replaced")
    text: str = Field(description="The new Chinese line")


class Rewrites(Strict):
    rewrites: list[Rewrite]


@dataclass(frozen=True)
class Brief:
    """What one scene must be about, and which words it may use."""

    premise: str
    known: frozenset[str]
    new: tuple[str, ...] = ()
    review: tuple[str, ...] = ()
    names: tuple[str, ...] = ()
    story_so_far: str = ""
    plan: str = ""  # from the planner
    clues: tuple[str, ...] = ()  # what a rewrite must not lose
    level: int = 1  # how to write; `known` decides which words


SYSTEM = """\
You write short interactive fiction in simplified Chinese for {audience}.

A program checks every word you write against the learner's vocabulary, and any \
word outside it is rejected. When the word you want is not available, change \
what happens in the story instead of looking for a synonym. The Chinese must \
still sound natural and the story must still make sense.

Write Chinese characters only: no pinyin, no translation, no English. The one \
exception is a name given in Latin letters: write it exactly as given.

{vocabulary}"""


def system_prompt(brief: Brief, show_words: bool = True) -> str:
    vocabulary = f"The learner is at HSK {brief.level} level. Use only HSK {brief.level} words."
    if show_words:
        words = " ".join(sorted(brief.known))
        vocabulary = f"The learner knows these words:\n{words}"
    return SYSTEM.format(
        audience=LEVELS[brief.level].audience, vocabulary=vocabulary
    )


def _context(brief: Brief) -> str:
    def words(items: Iterable[str]) -> str:
        return " ".join(items) or "(none)"

    story = f"Story so far:\n{brief.story_so_far}\n\n" if brief.story_so_far else ""
    plan = f"Plan:\n{brief.plan}\n" if brief.plan else ""
    return (
        f"{story}Premise: {brief.premise}\n{plan}"
        f"Names you may use: {words(brief.names)}\n"
        f"New words you may use: {words(brief.new)}\n"
        f"Words to review: {words(brief.review)}"
    )


def write_prompt(brief: Brief) -> str:
    level = LEVELS[brief.level]
    return (
        f"Write the next scene.\n\n{_context(brief)}\n\n"
        f"Length: {level.lines} {level.style}, then 2 or 3 choices. Use each new word "
        "once, where the context makes its meaning clear. Use every review word at "
        "least once if it fits naturally." + level.advice
    )


def redraft_prompt(brief: Brief, scene: Scene, unknown: Iterable[str]) -> str:
    draft = "\n".join(scene.lines)
    return (
        f"{write_prompt(brief)}\n\nThis draft was rejected, because the learner does "
        f"not know {' '.join(unknown)}:\n{draft}\n\n"
        "Write the whole scene again with the same events. Plan "
        "each line around the words the learner knows, instead of swapping words one "
        "by one."
    )


def rewrite_prompt(brief: Brief, scene: Scene, problems: dict[int, str]) -> str:
    lines = "\n".join(f"{i}. {line}" for i, line in enumerate(scene.lines))
    keep = ""
    if brief.clues:
        keep = (
            " A rewrite may use simpler words, but it must keep what the line does for "
            "the story. Never swap a clue for something that means something else, and "
            f"never drop it: {'; '.join(brief.clues)}."
        )
    fixes = "\n".join(f"{i}: {problem}" for i, problem in problems.items())
    return (
        f"This scene needs fixes.\n\n{_context(brief)}\n\n"
        f"Scene (the last {len(scene.choices)} lines are the "
        f"reader's choices):\n{lines}\n\nProblems by line:\n{fixes}\n\n"
        "Rewrite only the lines listed under problems. Each must fit the lines "
        "around it." + keep
    )


class SceneWriter:
    def __init__(self, llm: LLM, show_words: bool = True):
        self.llm = llm
        self.show_words = show_words  # False only for the eval baseline

    def write(self, brief: Brief) -> tuple[Scene, Usage]:
        return self.llm.ask(self._system(brief), write_prompt(brief), Scene)

    def redraft(
        self, brief: Brief, scene: Scene, unknown: Iterable[str]
    ) -> tuple[Scene, Usage]:
        prompt = redraft_prompt(brief, scene, unknown)
        return self.llm.ask(self._system(brief), prompt, Scene)

    def rewrite(
        self, brief: Brief, scene: Scene, problems: dict[int, str]
    ) -> tuple[dict[int, str], Usage]:
        prompt = rewrite_prompt(brief, scene, problems)
        answer, usage = self.llm.ask(self._system(brief), prompt, Rewrites)
        return {r.line: r.text for r in answer.rewrites}, usage

    def _system(self, brief: Brief) -> str:
        return system_prompt(brief, self.show_words)
