"""hanzi-web: the reader, on http://localhost:8000."""

import os
import re
import sqlite3
from pathlib import Path
from typing import Literal

import openai
from dotenv import find_dotenv, load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .chapter import annotate, build_chapter, plain_lines, quiz_words
from .critic import DEFAULT_CRITIC, Critic
from .jokes import NAMES as JOKE_NAMES
from .jokes import jokes, ready_chapter
from .levels import LEVELS
from .llm import DEFAULT_MODEL, LLM, LLMError, Strict
from .loop import FREE_STORY, Policy, create_scene
from .planner import (
    CHAPTERS,
    Card,
    Plan,
    Planner,
    card_words,
    cards,
    chapter_brief,
    plan_words,
)
from .store import Store
from .validator import HAN, LATIN
from .vocab import next_new_word, words_at
from .writer import Brief, SceneWriter

MAX_REVIEW = 3
QUIZ_WORDS = 100  # more than anyone answers during one wait
NAMES = ["小明", "小红"]
WEB = Path(__file__).parents[2] / "web/dist"


# A legend repeats its own words (the horse, the well), and that is good practice.
CULTURE_NEW_DENSITY = 0.25
# So does a story about a king.
PLAN_NEW_DENSITY = 0.15


class NewStory(BaseModel):
    premise: str = Field(min_length=3, max_length=300)
    names: list[str] = Field(default=NAMES, min_length=2, max_length=2)
    level: Literal[1, 2, 3] = 1


def clean_names(names: list[str]) -> list[str]:
    """2 to 4 Chinese characters, or Latin letters such as "Ana" or "D'Ávila"."""
    names = [n.strip() for n in names]
    for name in names:
        if re.search(HAN, name):
            fine = re.fullmatch(HAN, name) and 2 <= len(name) <= 4
        else:
            fine = re.fullmatch(rf"{LATIN}(?:[ '’-]{LATIN})*", name) and len(name) <= 20
        if not fine:
            raise HTTPException(
                422, f"Nome inválido: “{name}”. Use só letras, ou 2 a 4 caracteres chineses."
            )
    if names[0] == names[1]:
        raise HTTPException(422, "Os dois personagens precisam de nomes diferentes.")
    return names


class CultureStory(BaseModel):
    card: str
    level: Literal[1, 2, 3] = 1


class JokeStory(BaseModel):
    joke: str


class Choice(BaseModel):
    chapter: int
    choice: int = Field(ge=0)


class WordInContext(BaseModel):
    word: str = Field(min_length=1, max_length=20)
    sentence: str = Field(min_length=1, max_length=300)


class ReviewMark(BaseModel):
    word: str = Field(min_length=1, max_length=20)
    on: bool


class Explanation(Strict):
    meaning: str = Field(description="Portuguese translation of the word alone, 1 to 4 words")
    explanation: str = Field(description="At most 2 short sentences, 30 words in total")


class Translation(Strict):
    lines: list[str] = Field(description="One translation per numbered line, in order")


TUTOR = """\
You are a Mandarin tutor for a Brazilian beginner. Answer in simple Brazilian \
Portuguese.

The meaning translates only the given word, never the words next to it: in 谁的, \
谁 is “quem” and 的 is the part that adds “de”.

The explanation helps the learner understand this sentence. If the word works \
together with a neighbour, show the combination and what it means. Do not use \
grammar jargon (sujeito, predicado, complemento, partícula, advérbio), do not \
describe word order, and do not correct mistakes nobody made.

Quote with curly quotes “ ” only, and end with a full stop.

Example, for 很 in 猫很小. Meaning: muito. Explanation: 很小 quer dizer que o gato \
é pequeno. O 很 costuma vir antes de uma qualidade e nem sempre tem a força de \
“muito”."""

TRANSLATOR = """\
Translate each numbered line of this beginner story from Chinese to natural \
Brazilian Portuguese. Keep the order and the number of lines, without the \
numbers. Write names in pinyin without tones (小明 = Xiaoming), \
and keep names in Latin letters as they are. The story is set in \
China: money is in yuan, never reais. Translate Chinese sayings and slang word for \
word, without explaining them: finding out what they mean is part of the story."""


def is_complete(answer: Explanation) -> bool:
    ending = answer.explanation.rstrip("”\"') \n")
    return bool(answer.meaning.strip()) and ending.endswith((".", "!", "?", "。"))


def create_app(store: Store, llm: LLM, critic_llm: LLM) -> FastAPI:
    app = FastAPI(title="HanziTales")

    @app.exception_handler(LLMError)
    @app.exception_handler(openai.OpenAIError)
    def model_failed(_, error: Exception):
        return JSONResponse({"detail": f"O modelo falhou: {error}"}, status_code=502)

    def write_chapter(
        premise: str,
        names: list[str],
        so_far: str = "",
        plan: Plan | None = None,
        card: Card | None = None,
        number: int = 1,
        level: int = 1,
    ):
        taught = store.taught(level)
        review = tuple(store.review()[:MAX_REVIEW])
        known = LEVELS[level].known | taught | set(review)
        new = plan_words(plan, number, known) if plan else ()
        max_new = PLAN_NEW_DENSITY if new else 0.05
        new = new or (next_new_word(LEVELS[level].next_list, known),)
        if card:
            max_new = CULTURE_NEW_DENSITY
            new = tuple(w for w in card_words(card, number) if w not in known)
        brief = Brief(
            premise=premise,
            known=known,
            new=new,
            review=review,
            names=tuple(names),
            story_so_far=so_far,
            plan=chapter_brief(plan, number, card) if plan else "",
            level=level,
        )
        result = create_scene(
            SceneWriter(llm),
            brief,
            max_new_density=max_new,
            critic=Critic(critic_llm),
            policy=Policy() if card else FREE_STORY,
        )
        chapter = build_chapter(result, brief, llm.model)
        new = [n["word"] for n in chapter["trace"]["new"] if n["used"]]
        return chapter, new

    def find_story(story_id: int) -> dict:
        story = store.story(story_id)
        if story is None:
            raise HTTPException(404, "História não encontrada")
        for chapter in story["chapters"]:
            for part in ("sentences", "choices"):
                chapter[part] = [annotate(line) for line in chapter[part]]
        plan, card_id = store.plan(story_id)
        joke = jokes().get(story["joke"])
        story["joke"] = joke and joke.model_dump(include={"title", "original", "origin"})
        story["finished"] = bool(joke) or (
            bool(plan) and len(story["chapters"]) >= CHAPTERS
        )
        story["culture"] = None
        if card_id:
            card = cards()[card_id]
            # The meaning is the mystery of chapter 1, so it is not sent before.
            story["culture"] = {
                "said": card.said,
                "pinyin": card.pinyin,
                "literal": card.literal,
                "revealed": card.model_dump() if len(story["chapters"]) > 1 else None,
            }
        return story

    @app.get("/api/stories")
    def list_stories():
        return store.stories()

    @app.get("/api/stories/{story_id}")
    def get_story(story_id: int):
        return find_story(story_id)

    @app.post("/api/stories")
    def start_story(body: NewStory):
        names = clean_names(body.names)
        plan, _ = Planner(llm).plan(body.premise, names, level=body.level)
        chapter, new = write_chapter(
            body.premise, names, plan=plan, level=body.level
        )
        story_id = store.add_story(
            body.premise, names, chapter, new, plan.model_dump(), level=body.level
        )
        return find_story(story_id)

    @app.get("/api/culture")
    def list_culture():
        fields = {"id", "kind", "said", "pinyin", "literal", "premise"}
        return [c.model_dump(include=fields) for c in cards().values()]

    @app.post("/api/culture")
    def start_culture_story(body: CultureStory):
        card = cards().get(body.card)
        if card is None:
            raise HTTPException(404, "Expressão não encontrada")
        plan, _ = Planner(llm).plan(card.premise, NAMES, card, body.level)
        chapter, new = write_chapter(
            card.premise, NAMES, plan=plan, card=card, level=body.level
        )
        story_id = store.add_story(
            card.premise,
            NAMES,
            chapter,
            new,
            plan.model_dump(),
            card.id,
            body.level,
        )
        return find_story(story_id)

    @app.get("/api/jokes")
    def list_jokes():
        return [j.model_dump(include={"id", "title", "name", "cover", "origin"}) for j in jokes().values()]

    @app.post("/api/jokes")
    def open_joke(body: JokeStory):
        """Already written and translated, so opening one never calls a model."""
        joke = jokes().get(body.joke)
        if joke is None:
            raise HTTPException(404, "Piada não encontrada")
        story_id = store.joke(joke.id)
        if story_id is None:
            chapter = ready_chapter(joke)
            new = [n["word"] for n in chapter["trace"]["new"] if n["used"]]
            story_id = store.add_story(
                joke.name, list(JOKE_NAMES), chapter, new, joke=joke.id
            )
            story = store.story(story_id)
            store.save_translation(story["chapters"][0]["id"], joke.translation)
        return find_story(story_id)

    @app.post("/api/stories/{story_id}/next")
    def continue_story(story_id: int, body: Choice):
        story = find_story(story_id)
        chapters = story["chapters"]
        last = chapters[-1]
        if body.chapter != last["number"]:
            raise HTTPException(409, "Este capítulo já foi continuado")
        if story["finished"]:
            raise HTTPException(409, "Esta história já terminou")
        if body.choice >= len(last["choices"]):
            raise HTTPException(422, "Escolha inválida")

        parts = []
        for c in chapters[-3:]:
            lines = plain_lines(c)
            split = len(c["sentences"])
            picked = body.choice if c is last else c["choice"]
            parts.append("\n".join(lines[:split]))
            parts.append(f"[The reader chose: {lines[split + picked]}]")
        premise = (
            f"{story['premise']} (how the story began). Continue right after the "
            "reader's last choice, without repeating what already happened."
        )
        number = last["number"] + 1
        saved, card_id = store.plan(story_id)
        card = cards()[card_id] if card_id else None
        plan = Plan(**saved) if saved else None
        chapter, new = write_chapter(
            premise,
            story["names"],
            "\n".join(parts),
            plan,
            card,
            number,
            story["level"],
        )
        try:
            store.continue_story(story_id, number, body.choice, chapter, new)
        except sqlite3.IntegrityError:
            raise HTTPException(409, "Este capítulo já foi continuado") from None
        return find_story(story_id)

    @app.get("/api/chapters/{chapter_id}/translation")
    def translate(chapter_id: int):
        chapter = store.chapter(chapter_id)
        if chapter is None:
            raise HTTPException(404, "Capítulo não encontrado")
        if chapter["translation"]:
            return chapter["translation"]
        source = plain_lines(chapter)
        numbered = "\n".join(f"{i}. {line}" for i, line in enumerate(source, 1))
        lines = llm.ask(TRANSLATOR, numbered, Translation)[0].lines
        if len(lines) != len(source):
            raise LLMError("a tradução veio com linhas faltando")
        store.save_translation(chapter_id, lines)
        return lines

    @app.post("/api/tutor")
    def explain(body: WordInContext):
        if saved := store.explanation(body.word, body.sentence):
            return Explanation.model_validate_json(saved)
        prompt = f"Sentence: {body.sentence}\nWord: {body.word}"
        answer = llm.ask(TUTOR, prompt, Explanation)[0]
        if not is_complete(answer):  # a stray quote can cut the text short
            answer = llm.ask(TUTOR, prompt, Explanation)[0]
        if not is_complete(answer):
            raise LLMError("a explicação veio cortada, tente de novo")
        store.save_explanation(body.word, body.sentence, answer.model_dump_json())
        return answer

    @app.get("/api/quiz/{level}")
    def quiz(level: int):
        if level not in LEVELS:
            raise HTTPException(404, "Nível não encontrado")
        return quiz_words(words_at(f"newest-{level}"), QUIZ_WORDS)

    @app.get("/api/review")
    def get_review():
        return store.review()

    @app.post("/api/review")
    def mark_review(body: ReviewMark):
        store.set_review(body.word, body.on)
        return store.review()

    if WEB.is_dir():
        app.mount("/", StaticFiles(directory=WEB, html=True))
    return app


def main() -> None:
    import uvicorn

    load_dotenv(find_dotenv(usecwd=True))
    store = Store(Path(os.environ.get("HANZI_DB", "hanzi.db")))
    llm = LLM(os.environ.get("HANZI_MODEL", DEFAULT_MODEL))
    critic = LLM(os.environ.get("HANZI_CRITIC", DEFAULT_CRITIC))
    # Local only: anyone who can reach this server can spend your API credits.
    uvicorn.run(create_app(store, llm, critic), host="127.0.0.1", port=int(os.environ.get("HANZI_PORT", "8000")))
