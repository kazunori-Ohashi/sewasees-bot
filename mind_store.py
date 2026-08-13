"""Append-only storage for immutable voice thought sources and AI derivatives.

The audio file is the source of truth. Transcripts, faithful renderings, and AI
interpretations are versioned derivatives and never replace that source.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import tempfile
import uuid


_SAFE_KIND = re.compile(r"^[a-z][a-z0-9_]{0,63}$")


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_suffix(filename: str) -> str:
    suffix = Path(filename).suffix.lower()
    if re.fullmatch(r"\.[a-z0-9]{1,10}", suffix):
        return suffix
    return ".bin"


@dataclass(frozen=True)
class StoredUtterance:
    thought_id: str
    utterance_id: str
    source_path: Path
    sha256: str
    is_continuation: bool


class ThoughtStore:
    """Filesystem-first, append-only store with a small SQLite index."""

    def __init__(self, root: Path | str):
        self.root = Path(root)
        self.items_dir = self.root / "items"
        self.db_path = self.root / "thoughts.sqlite3"
        self.items_dir.mkdir(parents=True, exist_ok=True)
        os.chmod(self.root, 0o700)
        os.chmod(self.items_dir, 0o700)
        self._initialize_database()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA synchronous = FULL")
        return connection

    def _initialize_database(self) -> None:
        with self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS thoughts (
                    id TEXT PRIMARY KEY,
                    owner_id TEXT NOT NULL,
                    channel_id TEXT NOT NULL,
                    root_message_id TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS utterances (
                    id TEXT PRIMARY KEY,
                    thought_id TEXT NOT NULL REFERENCES thoughts(id),
                    source_message_id TEXT NOT NULL UNIQUE,
                    reply_to_message_id TEXT,
                    original_filename TEXT NOT NULL,
                    source_path TEXT NOT NULL,
                    content_type TEXT,
                    size_bytes INTEGER NOT NULL,
                    sha256 TEXT NOT NULL,
                    transcript_path TEXT,
                    transcript_model TEXT,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS artifacts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    thought_id TEXT NOT NULL REFERENCES thoughts(id),
                    utterance_id TEXT NOT NULL REFERENCES utterances(id),
                    kind TEXT NOT NULL,
                    version INTEGER NOT NULL,
                    path TEXT NOT NULL,
                    model TEXT,
                    source_sha256 TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    UNIQUE(utterance_id, kind, version)
                );

                CREATE TABLE IF NOT EXISTS message_links (
                    message_id TEXT PRIMARY KEY,
                    thought_id TEXT NOT NULL REFERENCES thoughts(id),
                    role TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_utterances_thought_created
                    ON utterances(thought_id, created_at);
                CREATE INDEX IF NOT EXISTS idx_artifacts_thought_kind
                    ON artifacts(thought_id, kind, created_at);
                """
            )
        os.chmod(self.db_path, 0o600)

    def _new_thought_id(self) -> str:
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        return f"MS-{timestamp}-{uuid.uuid4().hex[:6].upper()}"

    def _atomic_write_bytes(self, target: Path, content: bytes) -> None:
        target.parent.mkdir(parents=True, exist_ok=True)
        os.chmod(target.parent, 0o700)
        descriptor, temporary_name = tempfile.mkstemp(prefix=".pending-", dir=target.parent)
        try:
            with os.fdopen(descriptor, "wb") as temporary_file:
                temporary_file.write(content)
                temporary_file.flush()
                os.fsync(temporary_file.fileno())
            os.chmod(temporary_name, 0o600)
            os.replace(temporary_name, target)
        except Exception:
            try:
                os.unlink(temporary_name)
            except FileNotFoundError:
                pass
            raise

    def _atomic_write_text(self, target: Path, content: str) -> None:
        self._atomic_write_bytes(target, content.encode("utf-8"))

    def resolve_thought(self, message_id: str | int | None, owner_id: str | int) -> str | None:
        if message_id is None:
            return None
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT message_links.thought_id
                FROM message_links
                JOIN thoughts ON thoughts.id = message_links.thought_id
                WHERE message_links.message_id = ? AND thoughts.owner_id = ?
                """,
                (str(message_id), str(owner_id)),
            ).fetchone()
        return row["thought_id"] if row else None

    def save_source(
        self,
        *,
        owner_id: str | int,
        channel_id: str | int,
        message_id: str | int,
        reply_to_message_id: str | int | None,
        original_filename: str,
        content_type: str | None,
        content: bytes,
        continue_thought_id: str | None = None,
    ) -> StoredUtterance:
        """Persist original bytes before any transcription or AI processing."""
        owner_id = str(owner_id)
        message_id = str(message_id)
        with self._connect() as connection:
            existing = connection.execute(
                "SELECT * FROM utterances WHERE source_message_id = ?", (message_id,)
            ).fetchone()
            if existing:
                return StoredUtterance(
                    thought_id=existing["thought_id"],
                    utterance_id=existing["id"],
                    source_path=Path(existing["source_path"]),
                    sha256=existing["sha256"],
                    is_continuation=existing["thought_id"] == continue_thought_id,
                )

            is_continuation = False
            thought_id = continue_thought_id
            if thought_id:
                thought = connection.execute(
                    "SELECT id FROM thoughts WHERE id = ? AND owner_id = ?",
                    (thought_id, owner_id),
                ).fetchone()
                if thought:
                    is_continuation = True
                else:
                    thought_id = None
            if not thought_id:
                thought_id = self._new_thought_id()

        utterance_id = f"UT-{uuid.uuid4().hex[:12].upper()}"
        utterance_dir = self.items_dir / thought_id / "utterances" / utterance_id
        source_path = utterance_dir / f"source{_safe_suffix(original_filename)}"
        digest = hashlib.sha256(content).hexdigest()
        created_at = _utc_now()

        # Write the immutable source first. If indexing later fails, the bytes
        # remain recoverable from the adjacent manifest.
        self._atomic_write_bytes(source_path, content)
        manifest = {
            "schema_version": 1,
            "thought_id": thought_id,
            "utterance_id": utterance_id,
            "created_at": created_at,
            "owner_id": owner_id,
            "channel_id": str(channel_id),
            "source_message_id": message_id,
            "reply_to_message_id": str(reply_to_message_id) if reply_to_message_id else None,
            "original_filename": original_filename,
            "stored_filename": source_path.name,
            "content_type": content_type,
            "size_bytes": len(content),
            "sha256": digest,
            "source_immutable": True,
        }
        self._atomic_write_text(
            utterance_dir / "manifest.json",
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        )

        with self._connect() as connection:
            if not is_continuation:
                connection.execute(
                    """
                    INSERT INTO thoughts
                        (id, owner_id, channel_id, root_message_id, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (thought_id, owner_id, str(channel_id), message_id, created_at, created_at),
                )
            connection.execute(
                """
                INSERT INTO utterances
                    (id, thought_id, source_message_id, reply_to_message_id,
                     original_filename, source_path, content_type, size_bytes,
                     sha256, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    utterance_id,
                    thought_id,
                    message_id,
                    str(reply_to_message_id) if reply_to_message_id else None,
                    original_filename,
                    str(source_path),
                    content_type,
                    len(content),
                    digest,
                    created_at,
                ),
            )
            connection.execute(
                """
                INSERT OR IGNORE INTO message_links (message_id, thought_id, role, created_at)
                VALUES (?, ?, 'source', ?)
                """,
                (message_id, thought_id, created_at),
            )
            connection.execute(
                "UPDATE thoughts SET updated_at = ? WHERE id = ?", (created_at, thought_id)
            )

        return StoredUtterance(
            thought_id=thought_id,
            utterance_id=utterance_id,
            source_path=source_path,
            sha256=digest,
            is_continuation=is_continuation,
        )

    def add_artifact(
        self,
        *,
        thought_id: str,
        utterance_id: str,
        kind: str,
        content: str,
        model: str | None = None,
        extension: str = ".md",
    ) -> Path:
        if not _SAFE_KIND.fullmatch(kind):
            raise ValueError(f"Invalid artifact kind: {kind}")
        if extension not in {".md", ".txt", ".json"}:
            raise ValueError(f"Invalid artifact extension: {extension}")

        with self._connect() as connection:
            utterance = connection.execute(
                "SELECT source_path, sha256 FROM utterances WHERE id = ? AND thought_id = ?",
                (utterance_id, thought_id),
            ).fetchone()
            if not utterance:
                raise KeyError(f"Unknown utterance: {utterance_id}")
            row = connection.execute(
                "SELECT COALESCE(MAX(version), 0) AS version FROM artifacts WHERE utterance_id = ? AND kind = ?",
                (utterance_id, kind),
            ).fetchone()
            version = int(row["version"]) + 1

        utterance_dir = Path(utterance["source_path"]).parent
        target = utterance_dir / f"{kind}.v{version}{extension}"
        self._atomic_write_text(target, content)
        created_at = _utc_now()

        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO artifacts
                    (thought_id, utterance_id, kind, version, path, model, source_sha256, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    thought_id,
                    utterance_id,
                    kind,
                    version,
                    str(target),
                    model,
                    utterance["sha256"],
                    created_at,
                ),
            )
            if kind == "transcript_raw":
                connection.execute(
                    """
                    UPDATE utterances SET transcript_path = ?, transcript_model = ? WHERE id = ?
                    """,
                    (str(target), model, utterance_id),
                )
            connection.execute(
                "UPDATE thoughts SET updated_at = ? WHERE id = ?", (created_at, thought_id)
            )
        return target

    def link_message(self, message_id: str | int, thought_id: str, role: str = "bot_response") -> None:
        with self._connect() as connection:
            connection.execute(
                """
                INSERT OR REPLACE INTO message_links (message_id, thought_id, role, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (str(message_id), thought_id, role, _utc_now()),
            )

    def transcript_context(self, thought_id: str, limit: int = 8) -> list[tuple[str, str]]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT id, transcript_path FROM utterances
                WHERE thought_id = ? AND transcript_path IS NOT NULL
                ORDER BY created_at DESC LIMIT ?
                """,
                (thought_id, limit),
            ).fetchall()
        context = []
        for row in reversed(rows):
            path = Path(row["transcript_path"])
            if path.is_file():
                context.append((row["id"], path.read_text(encoding="utf-8")))
        return context

    def counts(self) -> tuple[int, int, int]:
        with self._connect() as connection:
            thoughts = connection.execute("SELECT COUNT(*) FROM thoughts").fetchone()[0]
            utterances = connection.execute("SELECT COUNT(*) FROM utterances").fetchone()[0]
            artifacts = connection.execute("SELECT COUNT(*) FROM artifacts").fetchone()[0]
        return thoughts, utterances, artifacts
