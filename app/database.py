"""SQLite database for documents and chat history."""
from __future__ import annotations
import sqlite3
import json
from datetime import datetime
from pathlib import Path
from typing import Optional

from app.config import DB_PATH


def get_db_connection() -> sqlite3.Connection:
    """Get a database connection with WAL mode and Row factory."""
    conn = sqlite3.connect(str(DB_PATH))
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """Initialize database tables."""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Documents table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS documents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            doc_id TEXT UNIQUE NOT NULL,
            filename TEXT NOT NULL,
            file_hash TEXT NOT NULL,
            uploaded_at TEXT NOT NULL,
            tree_ready INTEGER DEFAULT 0,
            tree_json TEXT,
            doc_metadata TEXT DEFAULT '{}',
            description TEXT DEFAULT ''
        )
    """)
    
    # Chat history table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS chat_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            timestamp TEXT NOT NULL,
            metadata TEXT DEFAULT '{}',
            doc_ids TEXT DEFAULT '[]'
        )
    """)
    
    conn.commit()
    conn.close()


def add_document(
    doc_id: str,
    filename: str,
    file_hash: str,
    metadata: Optional[dict] = None,
    description: str = "",
) -> None:
    """Add a document to the database."""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    meta_json = json.dumps(metadata or {})
    now = datetime.utcnow().isoformat()
    
    cursor.execute("""
        INSERT INTO documents (doc_id, filename, file_hash, uploaded_at, doc_metadata, description)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (doc_id, filename, file_hash, now, meta_json, description))
    
    conn.commit()
    conn.close()


def list_documents() -> list[dict]:
    """List all documents."""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("SELECT * FROM documents ORDER BY uploaded_at DESC")
    rows = cursor.fetchall()
    conn.close()
    
    result = []
    for row in rows:
        doc_dict = dict(row)
        doc_dict["doc_metadata"] = json.loads(doc_dict.get("doc_metadata", "{}"))
        doc_dict["tree_json"] = json.loads(doc_dict.get("tree_json")) if doc_dict.get("tree_json") else None
        result.append(doc_dict)
    
    return result


def get_document(doc_id: str) -> Optional[dict]:
    """Get a single document by ID."""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("SELECT * FROM documents WHERE doc_id = ?", (doc_id,))
    row = cursor.fetchone()
    conn.close()
    
    if not row:
        return None
    
    doc_dict = dict(row)
    doc_dict["doc_metadata"] = json.loads(doc_dict.get("doc_metadata", "{}"))
    doc_dict["tree_json"] = json.loads(doc_dict.get("tree_json")) if doc_dict.get("tree_json") else None
    return doc_dict


def delete_document(doc_id: str) -> bool:
    """Delete a document by ID."""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("DELETE FROM documents WHERE doc_id = ?", (doc_id,))
    conn.commit()
    success = cursor.rowcount > 0
    conn.close()
    
    return success


def store_tree(doc_id: str, tree_json: dict) -> None:
    """Store the parsed tree for a document."""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    tree_str = json.dumps(tree_json)
    cursor.execute("""
        UPDATE documents SET tree_json = ?, tree_ready = 1 WHERE doc_id = ?
    """, (tree_str, doc_id))
    
    conn.commit()
    conn.close()


def get_tree(doc_id: str) -> Optional[dict]:
    """Get the parsed tree for a document."""
    doc = get_document(doc_id)
    if doc and doc.get("tree_json"):
        return doc["tree_json"]
    return None


def save_message(
    role: str,
    content: str,
    doc_ids: Optional[list[str]] = None,
    metadata: Optional[dict] = None,
) -> None:
    """Save a message to chat history."""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    now = datetime.utcnow().isoformat()
    doc_ids_str = json.dumps(doc_ids or [])
    meta_json = json.dumps(metadata or {})
    
    cursor.execute("""
        INSERT INTO chat_history (role, content, timestamp, doc_ids, metadata)
        VALUES (?, ?, ?, ?, ?)
    """, (role, content, now, doc_ids_str, meta_json))
    
    conn.commit()
    conn.close()


def get_chat_history(
    limit: int = 50,
    doc_ids: Optional[list[str]] = None,
) -> list[dict]:
    """Get chat history, optionally filtered by document IDs."""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    if doc_ids:
        # Filter messages that reference any of the specified doc_ids
        placeholders = ",".join("?" * len(doc_ids))
        cursor.execute(f"""
            SELECT * FROM chat_history
            WHERE doc_ids = '[]' OR doc_ids LIKE '%' || ? || '%'
            ORDER BY timestamp DESC
            LIMIT ?
        """, (doc_ids[0], limit))
    else:
        cursor.execute("SELECT * FROM chat_history ORDER BY timestamp DESC LIMIT ?", (limit,))
    
    rows = cursor.fetchall()
    conn.close()
    
    result = []
    for row in rows:
        msg_dict = dict(row)
        msg_dict["doc_ids"] = json.loads(msg_dict.get("doc_ids", "[]"))
        msg_dict["metadata"] = json.loads(msg_dict.get("metadata", "{}"))
        result.append(msg_dict)
    
    return list(reversed(result))  # Return in chronological order


def clear_chat_history() -> None:
    """Clear all chat history."""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("DELETE FROM chat_history")
    conn.commit()
    conn.close()
