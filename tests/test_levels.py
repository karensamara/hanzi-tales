import sqlite3

import pytest

from hanzi_tales.levels import LEVELS
from hanzi_tales.planner import Plan
from hanzi_tales.store import Store
from hanzi_tales.vocab import next_new_word, words_at
from hanzi_tales.writer import Brief, Scene, write_prompt
from test_server import api, llm  # noqa: F401  (fixtures)


def test_levels_build_on_each_other():
    one, two, three = (LEVELS[n].known for n in (1, 2, 3))
    assert one < two < three and one == words_at("newest-1")
    for level in LEVELS.values():
        word = next_new_word(level.next_list, level.known)
        assert word not in level.known and word in words_at(level.next_list)


def test_each_level_asks_for_its_own_style():
    prompts = [write_prompt(Brief("tea", LEVELS[n].known, level=n)) for n in LEVELS]
    assert "10 to 14 short sentences" in prompts[0] and "textbook" in prompts[2]
    assert len(set(prompts)) == 3


def test_story_keeps_its_level(api, llm):  # noqa: F811
    story = api.post("/api/stories", json={"premise": "um chá", "level": 3}).json()
    assert story["level"] == 3 and api.get("/api/stories").json()[0]["level"] == 3
    # 经济 is a leak at HSK 1 and 3; the word list grows with the level.
    system, prompt = [p[1:] for p in llm.prompts if p[0] is Scene][-1]
    assert "HSK 3" in system and len(system.split()) > len(LEVELS[3].known)
    assert "about 1000" in next(p[1] for p in llm.prompts if p[0] is Plan)
    api.post(f"/api/stories/{story['id']}/next", json={"chapter": 1, "choice": 0})
    assert "14 to 18" in [p[2] for p in llm.prompts if p[0] is Scene][-1]
    assert "14 to 18" in prompt
    card = api.post("/api/culture", json={"card": "saiweng", "level": 2}).json()
    assert card["level"] == 2


@pytest.mark.parametrize("level", [0, 4, "x"])
def test_unknown_level_is_refused(api, llm, level):  # noqa: F811
    body = {"premise": "um chá", "level": level}
    assert api.post("/api/stories", json=body).status_code == 422
    assert llm.prompts == []


def test_words_from_a_harder_story_stay_out_of_easier_ones(tmp_path):
    store = Store(tmp_path / "t.db")
    store.add_story("p", ["a", "b"], {}, ["经济"], level=3)
    assert store.taught(1) == set() and store.taught(3) == {"经济"}
    store.add_story("p", ["a", "b"], {}, ["经济"], level=1)
    store.add_story("p", ["a", "b"], {}, ["经济"], level=2)
    assert store.taught(1) == {"经济"}


def test_older_databases_become_hsk_1(tmp_path):
    path = tmp_path / "old.db"
    with sqlite3.connect(path) as db:
        db.executescript(
            "CREATE TABLE stories (id INTEGER PRIMARY KEY, premise TEXT NOT NULL,"
            " names TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);"
            "CREATE TABLE taught (word TEXT PRIMARY KEY);"
            "INSERT INTO stories (premise, names) VALUES ('p', '[]');"
            "INSERT INTO taught VALUES ('让');"
        )
    db.close()
    for _ in range(2):  # opening it again must be harmless
        store = Store(path)
    assert store.story(1)["level"] == 1 and store.taught(1) == {"让"}


def test_quiz_has_many_words_of_the_level(api, llm):  # noqa: F811
    for level in LEVELS:
        words = api.get(f"/api/quiz/{level}").json()
        assert len({w["text"] for w in words}) == 100 and all(w["pinyin"] for w in words)
        assert {w["text"] for w in words} <= words_at(f"newest-{level}")
    assert api.get("/api/quiz/9").status_code == 404 and llm.prompts == []
