"""Story and learner memory, in SQLite."""

import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS stories (
    id INTEGER PRIMARY KEY,
    premise TEXT NOT NULL,
    names TEXT NOT NULL,
    level INTEGER NOT NULL DEFAULT 1,
    joke TEXT,  -- the id of the joke it tells, if it is one
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS chapters (
    id INTEGER PRIMARY KEY,
    story_id INTEGER NOT NULL REFERENCES stories(id),
    number INTEGER NOT NULL,
    content TEXT NOT NULL,
    choice INTEGER,
    translation TEXT,
    UNIQUE (story_id, number)
);
CREATE TABLE IF NOT EXISTS plans (
    story_id INTEGER PRIMARY KEY REFERENCES stories(id),
    card TEXT,
    content TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS taught (
    word TEXT PRIMARY KEY,
    level INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS review (
    word TEXT PRIMARY KEY,
    added_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS explanations (
    word TEXT NOT NULL, sentence TEXT NOT NULL, content TEXT NOT NULL,
    PRIMARY KEY (word, sentence)
);
"""


class Store:
    def __init__(self, path: Path):
        self.path = path
        with self._db() as db:
            db.executescript(SCHEMA)
            for table in ("stories", "taught"):  # databases from before levels
                columns = [c["name"] for c in db.execute(f"PRAGMA table_info({table})")]
                if "level" not in columns:
                    db.execute(
                        f"ALTER TABLE {table} ADD COLUMN level INTEGER NOT NULL DEFAULT 1"
                    )
            columns = [c["name"] for c in db.execute("PRAGMA table_info(stories)")]
            if "joke" not in columns:  # databases from before jokes
                db.execute("ALTER TABLE stories ADD COLUMN joke TEXT")

    @contextmanager
    def _db(self) -> Iterator[sqlite3.Connection]:
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        try:
            with db:  # commit on success, roll back on error
                yield db
        finally:
            db.close()

    def stories(self) -> list[dict]:
        """Everything but the jokes, which have their own shelf."""
        with self._db() as db:
            rows = db.execute(
                "SELECT s.id, s.premise, s.level, COUNT(c.id) AS chapters FROM stories s "
                "JOIN chapters c ON c.story_id = s.id "
                "WHERE s.joke IS NULL GROUP BY s.id ORDER BY s.id DESC"
            )
            return [dict(r) for r in rows]

    def story(self, story_id: int) -> dict | None:
        with self._db() as db:
            row = db.execute(
                "SELECT * FROM stories WHERE id = ?", (story_id,)
            ).fetchone()
            if row is None:
                return None
            chapters = db.execute(
                "SELECT * FROM chapters WHERE story_id = ? ORDER BY number", (story_id,)
            )
            return {
                "id": row["id"],
                "premise": row["premise"],
                "names": json.loads(row["names"]),
                "level": row["level"],
                "joke": row["joke"],
                "chapters": [
                    {
                        "id": c["id"],
                        "number": c["number"],
                        "choice": c["choice"],
                        **json.loads(c["content"]),
                    }
                    for c in chapters
                ],
            }

    def add_story(
        self,
        premise: str,
        names: list[str],
        chapter: dict,
        new: list[str],
        plan: dict | None = None,
        card: str | None = None,
        level: int = 1,
        joke: str | None = None,
    ) -> int:
        """Saved only once its first chapter exists, so no story is ever empty."""
        with self._db() as db:
            story_id = db.execute(
                "INSERT INTO stories (premise, names, level, joke) VALUES (?, ?, ?, ?)",
                (premise, json.dumps(names, ensure_ascii=False), level, joke),
            ).lastrowid
            self._add_chapter(db, story_id, 1, chapter, new)
            if plan:
                db.execute(
                    "INSERT INTO plans VALUES (?, ?, ?)",
                    (story_id, card, json.dumps(plan, ensure_ascii=False)),
                )
            return story_id

    def plan(self, story_id: int) -> tuple[dict | None, str | None]:
        """The plan and the id of its culture card, if the story has them."""
        with self._db() as db:
            row = db.execute(
                "SELECT content, card FROM plans WHERE story_id = ?", (story_id,)
            ).fetchone()
        return (json.loads(row["content"]), row["card"]) if row else (None, None)

    def joke(self, joke_id: str) -> int | None:
        """The story id of a joke that was opened before."""
        with self._db() as db:
            row = db.execute(
                "SELECT id FROM stories WHERE joke = ?", (joke_id,)
            ).fetchone()
            return row["id"] if row else None

    def continue_story(
        self, story_id: int, number: int, choice: int, chapter: dict, new: list[str]
    ) -> None:
        """Raises sqlite3.IntegrityError if chapter `number` already exists."""
        with self._db() as db:
            self._add_chapter(db, story_id, number, chapter, new)
            db.execute(
                "UPDATE chapters SET choice = ? WHERE story_id = ? AND number = ?",
                (choice, story_id, number - 1),
            )

    @staticmethod
    def _add_chapter(db, story_id, number, chapter, new) -> None:
        db.execute(
            "INSERT INTO chapters (story_id, number, content) VALUES (?, ?, ?)",
            (story_id, number, json.dumps(chapter, ensure_ascii=False)),
        )
        (level,) = db.execute(
            "SELECT level FROM stories WHERE id = ?", (story_id,)
        ).fetchone()
        db.executemany(
            "INSERT INTO taught VALUES (?, ?) "
            "ON CONFLICT (word) DO UPDATE SET level = min(level, excluded.level)",
            [(w, level) for w in new],
        )

    def chapter(self, chapter_id: int) -> dict | None:
        with self._db() as db:
            row = db.execute(
                "SELECT content, translation FROM chapters WHERE id = ?", (chapter_id,)
            ).fetchone()
        if row is None:
            return None
        saved = row["translation"]
        return {
            **json.loads(row["content"]),
            "translation": json.loads(saved) if saved else None,
        }

    def save_translation(self, chapter_id: int, lines: list[str]) -> None:
        with self._db() as db:
            db.execute(
                "UPDATE chapters SET translation = ? WHERE id = ?",
                (json.dumps(lines, ensure_ascii=False), chapter_id),
            )

    def taught(self, level: int) -> set[str]:
        """Words taught at `level` or below: trying HSK 3 must not make HSK 1 harder."""
        with self._db() as db:
            rows = db.execute("SELECT word FROM taught WHERE level <= ?", (level,))
            return {r["word"] for r in rows}

    def review(self) -> list[str]:
        with self._db() as db:
            rows = db.execute("SELECT word FROM review ORDER BY added_at DESC, word")
            return [r["word"] for r in rows]

    def set_review(self, word: str, on: bool) -> None:
        with self._db() as db:
            if on:
                db.execute("INSERT OR IGNORE INTO review (word) VALUES (?)", (word,))
            else:
                db.execute("DELETE FROM review WHERE word = ?", (word,))

    def explanation(self, word: str, sentence: str) -> str | None:
        with self._db() as db:
            row = db.execute(
                "SELECT content FROM explanations WHERE word = ? AND sentence = ?",
                (word, sentence),
            ).fetchone()
            return row["content"] if row else None

    def save_explanation(self, word: str, sentence: str, content: str) -> None:
        with self._db() as db:
            db.execute(
                "INSERT OR REPLACE INTO explanations VALUES (?, ?, ?)",
                (word, sentence, content),
            )
