"""Build src/hanzi_tales/data/hsk.json from complete-hsk-vocabulary's complete.json.

Usage: python scripts/build_vocab.py path/to/complete.json
Source: https://github.com/drkameleon/complete-hsk-vocabulary (MIT)
"""

import json
import sys
from pathlib import Path

OUT = Path(__file__).parents[1] / "src/hanzi_tales/data/hsk.json"

entries = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
vocab = {
    e["simplified"]: {
        "levels": e["level"],
        "pos": e["pos"],
        "rank": e["frequency"],  # 1 = most common
        "forms": [
            {"pinyin": f["transcriptions"]["pinyin"], "meanings": f["meanings"]}
            for f in e["forms"]
        ],
    }
    for e in entries
}
OUT.write_text(
    json.dumps(vocab, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
)
print(f"{len(vocab)} words -> {OUT}")
