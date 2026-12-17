import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "usha_bot.db"

DEFAULT_THEME = {
    "bg_primary": "#06080d",
    "bg_card": "#0d121d",
    "accent_primary": "#00f5d4",
    "accent_secondary": "#f72585",
    "text_main": "#e2e8f0",
    "grid_opacity": "0.14",
    "glow_intensity": "18"
}

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS theme_settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )
    """)
    for k, v in DEFAULT_THEME.items():
        cur.execute("INSERT OR IGNORE INTO theme_settings (key, value) VALUES (?, ?)", (k, v))
    conn.commit()
    conn.close()

def get_theme():
    conn = get_db()
    rows = conn.execute("SELECT key, value FROM theme_settings").fetchall()
    conn.close()
    return {r["key"]: r["value"] for r in rows}

def save_theme(updates: dict):
    conn = get_db()
    for k, v in updates.items():
        if k in DEFAULT_THEME:
            conn.execute("UPDATE theme_settings SET value = ? WHERE key = ?", (str(v), k))
    conn.commit()
    conn.close()
    return get_theme()
