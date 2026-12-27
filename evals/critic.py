"""Does the critic find real plot holes, and leave good scenes alone?

Usage: python evals/critic.py [--model MODEL]
"""

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from dotenv import load_dotenv

from hanzi_tales.critic import DEFAULT_CRITIC, Critic
from hanzi_tales.llm import LLM
from hanzi_tales.writer import Brief, Scene

HERE = Path(__file__).parent
REPEATS = 3  # the critic is not deterministic


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--model", default=DEFAULT_CRITIC)
    args = p.parse_args()
    load_dotenv(HERE.parent / ".env")
    cases = json.loads((HERE / "critic_cases.json").read_text(encoding="utf-8"))
    critic = Critic(LLM(args.model))
    brief = Brief("", frozenset())

    def run(case: dict):
        scene = Scene(sentences=case["sentences"], choices=case["choices"])
        return critic.review(brief, scene)

    with ThreadPoolExecutor(12) as pool:
        answers = list(pool.map(run, [c for c in cases for _ in range(REPEATS)]))

    found = missed = quiet = noisy = 0
    for i, case in enumerate(cases):
        runs = [issues for issues, _ in answers[i * REPEATS : (i + 1) * REPEATS]]
        if case["bad_lines"]:
            good = sum(bool(set(r) & set(case["bad_lines"])) for r in runs)
            found, missed = found + good, missed + REPEATS - good
        else:
            good = sum(not r for r in runs)
            quiet, noisy = quiet + good, noisy + REPEATS - good
        print(f"{good}/{REPEATS}  {case['name']}")
        if good < REPEATS:
            print(f"      e.g. {next(r for r in runs if r or case['bad_lines'])}")
    print(f"\nplot holes found:       {found}/{found + missed}")
    print(f"good scenes left alone: {quiet}/{quiet + noisy}")
    print(f"cost: ${sum(u.cost for _, u in answers):.4f}")


if __name__ == "__main__":
    main()
