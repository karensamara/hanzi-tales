import pytest

from hanzi_tales.llm import LLMError, Usage
from hanzi_tales.planner import (
    CHAPTERS,
    ChapterPlan,
    Plan,
    Planner,
    card_words,
    cards,
    chapter_brief,
)
from hanzi_tales.validator import VocabularyValidator
from hanzi_tales.vocab import words_at

PLAN = Plan(
    want="w", secret="s", chapters=[ChapterPlan(events=f"e{i}", hook="h", words=["国王"]) for i in "1234"]
)


@pytest.mark.parametrize("card", cards().values(), ids=lambda c: c.id)
def test_cards_are_complete(card):
    assert card.origin.url.startswith("https://")
    # Either we quote the classical source or we say what is not known.
    assert card.origin.excerpt or card.origin.note
    assert len(card.beats) >= 3 and len(card.quiz.wrong) == 2
    assert not set(card.words) & words_at("newest-1")


@pytest.mark.parametrize("card", cards().values(), ids=lambda c: c.id)
def test_expression_is_read_as_one_word(card):
    check = VocabularyValidator(words_at("newest-1"), new=[card.said, *card.words])
    report = check.check(f"妈妈说：“{card.said}。”")
    assert report.new_words == {card.said: 1} and not report.leaks


def test_writer_gets_the_facts_only_when_they_are_told():
    card = cards()["saiweng"]
    briefs = [chapter_brief(PLAN, n, card) for n in range(1, CHAPTERS + 1)]
    assert "does not explain" in briefs[0] and card.beats[0] not in briefs[0]
    assert all(beat in briefs[1] for beat in card.beats)
    assert card.meaning in briefs[3]


def test_legend_words_wait_for_the_legend():
    card = cards()["saiweng"]
    assert card_words(card, 1) == ("塞翁失马",)
    assert "马" in card_words(card, 2)


class Plans:
    def __init__(self, *plans):
        self.plans = list(plans)

    def ask(self, system, prompt, shape):
        return self.plans.pop(0), Usage(cost=0.5)


def test_planner_asks_again_when_chapters_are_missing():
    short = PLAN.model_copy(update={"chapters": []})
    plan, usage = Planner(Plans(short, PLAN)).plan("p", ["小明"])
    assert plan == PLAN and usage.cost == 1.0
    with pytest.raises(LLMError):
        Planner(Plans(short, short, short)).plan("p", ["小明"])


def test_planner_asks_again_when_words_are_unusable():
    chapters = [c.model_copy(update={"words": ["A) Run"]}) for c in PLAN.chapters]
    wordless = PLAN.model_copy(update={"chapters": chapters})
    assert Planner(Plans(wordless, PLAN)).plan("p", ["小明"])[0] == PLAN
    # Better a plain story than none.
    assert Planner(Plans(wordless, wordless, short_plan())).plan("p", ["小明"])[0] == wordless
    # The card has its own words, so the plan does not need any.
    card = cards()["saiweng"]
    assert Planner(Plans(wordless)).plan("p", ["小明"], card)[0] == wordless


def short_plan():
    return PLAN.model_copy(update={"chapters": []})
