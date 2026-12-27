"""hanzi-story: write one scene and show how it got there. Calls the paid API."""

import argparse
import sys

import openai
from dotenv import find_dotenv, load_dotenv

from .llm import DEFAULT_MODEL, LLM, LLMError
from .loop import create_scene
from .vocab import DEFAULT_LEVEL, words_at
from .writer import Brief, SceneWriter


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("premise", help="what happens in the scene, in any language")
    p.add_argument("--level", nargs="+", default=[DEFAULT_LEVEL], help="known HSK lists")
    p.add_argument("--new", nargs="*", default=[], help="new words allowed in the scene")
    p.add_argument("--review", nargs="*", default=[], help="known words to practice")
    p.add_argument("--names", nargs="*", default=["小明"], help="character names")
    p.add_argument("--model", default=DEFAULT_MODEL, help="OpenRouter model id")
    p.add_argument("--max-rewrites", type=int, default=3)
    args = p.parse_args()
    load_dotenv(find_dotenv(usecwd=True))

    brief = Brief(
        premise=args.premise,
        # A word under review counts as known, whatever list it came from.
        known=words_at(*args.level) | set(args.review),
        new=tuple(args.new),
        review=tuple(args.review),
        names=tuple(args.names),
    )
    try:
        result = create_scene(SceneWriter(LLM(args.model)), brief, args.max_rewrites)
    except LLMError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    except openai.OpenAIError as e:
        print(f"API error: {e}", file=sys.stderr)
        return 2

    best = result.best
    print("\n".join(best.scene.sentences), end="\n\n")
    for i, choice in enumerate(best.scene.choices, 1):
        print(f"{i}) {choice}")

    print(f"\n--- trace ({args.model}) ---")
    for i, a in enumerate(result.attempts):
        print(
            f"{'rewrite ' + str(i) if i else 'draft'}: "
            f"{'PASS' if a.report.passed else 'FAIL'}  "
            f"leaks {a.report.leak_rate:.1%} {' '.join(a.report.leaks)}  "
            f"new {a.report.new_density:.1%}  {a.seconds:.1f}s"
        )
    print(f"tokens: {result.usage.input_tokens} in, {result.usage.output_tokens} out")
    print(f"cost:   ${result.usage.cost:.5f}")
    return 0 if best.report.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
