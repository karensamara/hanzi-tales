"""Old Chinese jokes, retold in words the learner knows.

The joke comes from a book and never from the model, which only retells it.
"""

import argparse
import json
from functools import cache
from importlib.resources import files

from dotenv import find_dotenv, load_dotenv
from pydantic import BaseModel

from .chapter import build_chapter
from .levels import LEVELS
from .llm import DEFAULT_MODEL, LLM, Usage
from .loop import Attempt, Result, create_scene
from .validator import VocabularyValidator
from .writer import Brief, Scene, SceneWriter


class Origin(BaseModel):
    work: str
    date: str
    url: str
    translation: str  # of the original text, for the reader


class Joke(BaseModel):
    id: str
    title: str
    name: str  # in Portuguese
    cover: str  # who and where, for the drawing
    origin: Origin
    original: str
    beats: list[str]
    punchline: str
    words: list[str]
    # The retelling the reader gets, checked by hand. Empty until there is one.
    lines: list[str] = []
    translation: list[str] = []
    people: int = 1  # who need a name, so that nobody is "this man" or "that man"


NAMES = ("小明", "小红")
MAX_NEW_DENSITY = 0.3  # a joke is short and repeats the words it is about


@cache
def jokes() -> dict[str, Joke]:
    text = files(__package__).joinpath("data/jokes.json").read_text("utf-8")
    return {j["id"]: Joke(**j) for j in json.loads(text)}


def joke_brief(joke: Joke, known: frozenset[str], level: int = 1) -> Brief:
    beats = "\n".join(f"- {b}" for b in joke.beats)
    return Brief(
        premise=f"An old Chinese joke:\n{joke.original}",
        known=known,
        new=tuple(w for w in joke.words if w not in known),
        plan=f"{beats}\n- Last line, the punchline: {joke.punchline}",
        names=NAMES[: joke.people],
        clues=(*joke.beats, joke.punchline),
        level=level,
    )


def joke_prompt(brief: Brief) -> str:
    return (
        "Retell this joke the way a friend tells it out loud, in modern spoken "
        f"Chinese.\n\n{brief.premise}\n\nTell exactly this, in this order:\n{brief.plan}\n\n"
        f"Names: {' '.join(brief.names)}\n"
        f"New words you may use: {' '.join(brief.new)}\n\n"
        "Write 7 to 12 short lines, mostly people talking. The reader must understand "
        "who speaks and why. Stop right after the punchline: never explain it or add "
        "a moral. Leave choices empty."
    )


class JokeWriter(SceneWriter):
    def write(self, brief: Brief) -> tuple[Scene, Usage]:
        scene, usage = self.llm.ask(self._system(brief), joke_prompt(brief), Scene)
        return Scene(sentences=scene.sentences, choices=[]), usage


def ready_chapter(joke: Joke) -> dict:
    """The finished retelling, checked like any scene but never rewritten."""
    brief = joke_brief(joke, LEVELS[1].known)
    scene = Scene(sentences=joke.lines, choices=[])
    validator = VocabularyValidator(brief.known, brief.new, brief.names, MAX_NEW_DENSITY)
    attempt = Attempt(scene, validator.check_sentences(scene.lines), Usage(), 0.0)
    return build_chapter(Result((attempt,)), brief, "deepseek, edited by hand")


def main() -> int:
    """Prints a new retelling, to be read and edited before it goes into jokes.json."""
    parser = argparse.ArgumentParser(description="Retell a joke. Calls the paid API.")
    parser.add_argument("joke", help="an id from data/jokes.json")
    joke = jokes().get(parser.parse_args().joke)
    if joke is None:
        parser.error(f"unknown joke, pick one of: {', '.join(jokes())}")
    load_dotenv(find_dotenv(usecwd=True))
    result = create_scene(
        JokeWriter(LLM(DEFAULT_MODEL)),
        joke_brief(joke, LEVELS[1].known),
        max_new_density=MAX_NEW_DENSITY,
    )
    print("\n".join(result.best.scene.sentences))
    print(f"passed: {result.best.report.passed}, cost: ${result.usage.cost:.5f}")
    return 0 if result.best.report.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
