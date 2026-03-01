"""Database operations for tg-sync."""

import sqlite3
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, List, Any

DB_PATH = Path.cwd() / "tg_sync" / "db" / "tg.db"


def ensure_db():
    """Create database and tables if they don't exist."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS channels (
            id INTEGER PRIMARY KEY,
            title TEXT NOT NULL,
            username TEXT,
            type TEXT NOT NULL,
            is_active INTEGER DEFAULT 0,
            is_archived INTEGER DEFAULT 0,
            last_sync_at TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY,
            channel_id INTEGER NOT NULL,
            message_id INTEGER NOT NULL,
            date TEXT NOT NULL,
            text TEXT,
            quoted_text TEXT,
            media_type TEXT,
            forward_from TEXT,
            reply_to_message_id INTEGER,
            created_at TEXT NOT NULL,
            FOREIGN KEY (channel_id) REFERENCES channels(id),
            UNIQUE(channel_id, message_id)
        )
    """)

    cursor.execute("CREATE INDEX IF NOT EXISTS idx_messages_channel ON messages(channel_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_messages_date ON messages(date)")

    conn.commit()
    conn.close()


def get_connection() -> sqlite3.Connection:
    """Get a database connection."""
    ensure_db()
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.row_factory = sqlite3.Row
    return conn


def upsert_channel(channel_id: int, title: str, username: Optional[str], channel_type: str):
    """Insert or update a channel."""
    conn = get_connection()
    cursor = conn.cursor()
    now = datetime.utcnow().isoformat()
    cursor.execute("""
        INSERT INTO channels (id, title, username, type, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(id) DO UPDATE SET
            title = excluded.title,
            username = excluded.username,
            type = excluded.type,
            updated_at = excluded.updated_at
    """, (channel_id, title, username, channel_type, now, now))
    conn.commit()
    conn.close()


def get_channels() -> List[Dict]:
    """Get all channels."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM channels ORDER BY title")
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_active_channels() -> List[Dict]:
    """Get active channels."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM channels WHERE is_active = 1 AND is_archived = 0 ORDER BY title")
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]


def activate_channel(channel_id: int):
    """Activate a channel."""
    conn = get_connection()
    cursor = conn.cursor()
    now = datetime.utcnow().isoformat()
    cursor.execute("UPDATE channels SET is_active = 1, is_archived = 0, updated_at = ? WHERE id = ?", (now, channel_id))
    conn.commit()
    conn.close()


def archive_channel(channel_id: int):
    """Archive a channel."""
    conn = get_connection()
    cursor = conn.cursor()
    now = datetime.utcnow().isoformat()
    cursor.execute("UPDATE channels SET is_archived = 1, is_active = 0, updated_at = ? WHERE id = ?", (now, channel_id))
    conn.commit()
    conn.close()


def get_channel_by_id(channel_id: int) -> Optional[Dict]:
    """Get channel by ID."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM channels WHERE id = ?", (channel_id,))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None


def upsert_message(channel_id: int, message_id: int, date: str, text: Optional[str],
                   quoted_text: Optional[str], media_type: Optional[str],
                   forward_from: Optional[str], reply_to_message_id: Optional[int]):
    """Insert or update a message."""
    conn = get_connection()
    cursor = conn.cursor()
    now = datetime.utcnow().isoformat()
    cursor.execute("""
        INSERT INTO messages (channel_id, message_id, date, text, quoted_text, media_type, forward_from, reply_to_message_id, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(channel_id, message_id) DO UPDATE SET
            date = excluded.date,
            text = excluded.text,
            quoted_text = excluded.quoted_text,
            media_type = excluded.media_type,
            forward_from = excluded.forward_from,
            reply_to_message_id = excluded.reply_to_message_id
    """, (channel_id, message_id, date, text, quoted_text, media_type, forward_from, reply_to_message_id, now))
    conn.commit()
    conn.close()


def get_messages_for_channel(channel_id: int, limit: int = 50) -> List[Dict]:
    """Get messages for a channel."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM messages WHERE channel_id = ? ORDER BY date DESC LIMIT ?", (channel_id, limit))
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_last_message_date(channel_id: int) -> Optional[str]:
    """Get the most recent message date for a channel."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT date FROM messages WHERE channel_id = ? ORDER BY date DESC LIMIT 1", (channel_id,))
    row = cursor.fetchone()
    conn.close()
    return row["date"] if row else None


def count_messages_for_channel(channel_id: int) -> int:
    """Count messages for a channel."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) as cnt FROM messages WHERE channel_id = ?", (channel_id,))
    row = cursor.fetchone()
    conn.close()
    return row["cnt"] if row else 0