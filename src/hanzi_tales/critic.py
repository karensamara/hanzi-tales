"""Looks for plot holes, which the vocabulary check cannot see."""

from pydantic import Field

from .llm import LLM, Strict, Usage
from .writer import Brief, Scene

# A different model from the writer, so it does not share its blind spots.
DEFAULT_CRITIC = "anthropic/claude-haiku-5.5"


class Issue(Strict):
    line: int = Field(description="Number of the line to rewrite")
    problem: str = Field(description="What is wrong and how to fix it, one sentence")


class Review(Strict):
    issues: list[Issue]


SYSTEM = """\
You are the continuity editor of very simple Chinese stories for beginners. \
Report only lines that a reader would stop at and think "that makes no sense":
- someone asks or says something the scene has just made obvious
- a line contradicts an earlier line or the story so far
- a person, place or object appears or changes with no explanation
- it is impossible to tell who a line is about
- a choice does not fit how the scene ends

Simple words, short sentences, repetition and a plain plot are intended. Do not \
report style, grammar, or things that could merely be better. Most scenes have \
no issues: then return an empty list. When two lines clash, report only the one \
that is easier to rewrite."""


class Critic:
    def __init__(self, llm: LLM):
        self.llm = llm

    def review(self, brief: Brief, scene: Scene) -> tuple[dict[int, str], Usage]:
        """Problems by line number. Empty means the scene holds together."""
        lines = "\n".join(f"{i}. {line}" for i, line in enumerate(scene.lines))
        story = f"Story so far:\n{brief.story_so_far}\n\n" if brief.story_so_far else ""
        prompt = (
            f"{story}Scene (the last {len(scene.choices)} lines are the reader's "
            f"choices for what happens next):\n{lines}"
        )
        answer, usage = self.llm.ask(SYSTEM, prompt, Review)
        count = len(scene.lines)
        return {i.line: i.problem for i in answer.issues if 0 <= i.line < count}, usage
