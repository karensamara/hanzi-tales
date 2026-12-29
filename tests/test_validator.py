import pytest

from hanzi_tales.validator import Kind, VocabularyValidator
from hanzi_tales.vocab import lexicon, transparent_words, words_at

HSK1 = words_at("newest-1")


def check(text, known=HSK1, **kwargs):
    return VocabularyValidator(known, **kwargs).check(text)


def test_word_lists():
    assert len(words_at("old-1")) == 150
    assert len(HSK1) == 294
    assert transparent_words() <= lexicon().keys() | {"这个", "那个"}
    with pytest.raises(ValueError):
        words_at("nope")


@pytest.mark.parametrize(
    "text",
    ["我是学生。", "这个苹果是我的。", "他有三个苹果。", "我们在学校里看书。", "我没有钱。"],
)
def test_simple_sentences_pass(text):
    report = check(text)
    assert report.passed, report.leaks


def test_leak_is_reported_with_its_sentence():
    report = check("我是学生。经济很好。")
    assert not report.passed
    assert report.leaks_by_sentence() == {"经济很好。": ["经济"]}


def test_familiar_characters_do_not_make_a_known_word():
    known = {"我", "买", "小", "心", "很", "马", "上"}
    assert check("我很小心", known=known).leaks == {"小心": 1}
    assert check("我马上买", known=known).leaks == {"马上": 1}


def test_glued_token_reports_only_the_unknown_part():
    known = words_at("old-1") - {"块"}
    assert check("二十五块", known=known).leaks == {"块": 1}


def test_new_words_are_allowed_but_limited():
    text = "我喝咖啡。"
    assert check(text).leaks == {"咖啡": 1}
    dense = check(text, new=["咖啡"])
    assert not dense.leaks and dense.new_words == {"咖啡": 1}
    assert dense.new_density == pytest.approx(1 / 3)
    assert not dense.passed
    assert check(text, new=["咖啡"], max_new_density=0.4).passed


def test_names_are_allowed_and_not_counted():
    report = check("李小龙喝咖啡。", names=["李小龙", "小龙"], new=["咖啡"])
    assert [t.text for t in report.tokens if t.kind is Kind.NAME] == ["李小龙"]
    assert report.new_density == pytest.approx(1 / 2)


def test_word_outside_any_dictionary_can_be_taught():
    assert check("我吃呱唧果。", new=["呱唧果"]).new_words == {"呱唧果": 1}
    assert "呱唧果" not in check("我吃呱唧果。").new_words


def test_punctuation_and_digits_are_ignored_but_english_leaks():
    assert check("我有3个苹果！").passed
    assert check("我很happy。").leaks == {"happy": 1}


@pytest.mark.parametrize("text", ["", "……！", "123"])
def test_text_without_words_never_passes(text):
    assert not check(text).passed


def test_cannot_see_is_known_with_see_but_gone_is_not():
    known = {"我", "看", "看见", "你", "东西", "了"}
    report = VocabularyValidator(known).check_sentences(["我看不见你。", "看得见。", "东西不见了。"])
    assert list(report.leaks) == ["不见"]
    assert not VocabularyValidator({"我", "看", "你"}).check_sentences(["我看不见你。"]).passed
