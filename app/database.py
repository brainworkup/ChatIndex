"""
SQLite database management for ChatIndex.
Handles documents, chat history, and conversation trees.
"""

import sqlite3
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any
from app.config import DB_PATH, ensure_directories

logger = logging.getLogger(__name__)


def get_connection():
    """Get a database connection."""
    ensure_directories()
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Initialize database with required tables."""
    ensure_directories()
    conn = get_connection()
    cursor = conn.cursor()

    try:
        # Documents table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS documents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                doc_id TEXT UNIQUE NOT NULL,
                filename TEXT NOT NULL,
                file_hash TEXT,
                uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                tree_ready INTEGER DEFAULT 0,
                tree_json TEXT,
                doc_metadata TEXT
            )
        """)

        # Chat history table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS chat_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id TEXT,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                metadata TEXT,
                doc_ids TEXT
            )
        """)

        # Lightweight migration for older local databases.
        cursor.execute("PRAGMA table_info(chat_history)")
        columns = {row[1] for row in cursor.fetchall()}
        if "conversation_id" not in columns:
            cursor.execute("ALTER TABLE chat_history ADD COLUMN conversation_id TEXT")

        conn.commit()
        logger.info("Database initialized successfully")

    except Exception as e:
        logger.error(f"Failed to initialize database: {e}")
        raise
    finally:
        conn.close()


def add_document(
    doc_id: str,
    filename: str,
    file_hash: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None
) -> int:
    """
    Add a document to the database.

    Args:
        doc_id: Unique document ID
        filename: Original filename
        file_hash: Hash of file content (for deduplication)
        metadata: Optional document metadata

    Returns:
        Database row ID
    """
    conn = get_connection()
    cursor = conn.cursor()

    try:
        metadata_json = json.dumps(metadata) if metadata else None

        cursor.execute("""
            INSERT INTO documents (doc_id, filename, file_hash, doc_metadata)
            VALUES (?, ?, ?, ?)
        """, (doc_id, filename, file_hash, metadata_json))

        conn.commit()
        row_id = cursor.lastrowid
        logger.info(f"Added document: {doc_id} ({filename})")
        return row_id

    except sqlite3.IntegrityError:
        logger.warning(f"Document already exists: {doc_id}")
        raise ValueError(f"Document with ID {doc_id} already exists")
    finally:
        conn.close()


def list_documents() -> List[Dict[str, Any]]:
    """Get list of all documents."""
    conn = get_connection()
    cursor = conn.cursor()

    try:
        cursor.execute("""
            SELECT id, doc_id, filename, uploaded_at, tree_ready, doc_metadata
            FROM documents
            ORDER BY uploaded_at DESC
        """)

        rows = cursor.fetchall()
        documents = []

        for row in rows:
            doc = dict(row)
            if doc["doc_metadata"]:
                doc["metadata"] = json.loads(doc["doc_metadata"])
                del doc["doc_metadata"]
            else:
                doc["metadata"] = {}
            documents.append(doc)

        return documents

    finally:
        conn.close()


def get_document(doc_id: str) -> Optional[Dict[str, Any]]:
    """Get a single document by ID."""
    conn = get_connection()
    cursor = conn.cursor()

    try:
        cursor.execute("""
            SELECT id, doc_id, filename, uploaded_at, tree_ready, tree_json, doc_metadata
            FROM documents
            WHERE doc_id = ?
        """, (doc_id,))

        row = cursor.fetchone()
        if not row:
            return None

        doc = dict(row)
        if doc["doc_metadata"]:
            doc["metadata"] = json.loads(doc["doc_metadata"])
            del doc["doc_metadata"]
        else:
            doc["metadata"] = {}

        if doc["tree_json"]:
            doc["tree"] = json.loads(doc["tree_json"])
        else:
            doc["tree"] = None

        return doc

    finally:
        conn.close()


def delete_document(doc_id: str) -> bool:
    """Delete a document by ID."""
    conn = get_connection()
    cursor = conn.cursor()

    try:
        cursor.execute("DELETE FROM documents WHERE doc_id = ?", (doc_id,))
        conn.commit()

        if cursor.rowcount > 0:
            logger.info(f"Deleted document: {doc_id}")
            return True
        else:
            logger.warning(f"Document not found: {doc_id}")
            return False

    finally:
        conn.close()


def store_tree(doc_id: str, tree_json: Dict[str, Any]):
    """Store the conversation tree for a document."""
    conn = get_connection()
    cursor = conn.cursor()

    try:
        tree_str = json.dumps(tree_json)

        cursor.execute("""
            UPDATE documents
            SET tree_json = ?, tree_ready = 1
            WHERE doc_id = ?
        """, (tree_str, doc_id))

        conn.commit()
        logger.info(f"Stored tree for document: {doc_id}")

    finally:
        conn.close()


def get_tree(doc_id: str) -> Optional[Dict[str, Any]]:
    """Get the conversation tree for a document."""
    conn = get_connection()
    cursor = conn.cursor()

    try:
        cursor.execute("""
            SELECT tree_json FROM documents WHERE doc_id = ?
        """, (doc_id,))

        row = cursor.fetchone()
        if row and row["tree_json"]:
            return json.loads(row["tree_json"])
        return None

    finally:
        conn.close()


def save_message(
    role: str,
    content: str,
    conversation_id: Optional[str] = None,
    doc_ids: Optional[List[str]] = None,
    metadata: Optional[Dict[str, Any]] = None
):
    """Save a chat message to history."""
    conn = get_connection()
    cursor = conn.cursor()

    try:
        metadata_json = json.dumps(metadata) if metadata else None
        doc_ids_json = json.dumps(doc_ids) if doc_ids else None

        cursor.execute("""
            INSERT INTO chat_history (conversation_id, role, content, metadata, doc_ids)
            VALUES (?, ?, ?, ?, ?)
        """, (conversation_id, role, content, metadata_json, doc_ids_json))

        conn.commit()
        logger.debug(f"Saved message: {role}")

    finally:
        conn.close()


def get_chat_history(
    doc_ids: Optional[List[str]] = None,
    limit: int = 100,
    conversation_id: Optional[str] = None
) -> List[Dict[str, Any]]:
    """
    Get chat history, optionally filtered by document IDs.

    Args:
        doc_ids: Optional list of document IDs to filter by
        limit: Maximum number of messages to return

    Returns:
        List of chat messages
    """
    conn = get_connection()
    cursor = conn.cursor()

    try:
        if conversation_id:
            cursor.execute(f"""
                SELECT id, conversation_id, role, content, timestamp, metadata, doc_ids
                FROM chat_history
                WHERE conversation_id = ?
                ORDER BY timestamp DESC
                LIMIT ?
            """, (conversation_id, limit))
        elif doc_ids:
            # Note: A more robust implementation would use JSON_EXTRACT for SQLite.
            # For now, fetch recent rows and filter in Python.
            cursor.execute(f"""
                SELECT id, conversation_id, role, content, timestamp, metadata, doc_ids
                FROM chat_history
                ORDER BY timestamp DESC
                LIMIT ?
            """, (limit,))
        else:
            cursor.execute("""
                SELECT id, conversation_id, role, content, timestamp, metadata, doc_ids
                FROM chat_history
                ORDER BY timestamp DESC
                LIMIT ?
            """, (limit,))

        rows = cursor.fetchall()
        messages = []

        for row in rows:
            msg = dict(row)
            if msg["metadata"]:
                msg["metadata"] = json.loads(msg["metadata"])

            msg_doc_ids = []
            if msg["doc_ids"]:
                msg_doc_ids = json.loads(msg["doc_ids"])

            # Filter by doc_ids if specified
            if doc_ids:
                if not any(doc_id in msg_doc_ids for doc_id in doc_ids):
                    continue

            msg["doc_ids"] = msg_doc_ids
            messages.append(msg)

        return list(reversed(messages))  # Reverse to get chronological order

    finally:
        conn.close()


def clear_chat_history():
    """Clear all chat history."""
    conn = get_connection()
    cursor = conn.cursor()

    try:
        cursor.execute("DELETE FROM chat_history")
        conn.commit()
        logger.info("Cleared chat history")

    finally:
        conn.close()


# Initialize database on import
try:
    init_db()
except Exception as e:
    logger.warning(f"Database may already be initialized: {e}")
