"""Both scenes were read by a learner, who found one confusing and one boring."""

import pytest

from hanzi_tales.chapter import build_chapter
from hanzi_tales.llm import LLMError, Usage
from hanzi_tales.loop import FREE_STORY, create_scene
from hanzi_tales.repetition import find_repetition
from hanzi_tales.validator import VocabularyValidator
from hanzi_tales.vocab import words_at
from hanzi_tales.writer import Brief, Scene, redraft_prompt, rewrite_prompt

KNOWN = words_at("newest-1")
NAMES = ("小明", "小红")
BORING = [
    "老师给了大家一些东西。",
    "下午，老师给小明的东西没有了。",
    "小明在学校里找。",
    "小红看见了小明的东西。",
    "小明说：“那是老师给我的东西。”",
    "小红不给他看那个东西。",
    "老师给小明的东西，小明还没有看见。",
]
FINE = ["小明喝茶。", "小红看书。", "老师来了。", "小明不说话。", "小红看他。"]


def report(lines):
    return VocabularyValidator(KNOWN, (), NAMES).check_sentences(lines)


def test_a_scene_about_an_unnamed_thing_is_sent_back():
    problems = find_repetition(report(BORING))
    assert set(problems) == {3, 4, 5, 6} and "name the thing" in problems[3]
    assert find_repetition(report(FINE)) == {}


def test_choices_do_not_say_what_happens_next():
    scene = Scene(sentences=[], choices=["一。小红说话。（老师也会看她。）", "回家(不好)"])
    assert scene.choices == ["小红说话。", "回家"]


def test_rewrites_are_told_which_clues_to_keep():
    scene = Scene(sentences=["他的手很红。"], choices=[])
    brief = Brief("p", KNOWN, clues=("red hands",))
    assert "red hands" in rewrite_prompt(brief, scene, {0: "x"})
    assert "Never swap" not in rewrite_prompt(Brief("p", KNOWN), scene, {0: "x"})
    assert "红" in redraft_prompt(brief, scene, ["红"])


class Writer:
    choices = ["回家。", "学习。"]

    def __init__(self, *scenes):
        self.scenes, self.calls = list(scenes), []

    def _next(self, name):
        self.calls.append(name)
        return Scene(sentences=self.scenes.pop(0), choices=self.choices), Usage()

    def write(self, brief):
        return self._next("write")

    def redraft(self, brief, scene, unknown):
        return self._next("redraft")

    def rewrite(self, brief, scene, problems):
        self.calls.append("rewrite")
        return dict.fromkeys(problems, "小明喝茶。"), Usage()


def test_a_draft_far_above_the_level_is_written_again():
    far = ["经济环境政策很重要。"]
    brief = Brief("p", KNOWN, names=NAMES)
    writer = Writer(far, FINE)
    result = create_scene(writer, brief, policy=FREE_STORY)
    assert writer.calls == ["write", "redraft"] and result.best.report.passed
    writer = Writer(far)
    create_scene(writer, brief)
    assert "redraft" not in writer.calls


def test_repetition_is_fixed_but_never_blocks_the_story():
    brief = Brief("p", KNOWN, names=NAMES)
    writer = Writer(BORING)
    result = create_scene(writer, brief, policy=FREE_STORY)
    assert writer.calls == ["write", "rewrite"] and result.best.report.passed
    assert create_scene(Writer(BORING), brief, 0, policy=FREE_STORY).best.report.passed


def test_an_empty_scene_is_asked_for_again():
    brief = Brief("p", KNOWN, names=NAMES)
    writer = Writer([], FINE)
    assert create_scene(writer, brief).best.scene.sentences == FINE
    assert writer.calls == ["write", "write"]
    with pytest.raises(LLMError):
        create_scene(Writer([], []), brief)


def test_one_bad_fix_does_not_throw_away_the_good_ones():
    class Critic:
        def review(self, brief, scene):
            return {0: "x", 1: "y"}, Usage()

    class Mixed(Writer):
        def rewrite(self, brief, scene, problems):
            return {0: "小明喝水。", 1: "经济很好。"}, Usage()

    brief = Brief("p", KNOWN, names=NAMES)
    result = create_scene(Mixed(FINE), brief, 1, critic=Critic(), policy=FREE_STORY)
    assert result.best.scene.sentences == ["小明喝水。", *FINE[1:]]


def test_a_cut_off_redraft_is_tried_again():
    class CutOff(Writer):
        def redraft(self, brief, scene, unknown):
            if "redraft" not in self.calls:
                self.calls.append("redraft")
                raise LLMError("length")
            return super().redraft(brief, scene, unknown)

    writer = CutOff(["经济环境政策很重要。"], FINE)
    result = create_scene(writer, Brief("p", KNOWN, names=NAMES), policy=FREE_STORY)
    assert writer.calls == ["write", "redraft", "redraft"]
    assert result.best.scene.sentences == FINE and result.error is None


def test_a_redraft_with_fewer_lines_can_be_shown():
    brief = Brief("p", KNOWN, names=NAMES)
    result = create_scene(Writer(["经济环境政策。"] * 9, FINE), brief, policy=FREE_STORY)
    trace = build_chapter(result, brief, "m")["trace"]
    assert [a["changes"] for a in trace["attempts"]] == [[], []]


def test_a_planned_scene_needs_choices():
    writer = Writer(FINE, FINE)
    writer.choices = []
    with pytest.raises(LLMError):
        create_scene(writer, Brief("p", KNOWN, names=NAMES), policy=FREE_STORY)


def test_by_default_nobody_checks_repetition():
    writer = Writer(BORING)
    create_scene(writer, Brief("p", KNOWN, names=NAMES))
    assert writer.calls == ["write"]


def test_the_critic_gets_its_turn_when_other_fixes_used_every_rewrite():
    class Stubborn(Writer):
        def rewrite(self, brief, scene, problems):
            self.calls.append(problems)
            fixed = {0: "小明喝茶。"} if problems == {0: "odd"} else {}
            return fixed, Usage()

    class Critic:
        def review(self, brief, scene):
            return {0: "odd"}, Usage()

    writer = Stubborn(BORING)
    brief = Brief("p", KNOWN, names=NAMES)
    result = create_scene(writer, brief, 3, critic=Critic(), policy=FREE_STORY)
    assert result.review and writer.calls[-1] == {0: "odd"}
    assert len(writer.calls) == 5  # the draft, three for repetition, one for the plot
    assert result.best.scene.sentences[0] == "小明喝茶。"


def test_a_story_about_a_cat_may_say_cat():
    lines = ["猫来了。", "小红看猫。", "猫喝水。", "小明不喜欢猫。", "猫看他。", "猫在家里。"]
    assert find_repetition(report(lines)) == {}
