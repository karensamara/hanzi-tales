"""hanzi-validate: check a Chinese text from the terminal."""

import argparse
import sys

from .validator import VocabularyValidator
from .vocab import DEFAULT_LEVEL, words_at


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("text", nargs="?", help="Chinese text (default: read stdin)")
    p.add_argument("--level", nargs="+", default=[DEFAULT_LEVEL], help="known HSK lists")
    p.add_argument("--new", nargs="*", default=[], help="new words allowed in the scene")
    p.add_argument("--names", nargs="*", default=[], help="character and place names")
    p.add_argument("--max-new-density", type=float, default=0.05)
    args = p.parse_args()

    validator = VocabularyValidator(
        words_at(*args.level), args.new, args.names, args.max_new_density
    )
    report = validator.check(args.text if args.text is not None else sys.stdin.read())

    print("PASS" if report.passed else "FAIL")
    if not report.tokens:
        print("no words found")
    print(f"leaks:     {report.leak_rate:.1%}  {' '.join(report.leaks)}")
    print(
        f"new words: {report.new_density:.1%}  {' '.join(report.new_words)}"
        f"  (max {args.max_new_density:.0%})"
    )
    for sentence, words in report.leaks_by_sentence().items():
        print(f"  {sentence}  <- {', '.join(words)}")
    return 0 if report.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
