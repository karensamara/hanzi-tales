import json
from pathlib import Path

from hanzi_tales.vocab import words_at


def test_eval_scenarios_use_the_right_words():
    path = Path(__file__).parents[1] / "evals/scenarios.json"
    known = words_at("newest-1")
    for s in json.loads(path.read_text(encoding="utf-8")):
        assert not set(s["new"]) & known, s["premise"]
        assert set(s["review"]) <= known, s["premise"]
