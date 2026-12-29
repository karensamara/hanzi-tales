"""Generate, validate, review, rewrite. Code decides when a scene is good enough."""

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from time import perf_counter
from typing import Protocol

from .llm import LLMError, Usage
from .repetition import find_repetition
from .validator import Kind, Report, VocabularyValidator
from .writer import Brief, Scene


class Writer(Protocol):
    def write(self, brief: Brief) -> tuple[Scene, Usage]: ...

    def redraft(
        self, brief: Brief, scene: Scene, unknown: Iterable[str]
    ) -> tuple[Scene, Usage]: ...

    def rewrite(
        self, brief: Brief, scene: Scene, problems: dict[int, str]
    ) -> tuple[dict[int, str], Usage]: ...


type Check = Callable[[Report], dict[int, str]]


@dataclass(frozen=True)
class Policy:
    """What a kind of story asks of its scenes, beyond the vocabulary.

    The defaults are what the evals measured, so they must not change quietly.
    """

    needs_choices: bool = False
    # Above this share of unknown words, line by line fixes would wear the plot
    # away, so the scene is written again whole.
    redraft_above: float = 1.0
    checks: tuple[Check, ...] = ()
    keep_good_fixes: bool = False
    # Kept for the critic even when the other fixes used up all the rewrites.
    critic_rewrites: int = 0


FREE_STORY = Policy(
    needs_choices=True,
    redraft_above=0.1,
    checks=(find_repetition,),
    keep_good_fixes=True,
    critic_rewrites=2,  # one for the plot, one for a word it may bring back
)


class Critic(Protocol):
    def review(self, brief: Brief, scene: Scene) -> tuple[dict[int, str], Usage]: ...


@dataclass(frozen=True)
class Attempt:
    scene: Scene
    report: Report
    usage: Usage
    seconds: float
    redraft: bool = False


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


def keep_good_fixes(
    attempts: list[Attempt], validator: VocabularyValidator
) -> Attempt | None:
    """The last passing scene, plus the later fixes that stayed within the words.

    Otherwise one bad line would throw away every other fix made with it.
    """
    passing = [a for a in attempts if a.report.passed]
    if not passing or len(passing[-1].scene.lines) != len(attempts[-1].scene.lines):
        return None
    broken = {t.sentence for t in attempts[-1].report.tokens if t.kind is Kind.LEAK}
    fixes = {
        i: line for i, line in enumerate(attempts[-1].scene.lines) if i not in broken
    }
    scene = replace_lines(passing[-1].scene, fixes)
    report = validator.check_sentences(scene.lines)
    return Attempt(scene, report, Usage(), 0.0) if report.passed else None


def _complete(scene: Scene, needs_choices: bool) -> bool:
    return bool(scene.sentences) and (not needs_choices or len(scene.choices) > 1)


def _write(writer: Writer, brief: Brief, policy: Policy) -> tuple[Scene, Usage]:
    """The model sometimes leaves a scene unfinished, and that must never be saved."""
    total = Usage()
    for _ in range(2):
        scene, usage = writer.write(brief)
        total += usage
        if _complete(scene, policy.needs_choices):
            return scene, total
    raise LLMError("o modelo devolveu uma cena incompleta")


def _redraft(
    writer: Writer, brief: Brief, draft: Attempt, policy: Policy
) -> tuple[Scene, Usage]:
    """A whole new draft. Long answers get cut off sometimes, so it asks twice."""
    total = Usage()
    for _ in range(2):
        try:
            scene, usage = writer.redraft(brief, draft.scene, draft.report.leaks)
        except LLMError:
            continue
        total += usage
        if _complete(scene, policy.needs_choices):
            return scene, total
    return draft.scene, total  # fixing it line by line is still better than stopping


def _fix(
    writer: Writer, brief: Brief, scene: Scene, problems: dict[int, str]
) -> tuple[Scene, Usage]:
    fixes, usage = writer.rewrite(brief, scene, problems)
    # Lines without a problem stay untouched, whatever the model returns.
    fixes = {i: text for i, text in fixes.items() if i in problems}
    return replace_lines(scene, fixes), usage


def _find(report: Report, checks: tuple[Check, ...]) -> dict[int, str]:
    """Vocabulary first. The other checks only read scenes that pass it."""
    if not report.passed:
        return find_problems(report)
    return next((problems for check in checks if (problems := check(report))), {})


def create_scene(
    writer: Writer,
    brief: Brief,
    max_rewrites: int = 3,
    max_new_density: float = 0.05,
    critic: Critic | None = None,
    policy: Policy = Policy(),
) -> Result:
    """Fix what code can find, then let the critic look once for plot holes.

    A plot fix can bring back a forbidden word, so it goes through the same check.
    """
    validator = VocabularyValidator(brief.known, brief.new, brief.names, max_new_density)

    def attempt(step: Callable, *args, redraft: bool = False) -> Attempt:
        start = perf_counter()
        scene, usage = step(writer, brief, *args)
        report = validator.check_sentences(scene.lines)
        return Attempt(scene, report, usage, perf_counter() - start, redraft)

    attempts = [attempt(_write, policy)]
    if max_rewrites > 0 and attempts[0].report.leak_rate > policy.redraft_above:
        attempts.append(attempt(_redraft, attempts[0], policy, redraft=True))

    def repair(problems: dict[int, str], limit: int, checks: tuple[Check, ...]) -> None:
        while problems and len(attempts) <= limit:
            attempts.append(attempt(_fix, attempts[-1].scene, problems))
            problems = _find(attempts[-1].report, checks)

    def salvage() -> None:
        if policy.keep_good_fixes and not attempts[-1].report.passed:
            if kept := keep_good_fixes(attempts, validator):
                attempts.append(kept)

    review = None
    error = None
    try:
        repair(_find(attempts[-1].report, policy.checks), max_rewrites, policy.checks)
        salvage()
        if critic and attempts[-1].report.passed:
            start = perf_counter()
            issues, usage = critic.review(brief, attempts[-1].scene)
            review = Review(len(attempts) - 1, issues, usage, perf_counter() - start)
            reserved = len(attempts) - 1 + policy.critic_rewrites
            # From here on only the vocabulary can ask for more.
            repair(issues, max(max_rewrites, reserved), ())
    except LLMError as e:
        error = str(e)  # keep the attempts we already paid for

    salvage()
    return Result(tuple(attempts), review, error)
