import sqlite3
import json
import os

from paths import app_dir

DB_PATH = os.path.join(app_dir(), "saves.db")


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS saves (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            player_name TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS game_state (
            save_id INTEGER PRIMARY KEY,
            stage TEXT NOT NULL,
            current_human_id TEXT,
            deep_5_visible INTEGER NOT NULL DEFAULT 0,
            flag_hidden TEXT NOT NULL DEFAULT '[false, false]',
            done_events TEXT NOT NULL DEFAULT '[]',
            hidden_btns TEXT NOT NULL DEFAULT '[]',
            FOREIGN KEY (save_id) REFERENCES saves(id) ON DELETE CASCADE
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS characters_state (
            save_id INTEGER NOT NULL,
            char_id TEXT NOT NULL,
            pulse TEXT NOT NULL,
            pressure TEXT NOT NULL,
            depth INTEGER NOT NULL DEFAULT 0,
            alive INTEGER NOT NULL DEFAULT 1,
            PRIMARY KEY (save_id, char_id),
            FOREIGN KEY (save_id) REFERENCES saves(id) ON DELETE CASCADE
        )
    """)

    conn.commit()
    conn.close()


def has_save():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM saves")
    count = cur.fetchone()[0]
    conn.close()
    return count > 0


def create_save(player_name, stage, pulse, pressure, depth, alive_flags,
                current_human_id=None, deep_5_visible=False,
                flag_hidden=None, done_events=None, hidden_btns=None):
    if flag_hidden is None:
        flag_hidden = [False, False]
    if done_events is None:
        done_events = []
    if hidden_btns is None:
        hidden_btns = []

    conn = get_connection()
    cur = conn.cursor()

    cur.execute("INSERT INTO saves (player_name) VALUES (?)", (player_name,))
    save_id = cur.lastrowid

    cur.execute("""
        INSERT INTO game_state
        (save_id, stage, current_human_id, deep_5_visible, flag_hidden, done_events, hidden_btns)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (
        save_id, stage, current_human_id, int(deep_5_visible),
        json.dumps(flag_hidden), json.dumps(list(done_events)),
        json.dumps(list(hidden_btns))
    ))

    for char_id in pulse:
        cur.execute("""
            INSERT INTO characters_state
            (save_id, char_id, pulse, pressure, depth, alive)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            save_id, char_id, str(pulse[char_id]), str(pressure[char_id]),
            depth.get(char_id, 0), int(alive_flags.get(char_id, True))
        ))

    conn.commit()
    conn.close()
    return save_id


def load_save(save_id=None):
    conn = get_connection()
    cur = conn.cursor()

    if save_id is None:
        cur.execute("SELECT id FROM saves ORDER BY updated_at DESC LIMIT 1")
        row = cur.fetchone()
        if row is None:
            conn.close()
            return None
        save_id = row["id"]

    cur.execute("SELECT * FROM saves WHERE id = ?", (save_id,))
    save_row = cur.fetchone()
    if save_row is None:
        conn.close()
        return None

    cur.execute("SELECT * FROM game_state WHERE save_id = ?", (save_id,))
    gs = cur.fetchone()

    cur.execute("SELECT * FROM characters_state WHERE save_id = ?", (save_id,))
    chars = cur.fetchall()

    pulse = {}
    pressure = {}
    depth = {}
    alive = {}
    for c in chars:
        cid = c["char_id"]
        if c["pulse"] == "Error":
            pulse[cid] = "Error"
        else:
            pulse[cid] = int(c["pulse"])
        if c["pressure"] == "Error":
            pressure[cid] = "Error"
        else:
            pressure[cid] = int(c["pressure"])
        depth[cid] = c["depth"]
        alive[cid] = bool(c["alive"])

    conn.close()

    return {
        "save_id": save_id,
        "player_name": save_row["player_name"],
        "stage": gs["stage"],
        "current_human_id": gs["current_human_id"],
        "deep_5_visible": bool(gs["deep_5_visible"]),
        "flag_hidden": json.loads(gs["flag_hidden"]),
        "done_events": json.loads(gs["done_events"]),
        "hidden_btns": json.loads(gs["hidden_btns"]),
        "pulse": pulse,
        "pressure": pressure,
        "depth": depth,
        "alive": alive,
    }


def update_save(save_id, **fields):
    conn = get_connection()
    cur = conn.cursor()

    gs_updates = {}
    if "stage" in fields:
        gs_updates["stage"] = fields["stage"]
    if "current_human_id" in fields:
        gs_updates["current_human_id"] = fields["current_human_id"]
    if "deep_5_visible" in fields:
        gs_updates["deep_5_visible"] = int(fields["deep_5_visible"])
    if "flag_hidden" in fields:
        gs_updates["flag_hidden"] = json.dumps(fields["flag_hidden"])
    if "done_events" in fields:
        gs_updates["done_events"] = json.dumps(list(fields["done_events"]))
    if "hidden_btns" in fields:
        gs_updates["hidden_btns"] = json.dumps(list(fields["hidden_btns"]))

    if gs_updates:
        cols = ", ".join(f"{k} = ?" for k in gs_updates)
        vals = list(gs_updates.values()) + [save_id]
        cur.execute(f"UPDATE game_state SET {cols} WHERE save_id = ?", vals)

    for cid in fields.get("pulse", {}):
        cur.execute("""
            UPDATE characters_state
            SET pulse = ?, pressure = ?, depth = ?, alive = ?
            WHERE save_id = ? AND char_id = ?
        """, (
            str(fields["pulse"][cid]),
            str(fields.get("pressure", {}).get(cid, "0")),
            fields.get("depth", {}).get(cid, 0),
            int(fields.get("alive", {}).get(cid, True)),
            save_id, cid
        ))

    cur.execute("UPDATE saves SET updated_at = CURRENT_TIMESTAMP WHERE id = ?", (save_id,))
    conn.commit()
    conn.close()


def delete_save(save_id=None):
    conn = get_connection()
    cur = conn.cursor()
    if save_id is None:
        cur.execute("SELECT id FROM saves ORDER BY updated_at DESC LIMIT 1")
        row = cur.fetchone()
        if row is None:
            conn.close()
            return
        save_id = row["id"]
    cur.execute("DELETE FROM saves WHERE id = ?", (save_id,))
    conn.commit()
    conn.close()


def delete_all_saves():
    conn = get_connection()
    conn.execute("DELETE FROM saves")
    conn.commit()
    conn.close()