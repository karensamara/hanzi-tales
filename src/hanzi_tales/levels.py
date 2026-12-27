"""What changes when the reader knows more: the words, and how the text is written."""

from dataclasses import dataclass

from .vocab import words_at


@dataclass(frozen=True)
class Level:
    number: int
    audience: str
    about: int  # size of the vocabulary, rounded, for prompts
    lines: str
    style: str
    simplicity: str  # the style in a word, for the planner
    advice: str = ""  # more on style, for the scene writer

    @property
    def known(self) -> frozenset[str]:
        """This level and every one below it."""
        return words_at(*(f"newest-{n}" for n in range(1, self.number + 1)))

    @property
    def next_list(self) -> str:
        return f"newest-{self.number + 1}"


LEVELS = {
    1: Level(1, "beginners", 300, "10 to 14", "short sentences", "very simple"),
    2: Level(
        2,
        "learners at HSK 2",
        500,
        "12 to 16",
        "sentences of about 7 to 14 characters",
        "simple",
        " Where it is natural, join ideas with words such as 因为, 所以 and 但是.",
    ),
    3: Level(
        3,
        "learners at HSK 3",
        1000,
        "14 to 18",
        "sentences of about 10 to 22 characters",
        "clear",
        " Vary the sentences, connect cause, time and contrast inside them, and show "
        "what people feel and why. It must not read like a beginner's textbook.",
    ),
}
