"""Do a planner and real cultural stories make people want to keep reading?

Three versions of the first two chapters of the same 10 premises:
  today     the writer gets only the premise
  planner   a planner lays out four chapters first
  culture   the planner also gets an expression and the story behind it

Each version gets the new words it would get in the app: one ordinary word per
chapter, or the expression and the words of its legend. The plot critic is off in all of them,
to isolate the planning. Pairs are judged blind, in both orders.

Usage: python evals/stories.py [--limit N] [--max-cost USD] [--judge-only]
"""

import argparse
import json
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from pydantic import Field
from run import Budget

from hanzi_tales.llm import DEFAULT_MODEL, LLM, LLMError, Strict
from hanzi_tales.loop import create_scene
from hanzi_tales.planner import Card, Planner, card_words, cards, chapter_brief, plan_words
from hanzi_tales.vocab import DEFAULT_LEVEL, next_new_word, words_at
from hanzi_tales.writer import Brief, SceneWriter

HERE = Path(__file__).parent
VERSIONS = ("today", "planner", "culture")
PAIRS = (("today", "planner"), ("planner", "culture"), ("today", "culture"))
NAMES = ["小明", "小红"]
# A legend repeats its own words (the horse, the well), and that is good practice.
LIMITS = {"today": 0.05, "planner": 0.15, "culture": 0.25}


class Preference(Strict):
    reason: str = Field(description="One sentence")
    keep_reading: Literal["A", "B", "same"]


class Fidelity(Strict):
    wrong_or_invented: list[str] = Field(
        description="Statements that contradict the facts or add new plot to the legend"
    )
    facts_told: int = Field(description="How many of the numbered facts are told")


PREFER = """\
You compare the first two chapters of two interactive stories written in very \
simple Chinese for adult beginners. Which one would make the reader more eager to \
open chapter 3? Judge tension, curiosity, characters and whether events make \
sense. Simple language is intended, and length does not matter. Answer "same" if \
neither is clearly better."""

CHECK = """\
You check whether a simplified Chinese retelling is faithful to a list of facts. \
Simplified wording and small dialogue are fine. The frame story around the \
retelling is fiction: ignore it."""


def retrying(llm: LLM) -> LLM:
    """Ask once more when an answer comes back empty or cut off."""
    ask = llm.ask

    def twice(*args):
        try:
            return ask(*args)
        except LLMError as e:
            if "budget" in str(e):
                raise
            return ask(*args)

    llm.ask = twice
    return llm


def write_story(card: Card, version: str, llm: LLM) -> dict:
    culture = card if version == "culture" else None
    plan, cost = None, 0.0
    if version != "today":
        plan, usage = Planner(llm).plan(card.premise, NAMES, culture)
        cost += usage.cost
    chapters, so_far, passed, taught = [], [], [], set()
    for number in (1, 2):
        if culture:
            new = tuple(w for w in card_words(card, number) if w not in taught)
        else:
            known = words_at(DEFAULT_LEVEL) | taught
            new = plan_words(plan, number, known) if plan else ()
            new = new or (next_new_word("newest-2", words_at(DEFAULT_LEVEL) | taught),)
        taught.update(new)
        brief = Brief(
            premise=card.premise,
            known=words_at(DEFAULT_LEVEL) | (taught - set(new)),
            new=new,
            names=tuple(NAMES),
            story_so_far="\n".join(so_far),
            plan=chapter_brief(plan, number, culture) if plan else "",
        )
        result = create_scene(SceneWriter(llm), brief, max_new_density=LIMITS[version])
        scene = result.best.scene
        cost += result.usage.cost
        passed.append(result.best.report.passed)
        chapters.append(scene.model_dump())
        choice = scene.choices[0] if scene.choices else ""
        so_far += [*scene.sentences, f"[The reader chose: {choice}]"]
    return {
        "plan": plan.model_dump() if plan else None,
        "chapters": chapters,
        "passed": passed,
        "cost": cost,
    }


def as_text(story: dict) -> str:
    parts = []
    for i, c in enumerate(story["chapters"], 1):
        choices = " / ".join(c["choices"])
        parts.append(f"Chapter {i}\n" + "\n".join(c["sentences"]) + f"\n[{choices}]")
    return "\n\n".join(parts)


def prefer(llm: LLM, stories: dict, first: str, second: str) -> str:
    """The winner's name, only if it is picked in both orders."""
    picks = []
    for a, b in ((first, second), (second, first)):
        prompt = f"Story A\n{as_text(stories[a])}\n\n\nStory B\n{as_text(stories[b])}"
        answer = llm.ask(PREFER, prompt, Preference)[0].keep_reading
        picks.append({"A": a, "B": b, "same": "same"}[answer])
    return picks[0] if picks[0] == picks[1] else "same"


def check_facts(llm: LLM, card: Card, story: dict) -> dict:
    facts = "\n".join(f"{i}. {b}" for i, b in enumerate(card.beats, 1))
    prompt = f"Facts:\n{facts}\n\nText:\n" + "\n".join(story["chapters"][1]["sentences"])
    return llm.ask(CHECK, prompt, Fidelity)[0].model_dump()


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--limit", type=int)
    p.add_argument("--max-cost", type=float, default=0.20)
    p.add_argument("--judge", default="openai/gpt-6-luna")
    p.add_argument("--judge-only", action="store_true", help="grade today's saved run")
    args = p.parse_args()
    load_dotenv(HERE.parent / ".env")
    budget = Budget(args.max_cost)
    out = HERE / "results" / f"{date.today()}-stories.json"
    deck = list(cards().values())[: args.limit]

    def save(run: dict) -> None:
        out.write_text(json.dumps(run, ensure_ascii=False, indent=1), encoding="utf-8")

    run = {"model": DEFAULT_MODEL, "judge": args.judge, "stories": {}}
    if out.exists():  # finish an interrupted run instead of paying for it twice
        run = json.loads(out.read_text(encoding="utf-8"))
    if not args.judge_only:
        llm = retrying(budget.wrap(LLM(DEFAULT_MODEL)))
        with ThreadPoolExecutor(30) as pool:
            jobs = {
                pool.submit(write_story, card, version, llm): (card.id, version)
                for card in deck
                for version in VERSIONS
                if version not in run["stories"].get(card.id, {})
            }
            for job in as_completed(jobs):
                card_id, version = jobs[job]
                try:
                    story = job.result()
                except Exception as e:
                    print(f"failed: {card_id} {version}: {e}", flush=True)
                    continue
                run["stories"].setdefault(card_id, {})[version] = story
                save(run)
        print(f"written, spent ${budget.spent:.4f}", flush=True)
    missing = [c.id for c in deck if len(run["stories"].get(c.id, {})) < len(VERSIONS)]
    if missing:
        raise SystemExit(f"incomplete, run again: {missing}")

    judge = retrying(budget.wrap(LLM(args.judge), per_minute=18))
    with ThreadPoolExecutor(8) as pool:
        votes = {
            (card.id, pair): pool.submit(prefer, judge, run["stories"][card.id], *pair)
            for card in deck
            for pair in PAIRS
        }
        facts = {
            card.id: pool.submit(
                check_facts, judge, card, run["stories"][card.id]["culture"]
            )
            for card in deck
        }
    run["votes"] = {f"{i}: {' vs '.join(q)}": v.result() for (i, q), v in votes.items()}
    run["facts"] = {i: f.result() for i, f in facts.items()}
    run["cost"] = budget.spent
    save(run)

    for pair in PAIRS:
        count = Counter(votes[card.id, pair].result() for card in deck)
        print(f"{' vs '.join(pair):20} {dict(count)}")
    for version in VERSIONS:
        done = [run["stories"][card.id][version] for card in deck]
        ok = sum(sum(s["passed"]) for s in done)
        cost = sum(s["cost"] for s in done) / len(done)
        print(f"{version:8} chapters passing: {ok}/{2 * len(done)}  ${cost:.4f} per story")
    for card in deck:
        f = run["facts"][card.id]
        print(f"{card.said}: {f['facts_told']}/{len(card.beats)} {f['wrong_or_invented']}")
    print(f"cost of this run: ${budget.spent:.4f}\nsaved: {out}")


if __name__ == "__main__":
    main()
