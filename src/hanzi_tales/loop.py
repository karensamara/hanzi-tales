"""Generate, validate, review, rewrite. Code decides when a scene is good enough."""

from dataclasses import dataclass
from time import perf_counter
from typing import Protocol

from .llm import LLMError, Usage
from .validator import Kind, Report, VocabularyValidator
from .writer import Brief, Scene


class Writer(Protocol):
    def write(self, brief: Brief) -> tuple[Scene, Usage]: ...

    def rewrite(
        self, brief: Brief, scene: Scene, problems: dict[int, str]
    ) -> tuple[dict[int, str], Usage]: ...


class Critic(Protocol):
    def review(self, brief: Brief, scene: Scene) -> tuple[dict[int, str], Usage]: ...


@dataclass(frozen=True)
class Attempt:
    scene: Scene
    report: Report
    usage: Usage
    seconds: float


@dataclass(frozen=True)
class Review:
    attempt: int  # index of the attempt that was read
    issues: dict[int, str]
    usage: Usage
    seconds: float


@dataclass(frozen=True)
class Result:
    attempts: tuple[Attempt, ...]
    review: Review | None = None
    error: str | None = None  # why rewriting stopped early, if it did

    @property
    def best(self) -> Attempt:
        """The last passing attempt, else the one closest to passing."""
        if passing := [a for a in self.attempts if a.report.passed]:
            return passing[-1]
        return min(
            self.attempts,
            key=lambda a: (a.report.leak_rate, a.report.new_density),
        )

    @property
    def usage(self) -> Usage:
        reviewing = self.review.usage if self.review else Usage()
        return sum((a.usage for a in self.attempts), reviewing)

    @property
    def seconds(self) -> float:
        reviewing = self.review.seconds if self.review else 0.0
        return sum((a.seconds for a in self.attempts), reviewing)


def find_problems(report: Report) -> dict[int, str]:
    """What to fix, by line number. Empty means a rewrite would not help."""
    leaks: dict[int, list[str]] = {}
    repeats: dict[int, list[str]] = {}
    seen: set[str] = set()
    for token in report.tokens:
        if token.kind is Kind.LEAK:
            leaks.setdefault(token.sentence, []).append(token.text)
        elif token.kind is Kind.NEW:
            if token.text in seen:
                repeats.setdefault(token.sentence, []).append(token.text)
            seen.add(token.text)

    if report.new_density <= report.max_new_density:
        repeats = {}

    problems = {}
    for line in sorted(leaks.keys() | repeats.keys()):
        parts = []
        if line in leaks:
            parts.append("unknown words " + ", ".join(dict.fromkeys(leaks[line])))
        if line in repeats:
            words = ", ".join(dict.fromkeys(repeats[line]))
            parts.append(f"too many new words in the scene, avoid {words} here")
        problems[line] = "; ".join(parts)
    return problems


def replace_lines(scene: Scene, new_lines: dict[int, str]) -> Scene:
    lines = [new_lines.get(i, line) for i, line in enumerate(scene.lines)]
    split = len(scene.sentences)
    return Scene(sentences=lines[:split], choices=lines[split:])


def create_scene(
    writer: Writer,
    brief: Brief,
    max_rewrites: int = 3,
    max_new_density: float = 0.05,
    critic: Critic | None = None,
) -> Result:
    """Fix the vocabulary first, then let the critic look once for plot holes.

    A plot fix can bring back a forbidden word, so it goes through the same check.
    """
    validator = VocabularyValidator(brief.known, brief.new, brief.names, max_new_density)

    start = perf_counter()
    scene, usage = writer.write(brief)
    report = validator.check_sentences(scene.lines)
    attempts = [Attempt(scene, report, usage, perf_counter() - start)]
    review = None
    error = None

    try:
        while True:
            if not report.passed:
                problems = find_problems(report)
            elif critic and review is None:
                start = perf_counter()
                issues, usage = critic.review(brief, scene)
                review = Review(len(attempts) - 1, issues, usage, perf_counter() - start)
                problems = issues
            else:
                break
            if not problems or len(attempts) > max_rewrites:
                break
            start = perf_counter()
            fixes, usage = writer.rewrite(brief, scene, problems)
            # Lines without a problem stay untouched, whatever the model returns.
            fixes = {i: text for i, text in fixes.items() if i in problems}
            scene = replace_lines(scene, fixes)
            report = validator.check_sentences(scene.lines)
            attempts.append(Attempt(scene, report, usage, perf_counter() - start))
    except LLMError as e:
        error = str(e)  # keep the attempts we already paid for

    return Result(tuple(attempts), review, error)
