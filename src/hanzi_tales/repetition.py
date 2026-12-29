"""Finds scenes that go in circles, which no vocabulary check can see.

A concrete noun may repeat as much as it needs to: a story about a cat says 猫 in
most lines, and avoiding it only makes the text vague.
"""

import re

from .validator import HAN, Report

# Words that hide what the story is about, and how many lines may have them.
VAGUE = {"东西": 2, "事": 3, "事情": 3}
PHRASE = 5  # characters
PHRASE_LINES = 3


def find_repetition(report: Report) -> dict[int, str]:
    """Problems by line number, for the lines past the limit."""
    vague: dict[str, list[int]] = {}
    for token in report.tokens:
        if token.text in VAGUE:
            lines = vague.setdefault(token.text, [])
            if token.sentence not in lines:
                lines.append(token.sentence)

    phrases: dict[str, list[int]] = {}
    for number, sentence in enumerate(report.sentences):
        for run in re.findall(HAN, sentence):
            for i in range(len(run) - PHRASE + 1):
                lines = phrases.setdefault(run[i : i + PHRASE], [])
                if number not in lines:
                    lines.append(number)

    problems: dict[int, str] = {}
    for word, lines in vague.items():
        for line in lines[VAGUE[word] :]:
            problems[line] = (
                f"{word} is in {len(lines)} lines already, name the thing itself"
            )
    for phrase, lines in phrases.items():
        if len(lines) >= PHRASE_LINES:
            for line in lines[1:]:
                problems.setdefault(
                    line, f"repeats {phrase}, move the story forward instead"
                )
    return dict(sorted(problems.items()))
