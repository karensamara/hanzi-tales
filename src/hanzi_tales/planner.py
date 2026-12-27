"""Plans a whole story before any Chinese is written.

The writer has to juggle a tiny vocabulary, and plot is what suffers. The
planner has no vocabulary limit: it decides where the story goes, and the writer
only has to tell one chapter of it.
"""

import json
from functools import cache

from pydantic import BaseModel, Field

from .levels import LEVELS, Level
from .llm import LLM, LLMError, Strict, Usage
from .vocab import DATA, lexicon

CHAPTERS = 4
MAX_WORDS = 3  # that a plan may add per chapter


class Origin(BaseModel):
    work: str
    date: str | None
    url: str
    excerpt: str | None
    note: str | None


class Quiz(BaseModel):
    right: str
    wrong: list[str]


class Card(BaseModel):
    """An expression and the story behind it, checked by hand against a source."""

    id: str
    kind: str
    said: str  # what people actually say
    rest: str  # the part they leave out, if any
    pinyin: str
    literal: str
    meaning: str
    use: str
    origin: Origin
    beats: list[str]
    premise: str
    words: list[str]  # extra words the story cannot do without
    quiz: Quiz


@cache
def cards() -> dict[str, Card]:
    raw = json.loads((DATA / "culture.json").read_text(encoding="utf-8"))
    return {c["id"]: Card(**c) for c in raw}


def card_words(card: Card, number: int) -> tuple[str, ...]:
    """New words for chapter `number`. The legend's own words wait for the legend."""
    return (card.said,) if number == 1 else (card.said, *card.words)


class ChapterPlan(Strict):
    events: str = Field(description="What happens, in 2 to 4 concrete sentences")
    hook: str = Field(description="The unresolved moment the chapter stops at")
    words: list[str] = Field(
        description="3 to 6 Chinese words that this chapter is about and a beginner "
        "does not know, most important first, such as 国王 监狱 危险. Single dictionary "
        "words of 1 or 2 characters: never phrases, sentences or names. The first 3 "
        "found in the HSK dictionary are used, so pick common ones: 比赛, not 比武"
    )


class Plan(Strict):
    want: str = Field(description="What the main character wants, and what is at stake")
    secret: str = Field(description="What the reader only finds out later")
    chapters: list[ChapterPlan] = Field(description=f"Exactly {CHAPTERS} chapters")


SYSTEM = """\
You plan short interactive stories in {chapters} chapters. Another writer turns each \
chapter into {lines} {simplicity} Chinese sentences, with about {about} everyday \
words plus the few you ask for, so use concrete actions and dialogue. Simple words \
do not mean small stakes: danger, prison, a king or a fight can be told simply. No \
abstract ideas or long descriptions.

- The first chapter opens with a problem, not with an introduction.
- Someone wants something, and something real can go wrong.
- Every chapter except the last stops at a moment that makes the reader need the next one.
- Readers choose between options at the end of a chapter. Leave room for that: \
plan events that can follow from different choices, but do not write the options.
- If the premise names a book, the reader wants to recognize it. Chapter 1 opens in \
the book's own starting situation, and the plot follows its central conflict: who \
the characters are to each other, what traps them, what they are offered. Give \
those roles to the main characters listed. Write new scenes and dialogue in your \
own words, never the book's text.
- The last chapter pays off the secret. Humor and warmth are welcome."""

CULTURE = """\

The story must teach one Chinese expression to someone who does not know the \
culture behind it. Shape:
1. A situation today. Someone says only 「{said}」 and does not explain it. The main \
character does not understand, and neither does the reader.
2. Someone tells the main character where it comes from. Tell exactly these facts, \
in this order, adding nothing to them:
{beats}
3. Back to today. Something turns the situation around so the expression starts to \
make sense.
4. The main character uses the expression correctly, to the right person.

Expression: {said} ({literal})
Meaning: {meaning}
How it is used: {use}"""


def plan_words(plan: Plan, number: int, known: set[str] | frozenset[str]) -> tuple[str, ...]:
    """The words the plan asks for, if the dictionary can explain them."""
    asked = dict.fromkeys(plan.chapters[number - 1].words)
    return tuple(w for w in asked if w in lexicon() and w not in known)[:MAX_WORDS]


def system_prompt(level: Level) -> str:
    return SYSTEM.format(
        chapters=CHAPTERS,
        lines=level.lines,
        simplicity=level.simplicity,
        about=level.about,
    )


class Planner:
    def __init__(self, llm: LLM):
        self.llm = llm

    def plan(
        self, premise: str, names: list[str], card: Card | None = None, level: int = 1
    ) -> tuple[Plan, Usage]:
        prompt = f"Premise: {premise}\nMain characters: {' '.join(names)}"
        if card:
            beats = "\n".join(f"   - {b}" for b in card.beats)
            prompt += "\n" + CULTURE.format(**{**card.model_dump(), "beats": beats})
        total, usable = Usage(), None
        for _ in range(3):  # the schema cannot enforce any of this
            plan, usage = self.llm.ask(system_prompt(LEVELS[level]), prompt, Plan)
            total += usage
            if len(plan.chapters) != CHAPTERS:
                continue
            usable = plan
            # A culture card brings its own words.
            if card or all(lexicon().keys() & c.words for c in plan.chapters):
                return plan, total
        if usable is None:
            raise LLMError(f"the plan has {len(plan.chapters)} chapters")
        return usable, total  # tells the story with everyday words


def chapter_brief(plan: Plan, number: int, card: Card | None = None) -> str:
    """What the writer is told about chapter `number` (from 1)."""
    chapter = plan.chapters[number - 1]
    text = (
        f"What is at stake: {plan.want}\n"
        f"This chapter ({number} of {len(plan.chapters)}): {chapter.events}\n"
        f"Stop at this moment: {chapter.hook}\n"
        "Follow this plan, but let it grow out of the reader's last choice. "
        "The choices must lead to clearly different things."
    )
    if card and number == 1:
        text += f"\nSomeone says 「{card.said}」 and does not explain it."
    if card and number == 2:
        beats = "\n".join(f"- {b}" for b in card.beats)
        text += f"\nTell these facts in this order and add none:\n{beats}"
    if card and number == CHAPTERS:
        text += f"\nThe main character says 「{card.said}」. It means: {card.meaning}"
    return text
