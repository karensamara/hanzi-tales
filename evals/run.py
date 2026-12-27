"""Measure what each part of the system adds. Calls a paid API.

Four versions of the same 20 scenes:
  prompt only   the model is told "HSK 1" and nothing else
  + word list   the learner's words are in the prompt
  + loop        same draft as "+ word list", then validated and rewritten
  + critic      same scene as "+ loop", then checked for plot holes

Sharing drafts makes the last three directly comparable. Scenes changed by the
critic are also compared blind, before against after, in both orders.

Usage: python evals/run.py [--limit N] [--max-cost USD]
"""

import argparse
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
from statistics import mean
from typing import Literal

import openai
from dotenv import load_dotenv
from pydantic import Field

from hanzi_tales.critic import DEFAULT_CRITIC, Critic
from hanzi_tales.llm import DEFAULT_MODEL, LLM, LLMError, Strict, Usage
from hanzi_tales.loop import Attempt, create_scene
from hanzi_tales.vocab import DEFAULT_LEVEL, words_at
from hanzi_tales.writer import Brief, Scene, SceneWriter

HERE = Path(__file__).parent
VERSIONS = ("prompt only", "+ word list", "+ loop", "+ critic")
Score = Literal[1, 2, 3, 4, 5]


class Judgement(Strict):
    reason: str = Field(description="One or two sentences naming the worst problem")
    naturalness: Score = Field(description="Would a native speaker write this?")
    coherence: Score = Field(description="Do events follow from each other?")


class Comparison(Strict):
    reason: str = Field(description="One sentence")
    better: Literal["A", "B", "same"]


COMPARE_SYSTEM = """\
You compare two versions of a short Chinese scene for beginner readers. Decide \
which one makes more sense as a story: events follow from each other, nobody \
asks about what is already obvious, and the choices fit the ending. Simple \
language is intended. Answer "same" if neither is clearly better."""


JUDGE_SYSTEM = """\
You are a strict native Chinese editor grading short scenes for beginner readers.

Very simple vocabulary and short sentences are intended: never lower a score \
for them. Lower naturalness for wrong grammar, odd word choices or phrasing no \
native speaker would use. Lower coherence for contradictions, unexplained jumps \
or choices that do not fit the scene.

5 = no problems, 4 = one small problem, 3 = several small problems, \
2 = a serious problem, 1 = hard to follow."""


class Budget:
    """Stops new calls once the limit is spent, and can space them out."""

    def __init__(self, limit: float):
        self.limit, self.spent, self.lock = limit, 0.0, threading.Lock()

    def wrap(self, llm: LLM, per_minute: int | None = None) -> LLM:
        ask, turn, next_at = llm.ask, threading.Lock(), 0.0

        def capped(system, prompt, shape):
            nonlocal next_at
            if per_minute:
                with turn:
                    time.sleep(max(0.0, next_at - time.monotonic()))
                    next_at = time.monotonic() + 60 / per_minute
            if self.spent >= self.limit:
                raise LLMError("budget reached")
            answer, usage = ask(system, prompt, shape)
            with self.lock:
                self.spent += usage.cost
            return answer, usage

        llm.ask = capped
        return llm


def as_text(scene: Scene) -> str:
    choices = "\n".join(f"- {c}" for c in scene.choices)
    return "\n".join(scene.sentences) + f"\n\nReader's choices:\n{choices}"


def judge(llm: LLM, scene: Scene) -> dict:
    return llm.ask(JUDGE_SYSTEM, f"Scene:\n{as_text(scene)}", Judgement)[0].model_dump()


def compare(llm: LLM, before: Scene, after: Scene) -> str:
    """A side wins only if it is picked in both orders."""

    def ask(a: Scene, b: Scene) -> str:
        prompt = f"Version A:\n{as_text(a)}\n\nVersion B:\n{as_text(b)}"
        return llm.ask(COMPARE_SYSTEM, prompt, Comparison)[0].better

    picks = (ask(before, after), ask(after, before))
    return {("B", "A"): "better", ("A", "B"): "worse"}.get(picks, "same")


def measure(attempt: Attempt, brief: Brief, usage: Usage, seconds: float) -> dict:
    report = attempt.report
    used = {t.text for t in report.tokens}
    return {
        "scene": attempt.scene.model_dump(),
        "passed": report.passed,
        "leaks": dict(report.leaks),
        "words": len(report.tokens),
        "leak_rate": report.leak_rate,
        "new_density": report.new_density,
        "review_used": sum(w in used for w in brief.review) / len(brief.review),
        "cost": usage.cost,
        "seconds": seconds,
    }


def generate(scenario: dict, llm: LLM, critic_llm: LLM) -> dict:
    brief = Brief(
        premise=scenario["premise"],
        known=words_at(DEFAULT_LEVEL),
        new=tuple(scenario["new"]),
        review=tuple(scenario["review"]),
        names=tuple(scenario["names"]),
    )
    out: dict = {"premise": brief.premise, "versions": {}, "errors": []}
    versions = out["versions"]
    try:
        base = create_scene(SceneWriter(llm, show_words=False), brief, max_rewrites=0)
        only = base.best
        versions["prompt only"] = measure(only, brief, only.usage, only.seconds)
    except (LLMError, openai.OpenAIError) as e:
        out["errors"].append(f"prompt only: {e}")
    try:
        result = create_scene(SceneWriter(llm), brief, critic=Critic(critic_llm))
        draft, best = result.attempts[0], result.best
        # What the loop alone would have returned: the scene the critic read.
        end = result.review.attempt if result.review else len(result.attempts) - 1
        looped = result.attempts[end] if result.review else best
        spent = result.attempts[: end + 1]
        versions["+ word list"] = measure(draft, brief, draft.usage, draft.seconds)
        versions["+ loop"] = measure(
            looped,
            brief,
            sum((a.usage for a in spent), Usage()),
            sum(a.seconds for a in spent),
        )
        versions["+ critic"] = measure(best, brief, result.usage, result.seconds)
        out["rewrites"] = end
        out["issues"] = list(result.review.issues.values()) if result.review else []
        if result.error:
            out["errors"].append(f"loop: {result.error}")
    except (LLMError, openai.OpenAIError) as e:
        out["errors"].append(f"word list: {e}")

    print(f"written: {brief.premise} {out['errors'] or ''}", flush=True)
    return out


def grade(result: dict, llm: LLM) -> None:
    """Adds grades in place. Identical scenes are graded once."""
    versions = result["versions"]
    judged: list[dict] = []
    for version in versions.values():
        twin = next((v for v in judged if v["scene"] == version["scene"]), None)
        version["judge"] = (
            twin["judge"] if twin else judge(llm, Scene(**version["scene"]))
        )
        judged.append(version)
    if "+ critic" in versions:
        before, after = (Scene(**versions[v]["scene"]) for v in ("+ loop", "+ critic"))
        if before != after:
            result["critic_effect"] = compare(llm, before, after)
    print(f"graded: {result['premise']}", flush=True)


def table(results: list[dict]) -> str:
    rows = [
        "| | Scenes | Pass | Leaked words | Review words used | Naturalness "
        "| Coherence | Cost per scene | Time |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for name in VERSIONS:
        vs = [r["versions"][name] for r in results if name in r["versions"]]
        if not vs:
            continue
        judged = [v["judge"] for v in vs if v.get("judge")]

        def grade(key, judged=judged):
            return f"{mean(j[key] for j in judged):.2f}" if judged else "-"

        rows.append(
            f"| {name} | {len(vs)} | {sum(v['passed'] for v in vs)} "
            f"| {mean(v['leak_rate'] for v in vs):.1%} "
            f"| {mean(v['review_used'] for v in vs):.0%} "
            f"| {grade('naturalness')} | {grade('coherence')} "
            f"| ${mean(v['cost'] for v in vs):.4f} "
            f"| {mean(v['seconds'] for v in vs):.0f}s |"
        )
    return "\n".join(rows)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--model", default=DEFAULT_MODEL)
    p.add_argument("--judge", default="openai/gpt-6-luna")
    p.add_argument("--critic", default=DEFAULT_CRITIC)
    p.add_argument("--limit", type=int)
    p.add_argument("--max-cost", type=float, default=0.20)
    p.add_argument("--grade", type=Path, help="grade a saved run again, generate nothing")
    p.add_argument("--judge-rpm", type=int, default=18, help="new accounts: 20 at most")
    args = p.parse_args()
    load_dotenv(HERE.parent / ".env")
    budget = Budget(args.max_cost)

    if args.grade:
        out = args.grade
        run = json.loads(out.read_text(encoding="utf-8"))
    else:
        out = HERE / "results" / f"{date.today()}-{args.model.split('/')[-1]}.json"
        scenarios = json.loads((HERE / "scenarios.json").read_text(encoding="utf-8"))
        llm, critic = (budget.wrap(LLM(m)) for m in (args.model, args.critic))
        with ThreadPoolExecutor(20) as pool:
            results = list(
                pool.map(lambda s: generate(s, llm, critic), scenarios[: args.limit])
            )
        run = {"model": args.model, "critic": args.critic, "results": results}

    def save() -> None:
        text = json.dumps(run, ensure_ascii=False, indent=1)
        out.write_text(text, encoding="utf-8")

    results = run["results"]
    run["judge"] = args.judge
    save()  # scenes cost money: keep them even if grading fails
    judge_llm = budget.wrap(LLM(args.judge), args.judge_rpm)
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(lambda r: grade(r, judge_llm), results))
    run["table"] = summary = table(results)
    run["total_cost"] = run.get("total_cost", 0) + budget.spent
    save()

    print(f"\n{summary}\n")
    effects = [r["critic_effect"] for r in results if "critic_effect" in r]
    counts = {e: effects.count(e) for e in ("better", "worse", "same")}
    print(f"critic changed {len(effects)} scenes, blind comparison: {counts}")
    print(f"cost of this run: ${budget.spent:.4f}\nsaved: {out}")


if __name__ == "__main__":
    main()
