from fastapi.testclient import TestClient

from hanzi_tales.jokes import JokeWriter, joke_brief, joke_prompt, jokes
from hanzi_tales.llm import Usage
from hanzi_tales.server import create_app
from hanzi_tales.store import Store
from hanzi_tales.vocab import lexicon, words_at
from hanzi_tales.writer import Scene


def test_every_joke_has_a_source_and_real_words():
    for joke in jokes().values():
        assert joke.lines and joke.origin.url and joke.origin.translation and joke.original and joke.punchline
        assert all(word in lexicon() for word in joke.words)


def test_the_joke_ends_on_its_punchline():
    class FakeLLM:
        def ask(self, system, prompt, shape):
            return Scene(sentences=["你看见我了？"], choices=["回家。"]), Usage()

    joke = jokes()["leaf"]
    brief = joke_brief(joke, words_at("newest-1"))
    assert joke.punchline in joke_prompt(brief) and "叶子" in brief.new
    scene, _ = JokeWriter(FakeLLM()).write(brief)
    assert scene.choices == []


def test_a_joke_is_finished_and_says_where_it_comes_from(tmp_path):
    store = Store(tmp_path / "t.db")
    chapter = {"sentences": [], "choices": [], "trace": {}}
    story = store.add_story("p", [], chapter, [], joke="leaf")
    api = TestClient(create_app(store, None, None))
    data = api.get(f"/api/stories/{story}").json()
    assert data["finished"] and "官大笑" in data["joke"]["original"]
    body = {"chapter": 1, "choice": 0}
    assert api.post(f"/api/stories/{story}/next", json=body).status_code == 409


def test_ready_jokes_pass_the_validator_and_open_once_without_a_model(tmp_path):
    store = Store(tmp_path / "t.db")
    api = TestClient(create_app(store, None, None))
    for joke in jokes().values():
        assert len(joke.lines) == len(joke.translation)
        story = api.post("/api/jokes", json={"joke": joke.id}).json()
        chapter = story["chapters"][0]
        assert chapter["trace"]["passed"] and story["finished"]
        url = f"/api/chapters/{chapter['id']}/translation"
        assert api.get(url).json() == joke.translation
        assert api.post("/api/jokes", json={"joke": joke.id}).json()["id"] == story["id"]
    assert api.get("/api/stories").json() == []
    assert api.post("/api/jokes", json={"joke": "x"}).status_code == 404
