"""Per-patient document isolation backed by SQLite.

Each patient maps to a set of PageIndex doc_ids.  All queries for a given
patient session are scoped to only their documents — doc_ids are never mixed
across patients.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from typing import Any

from app.config import DB_PATH


def _get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db() -> None:
    """Create tables if they don't exist."""
    conn = _get_conn()
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS patients (
            patient_id   TEXT PRIMARY KEY,
            display_name TEXT NOT NULL,
            created_at   TEXT NOT NULL,
            metadata     TEXT DEFAULT '{}'
        );

        CREATE TABLE IF NOT EXISTS documents (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_id   TEXT NOT NULL REFERENCES patients(patient_id),
            doc_id       TEXT NOT NULL,
            filename     TEXT NOT NULL,
            file_hash    TEXT,
            uploaded_at  TEXT NOT NULL,
            tree_ready   INTEGER DEFAULT 0,
            tree_json    TEXT,
            doc_metadata TEXT DEFAULT '{}',
            UNIQUE(patient_id, doc_id)
        );

        CREATE TABLE IF NOT EXISTS chat_history (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_id   TEXT NOT NULL REFERENCES patients(patient_id),
            role         TEXT NOT NULL,
            content      TEXT NOT NULL,
            timestamp    TEXT NOT NULL,
            metadata     TEXT DEFAULT '{}'
        );
        """
    )
    conn.commit()

    # Migrate existing databases: add doc_metadata column if absent.
    cols = {row[1] for row in conn.execute("PRAGMA table_info(documents)").fetchall()}
    if "doc_metadata" not in cols:
        conn.execute("ALTER TABLE documents ADD COLUMN doc_metadata TEXT DEFAULT '{}'")
        conn.commit()

    conn.close()


# ---------------------------------------------------------------------------
# Patient CRUD
# ---------------------------------------------------------------------------

def _hash_id(raw: str) -> str:
    """Deterministic hash for patient identifiers (PHI-safe storage key)."""
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


def create_patient(display_name: str, patient_id: str | None = None) -> str:
    """Register a new patient.  Returns the patient_id."""
    pid = patient_id or _hash_id(display_name + str(datetime.now(timezone.utc)))
    conn = _get_conn()
    conn.execute(
        "INSERT OR IGNORE INTO patients (patient_id, display_name, created_at) VALUES (?, ?, ?)",
        (pid, display_name, datetime.now(timezone.utc).isoformat()),
    )
    conn.commit()
    conn.close()
    return pid


def list_patients() -> list[dict[str, Any]]:
    conn = _get_conn()
    rows = conn.execute(
        "SELECT patient_id, display_name, created_at FROM patients ORDER BY created_at DESC"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_patient(patient_id: str) -> dict[str, Any] | None:
    conn = _get_conn()
    row = conn.execute(
        "SELECT * FROM patients WHERE patient_id = ?", (patient_id,)
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def delete_patient(patient_id: str) -> None:
    conn = _get_conn()
    conn.execute("DELETE FROM chat_history WHERE patient_id = ?", (patient_id,))
    conn.execute("DELETE FROM documents WHERE patient_id = ?", (patient_id,))
    conn.execute("DELETE FROM patients WHERE patient_id = ?", (patient_id,))
    conn.commit()
    conn.close()


def clear_chat_history(patient_id: str) -> None:
    """Delete all chat messages for a patient."""
    conn = _get_conn()
    conn.execute("DELETE FROM chat_history WHERE patient_id = ?", (patient_id,))
    conn.commit()
    conn.close()


# ---------------------------------------------------------------------------
# Document mapping
# ---------------------------------------------------------------------------

def add_document(
    patient_id: str,
    doc_id: str,
    filename: str,
    file_hash: str | None = None,
    metadata: dict | None = None,
) -> None:
    conn = _get_conn()
    conn.execute(
        """INSERT OR REPLACE INTO documents
           (patient_id, doc_id, filename, file_hash, uploaded_at, doc_metadata)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (
            patient_id,
            doc_id,
            filename,
            file_hash,
            datetime.now(timezone.utc).isoformat(),
            json.dumps(metadata or {}),
        ),
    )
    conn.commit()
    conn.close()


def get_patient_doc_ids(patient_id: str) -> list[str]:
    """Return all doc_ids for a patient — used to scope chat queries.

    Only returns documents where tree_ready = 1 to ensure queries work properly.
    """
    conn = _get_conn()
    rows = conn.execute(
        "SELECT doc_id FROM documents WHERE patient_id = ? AND tree_ready = 1", (patient_id,)
    ).fetchall()
    conn.close()
    return [r["doc_id"] for r in rows]


def get_patient_doc_ids_filtered(
    patient_id: str,
    instrument_name: str | None = None,
    domain: str | None = None,
    administration_date: str | None = None,
) -> list[str]:
    """Return doc_ids for a patient, optionally filtered by metadata fields.

    Filtering is done in Python after fetching from SQLite because the metadata
    is stored as JSON.  All provided filters must match (AND semantics).
    Falls back to all ready docs when no filters are given.
    """
    conn = _get_conn()
    rows = conn.execute(
        "SELECT doc_id, doc_metadata FROM documents WHERE patient_id = ? AND tree_ready = 1",
        (patient_id,),
    ).fetchall()
    conn.close()

    results = []
    for row in rows:
        meta = json.loads(row["doc_metadata"] or "{}")
        if instrument_name and meta.get("instrument_name", "").lower() != instrument_name.lower():
            continue
        if domain and meta.get("domain", "").lower() != domain.lower():
            continue
        if administration_date and meta.get("administration_date", "") != administration_date:
            continue
        results.append(row["doc_id"])
    return results


def get_patient_documents(patient_id: str) -> list[dict[str, Any]]:
    conn = _get_conn()
    rows = conn.execute(
        "SELECT * FROM documents WHERE patient_id = ? ORDER BY uploaded_at DESC",
        (patient_id,),
    ).fetchall()
    conn.close()
    docs = []
    for r in rows:
        d = dict(r)
        d["doc_metadata"] = json.loads(d.get("doc_metadata") or "{}")
        docs.append(d)
    return docs


def update_document_metadata(patient_id: str, doc_id: str, metadata: dict) -> None:
    """Merge ``metadata`` into the existing doc_metadata for a document."""
    conn = _get_conn()
    row = conn.execute(
        "SELECT doc_metadata FROM documents WHERE patient_id = ? AND doc_id = ?",
        (patient_id, doc_id),
    ).fetchone()
    existing = json.loads(row["doc_metadata"] or "{}") if row else {}
    existing.update(metadata)
    conn.execute(
        "UPDATE documents SET doc_metadata = ? WHERE patient_id = ? AND doc_id = ?",
        (json.dumps(existing), patient_id, doc_id),
    )
    conn.commit()
    conn.close()


def get_document(patient_id: str, doc_id: str) -> dict[str, Any] | None:
    conn = _get_conn()
    row = conn.execute(
        "SELECT * FROM documents WHERE patient_id = ? AND doc_id = ?",
        (patient_id, doc_id),
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def delete_document(patient_id: str, doc_id: str) -> bool:
    """Delete a document mapping (and cached tree) for a patient."""
    conn = _get_conn()
    cur = conn.execute(
        "DELETE FROM documents WHERE patient_id = ? AND doc_id = ?",
        (patient_id, doc_id),
    )
    conn.commit()
    conn.close()
    return cur.rowcount > 0


def store_tree(patient_id: str, doc_id: str, tree_json: dict) -> None:
    conn = _get_conn()
    conn.execute(
        "UPDATE documents SET tree_ready = 1, tree_json = ? WHERE patient_id = ? AND doc_id = ?",
        (json.dumps(tree_json), patient_id, doc_id),
    )
    conn.commit()
    conn.close()


def get_tree(patient_id: str, doc_id: str) -> dict | None:
    conn = _get_conn()
    row = conn.execute(
        "SELECT tree_json FROM documents WHERE patient_id = ? AND doc_id = ? AND tree_ready = 1",
        (patient_id, doc_id),
    ).fetchone()
    conn.close()
    if row and row["tree_json"]:
        return json.loads(row["tree_json"])
    return None


# ---------------------------------------------------------------------------
# Chat history
# ---------------------------------------------------------------------------

def save_message(patient_id: str, role: str, content: str, metadata: dict | None = None) -> None:
    conn = _get_conn()
    conn.execute(
        (
            "INSERT INTO chat_history "
            "(patient_id, role, content, timestamp, metadata) "
            "VALUES (?, ?, ?, ?, ?)"
        ),
        (
            patient_id,
            role,
            content,
            datetime.now(timezone.utc).isoformat(),
            json.dumps(metadata or {}),
        ),
    )
    conn.commit()
    conn.close()


def get_chat_history(patient_id: str, limit: int = 50) -> list[dict[str, Any]]:
    conn = _get_conn()
    rows = conn.execute(
        (
            "SELECT role, content, timestamp, metadata "
            "FROM chat_history WHERE patient_id = ? "
            "ORDER BY timestamp ASC LIMIT ?"
        ),
        (patient_id, limit),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]
