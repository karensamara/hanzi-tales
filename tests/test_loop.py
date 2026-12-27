from hanzi_tales.llm import LLMError, Usage
from hanzi_tales.loop import create_scene
from hanzi_tales.vocab import words_at
from hanzi_tales.writer import Brief, Scene, rewrite_prompt, system_prompt

BRIEF = Brief("tea", words_at("newest-1"), new=("咖啡",), names=("小明",))


class FakeWriter:
    """Replays scripted answers, so tests need no network and cost nothing."""

    def __init__(self, scene, *rewrites):
        self.scene, self.rewrites, self.problems = scene, list(rewrites), []

    def write(self, brief):
        return self.scene, Usage(10, 1)

    def rewrite(self, brief, scene, problems):
        self.problems.append(problems)
        if not self.rewrites:
            raise LLMError("down")
        return self.rewrites.pop(0), Usage(10, 1)


def scene(*sentences, choices=("喝茶。", "回家。")):
    return Scene(sentences=list(sentences), choices=list(choices))


def test_good_draft_needs_no_rewrite():
    result = create_scene(FakeWriter(scene("小明喝茶。")), BRIEF)
    assert len(result.attempts) == 1 and result.best.report.passed


def test_only_the_broken_line_is_replaced():
    writer = FakeWriter(
        scene("小明喝茶。", "经济很好。"), {0: "我是学生。", 1: "茶很好。"}
    )
    result = create_scene(writer, BRIEF)
    assert writer.problems == [{1: "unknown words 经济"}]
    assert result.best.scene.sentences == ["小明喝茶。", "茶很好。"]
    assert result.best.report.passed
    assert result.usage == Usage(20, 2)


def test_choices_are_checked_too():
    writer = FakeWriter(scene("小明喝茶。", choices=("学经济。", "回家。")), {1: "学习。"})
    result = create_scene(writer, BRIEF)
    assert result.best.scene.choices == ["学习。", "回家。"]


def test_gives_up_and_keeps_the_best_attempt():
    writer = FakeWriter(
        scene("经济政治。"), {0: "经济很好。"}, {0: "经济政治。"}, {0: "经济政治。"}
    )
    result = create_scene(writer, BRIEF, max_rewrites=3)
    assert len(result.attempts) == 4
    assert not result.best.report.passed
    assert result.best.scene.sentences == ["经济很好。"]


def test_repeated_new_word_is_trimmed_but_first_use_stays():
    writer = FakeWriter(scene("小明喝咖啡。", "咖啡很好。"), {1: "茶很好。"})
    create_scene(writer, BRIEF, max_rewrites=1, max_new_density=0.15)
    assert list(writer.problems[0]) == [1]
    assert "avoid 咖啡" in writer.problems[0][1]


def test_stops_when_there_is_nothing_to_rewrite():
    result = create_scene(FakeWriter(scene("小明喝咖啡。")), BRIEF, max_new_density=0.01)
    assert len(result.attempts) == 1 and not result.best.report.passed


def test_failed_rewrite_keeps_the_draft():
    result = create_scene(FakeWriter(scene("经济很好。")), BRIEF)
    assert len(result.attempts) == 1 and result.error == "down"


class FakeCritic:
    def __init__(self, issues):
        self.issues, self.calls = issues, 0

    def review(self, brief, scene):
        self.calls += 1
        if self.issues is None:
            raise LLMError("critic down")
        return self.issues, Usage(5, 1)


def test_critic_reads_only_scenes_with_good_vocabulary():
    writer = FakeWriter(scene("经济很好。"), {0: "茶很好。"}, {0: "小明喝茶。"})
    critic = FakeCritic({0: "why tea?"})
    result = create_scene(writer, BRIEF, critic=critic)
    assert writer.problems == [{0: "unknown words 经济"}, {0: "why tea?"}]
    assert result.review.attempt == 1 and critic.calls == 1
    assert result.best.scene.sentences == ["小明喝茶。"]
    assert result.usage == Usage(35, 4)


def test_plot_fix_that_breaks_vocabulary_is_not_used():
    writer = FakeWriter(scene("小明喝茶。"), {0: "经济很好。"})
    result = create_scene(writer, BRIEF, critic=FakeCritic({0: "odd"}))
    assert result.best.scene.sentences == ["小明喝茶。"]


def test_scene_survives_a_failed_critic():
    result = create_scene(FakeWriter(scene("小明喝茶。")), BRIEF, critic=FakeCritic(None))
    assert result.best.report.passed and result.error == "critic down"


def test_prompts_carry_the_constraints():
    assert "学生" in system_prompt(BRIEF)
    assert "学生" not in system_prompt(BRIEF, show_words=False)
    prompt = rewrite_prompt(BRIEF, scene("经济很好。"), {0: "unknown words 经济"})
    assert "0. 经济很好。" in prompt and "0: unknown words 经济" in prompt
