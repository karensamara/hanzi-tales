import pytest
from fastapi.testclient import TestClient

from hanzi_tales.chapter import annotate, readings, segments
from hanzi_tales.critic import Review
from hanzi_tales.llm import Usage
from hanzi_tales.planner import Plan
from hanzi_tales.server import Explanation, Translation, create_app
from hanzi_tales.store import Store
from hanzi_tales.validator import VocabularyValidator
from hanzi_tales.writer import Rewrites, Scene


class FakeLLM:
    model = "fake"

    def __init__(self):
        self.prompts = []

    def ask(self, system, prompt, shape):
        self.prompts.append((shape, system, prompt))
        answers = {
            Scene: {"sentences": ["小明喝茶。", "经济很好。"], "choices": ["一、回家。", "学习。"]},
            Rewrites: {"rewrites": [{"line": 1, "text": "“茶很好！”"}]},
            Review: {"issues": [{"line": 99, "problem": "no such line"}]},
            Plan: {
                "want": "w",
                "secret": "SECRET",
                "chapters": [{"events": "e", "hook": "h", "words": ["国王", "茶", "不存在"]}] * 4,
            },
            Explanation: {"meaning": "chá", "explanation": "É a bebida."},
            Translation: {"lines": ["a", "b", "c", "d"]},
        }
        return shape.model_validate(answers[shape]), Usage(1, 1, 0.001)

    def count(self, shape):
        return sum(p[0] is shape for p in self.prompts)


@pytest.fixture
def llm():
    return FakeLLM()


@pytest.fixture
def api(tmp_path, llm):
    return TestClient(create_app(Store(tmp_path / "t.db"), llm, llm))


def start(api):
    response = api.post("/api/stories", json={"premise": "um chá"})
    assert response.status_code == 200, response.text
    return response.json()


def test_chapter_has_readable_segments_and_trace(api):
    chapter = start(api)["chapters"][0]
    first, second = chapter["sentences"]
    assert [s["text"] for s in first] == ["小明", "喝", "茶", "。"]
    assert first[0]["pinyin"] == "Xiǎomíng" and first[1]["pinyin"] == "hē"
    assert "".join(s["text"] for s in second) == "“茶很好！”"
    assert chapter["choices"][0][0]["text"] == "回"
    assert chapter["trace"]["critic"]["issues"] == []
    # One line in two is unknown, so the draft is written again before any fix.
    draft, redraft, rewrite = chapter["trace"]["attempts"]
    assert redraft["changes"] == []
    assert draft["leaks"] == ["经济"] and draft["changes"] == []
    assert rewrite["changes"] == [{"before": "经济很好。", "after": "“茶很好！”"}]


def test_choice_continues_the_story_once(api, llm):
    story = start(api)
    url = f"/api/stories/{story['id']}/next"
    body = {"chapter": 1, "choice": 1}
    after = api.post(url, json=body).json()
    assert [c["number"] for c in after["chapters"]] == [1, 2]
    assert after["chapters"][0]["choice"] == 1
    scene_prompts = [p[2] for p in llm.prompts if p[0] is Scene]
    assert "The reader chose: 学习。" in scene_prompts[-1]
    assert api.post(url, json=body).status_code == 409
    assert api.post(url, json={"chapter": 2, "choice": 9}).status_code == 422


def test_review_words_reach_the_next_scene(api, llm):
    assert api.post("/api/review", json={"word": "苹果", "on": True}).json() == ["苹果"]
    chapter = start(api)["chapters"][0]
    assert chapter["trace"]["review"] == [{"word": "苹果", "used": False}]
    assert "Words to review: 苹果" in next(p[2] for p in llm.prompts if p[0] is Scene)
    assert api.post("/api/review", json={"word": "苹果", "on": False}).json() == []


def test_translation_and_tutor_are_paid_for_once(api, llm):
    chapter_id = start(api)["chapters"][0]["id"]
    for _ in range(2):
        lines = api.get(f"/api/chapters/{chapter_id}/translation").json()
        assert lines == ["a", "b", "c", "d"]
        body = {"word": "茶", "sentence": "小明喝茶。"}
        assert api.post("/api/tutor", json=body).json()["meaning"] == "chá"
    assert llm.count(Translation) == 1 and llm.count(Explanation) == 1


def test_culture_story_keeps_its_secret_then_ends(api, llm):
    assert len(api.get("/api/culture").json()) == 10
    response = api.post("/api/culture", json={"card": "saiweng"})
    story = response.json()
    assert story["culture"]["said"] == "塞翁失马"
    assert story["culture"]["revealed"] is None and "SECRET" not in response.text
    url = f"/api/stories/{story['id']}/next"
    for number in (1, 2, 3):
        assert not story["finished"]
        story = api.post(url, json={"chapter": number, "choice": 0}).json()
        assert story["culture"]["revealed"]["origin"]["work"].startswith("Huainanzi")
    assert story["finished"]
    assert api.post(url, json={"chapter": 4, "choice": 0}).status_code == 409
    assert api.post("/api/culture", json={"card": "nope"}).status_code == 404


def test_free_story_is_planned_with_the_readers_names(api, llm):
    body = {"premise": "um livro", "names": [" Beatriz ", "João Pedro"]}
    response = api.post("/api/stories", json=body)
    story = response.json()
    assert story["names"] == ["Beatriz", "João Pedro"]
    assert "SECRET" not in response.text and story["culture"] is None
    assert "Beatriz" in next(p[2] for p in llm.prompts if p[0] is Plan)
    # 茶 is known already and 不存在 is in no dictionary.
    assert [n["word"] for n in story["chapters"][0]["trace"]["new"]] == ["国王"]
    assert "This chapter (1 of 4)" in next(p[2] for p in llm.prompts if p[0] is Scene)
    url = f"/api/stories/{story['id']}/next"
    for number in (1, 2, 3):
        story = api.post(url, json={"chapter": number, "choice": 0}).json()
    assert story["finished"]


@pytest.mark.parametrize("names", [["Ana", "Ana"], ["明", "Ana"], ["", "Ana"], ["Ana3", "B"]])
def test_unusable_names_are_refused_before_paying(api, llm, names):
    response = api.post("/api/stories", json={"premise": "um chá", "names": names})
    assert response.status_code == 422 and isinstance(response.json()["detail"], str)
    assert llm.prompts == []


def test_latin_names_are_names_and_need_no_pinyin():
    check = VocabularyValidator(["喝", "茶"], names=["João Pedro"])
    line = "João Pedro喝茶。"
    report = check.check_sentences([line])
    assert not report.leaks
    first = annotate(segments(line, list(report.tokens)))[0]
    assert first["text"] == "João Pedro" and first["pinyin"] == ""


def test_missing_story_is_404(api):
    assert api.get("/api/stories/9").status_code == 404


def test_cut_off_explanation_is_never_saved(api, llm, monkeypatch):
    body = {"word": "茶", "sentence": "小明喝茶。"}
    cut = Explanation(meaning="chá", explanation="茶 quer dizer ")
    with monkeypatch.context() as m:
        m.setattr(llm, "ask", lambda *_: (cut, Usage()))
        assert api.post("/api/tutor", json=body).status_code == 502
    assert api.post("/api/tutor", json=body).json()["explanation"] == "É a bebida."


def pinyin(*words):
    return [reading for reading, _ in readings(list(words))]


def test_pinyin_stays_aligned_with_words():
    assert pinyin("我们", "happy", "喝", "茶") == ["wǒmen", "happy", "hē", "chá"]


def test_pinyin_is_what_learners_are_taught():
    assert pinyin("谁", "朋友", "妈妈", "谢谢") == ["shéi", "péngyou", "māma", "xièxie"]
    assert pinyin("女儿", "一点儿", "便宜") == ["nǚ'ér", "yīdiǎnr", "piányi"]
    assert pinyin("东西", "多少") == ["dōngxi", "duōshao"]
    assert pinyin("这", "只", "猫")[1] == "zhī" and pinyin("我", "只", "有")[1] == "zhǐ"
    assert pinyin("都", "还", "说", "要") == ["dōu", "hái", "shuō", "yào"]


def test_expression_uses_the_pinyin_of_its_card():
    assert pinyin("塞翁失马") == ["sài wēng shī mǎ"]


def test_meanings_match_the_reading():
    [(reading, meanings)] = readings(["几"])
    assert reading == "jǐ" and "how many" in " ".join(meanings)
