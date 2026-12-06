"""Small SQLite store for the web console's projects and conversations."""
import json
import os
import sqlite3
import time
import uuid
from contextlib import contextmanager
from pathlib import Path
from werkzeug.security import generate_password_hash, check_password_hash
import secrets

DB_PATH = Path(os.environ.get("GARLIC_HISTORY_DB", Path(__file__).resolve().parent / "history.sqlite3"))


@contextmanager
def connection():
    db = sqlite3.connect(DB_PATH, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA busy_timeout=10000")
    db.execute("CREATE TABLE IF NOT EXISTS projects (id TEXT PRIMARY KEY, name TEXT NOT NULL, created REAL NOT NULL, owner TEXT NOT NULL DEFAULT 'admin')")
    db.execute("""CREATE TABLE IF NOT EXISTS chats (
        id TEXT PRIMARY KEY, project_id TEXT REFERENCES projects(id) ON DELETE SET NULL,
        title TEXT NOT NULL, messages TEXT NOT NULL DEFAULT '[]', created REAL NOT NULL, updated REAL NOT NULL,
        owner TEXT NOT NULL DEFAULT 'admin'
    )""")
    for table in ("projects", "chats"):
        if "owner" not in [row[1] for row in db.execute(f"PRAGMA table_info({table})")]:
            db.execute(f"ALTER TABLE {table} ADD COLUMN owner TEXT NOT NULL DEFAULT 'admin'")
    db.execute("""CREATE TABLE IF NOT EXISTS users (
        username TEXT PRIMARY KEY, password_hash TEXT NOT NULL, role TEXT NOT NULL,
        created REAL NOT NULL, disabled INTEGER NOT NULL DEFAULT 0
    )""")
    db.commit()
    try:
        yield db
        db.commit()
    finally:
        db.close()


def projects(owner="admin"):
    with connection() as db:
        return [dict(row) for row in db.execute("SELECT id,name,created FROM projects WHERE owner=? ORDER BY created DESC", (owner,))]


def create_project(name, owner="admin"):
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 80:
        raise ValueError("Project name must be 1–80 characters")
    item = {"id": str(uuid.uuid4()), "name": name.strip(), "created": time.time(), "owner": owner}
    with connection() as db:
        db.execute("INSERT INTO projects (id,name,created,owner) VALUES (:id,:name,:created,:owner)", item)
    return item


def update_project(project_id, name, owner="admin"):
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 80:
        raise ValueError("Project name must be 1–80 characters")
    with connection() as db:
        changed = db.execute("UPDATE projects SET name=? WHERE id=? AND owner=?", (name.strip(), project_id, owner)).rowcount
    if not changed:
        raise LookupError("Project not found")


def delete_project(project_id, owner="admin"):
    # Chats become unfiled, so deleting a group never destroys conversation history.
    with connection() as db:
        changed = db.execute("DELETE FROM projects WHERE id=? AND owner=?", (project_id, owner)).rowcount
    if not changed:
        raise LookupError("Project not found")


def chats(owner="admin"):
    with connection() as db:
        return [dict(row) for row in db.execute(
            "SELECT id,project_id,title,created,updated FROM chats WHERE owner=? ORDER BY updated DESC LIMIT 500", (owner,))]


def get_chat(chat_id, owner="admin"):
    with connection() as db:
        row = db.execute("SELECT * FROM chats WHERE id=? AND owner=?", (chat_id, owner)).fetchone()
    if row is None:
        raise LookupError("Chat not found")
    item = dict(row)
    item["messages"] = json.loads(item["messages"])
    return item


def valid_messages(messages):
    if (not isinstance(messages, list) or len(messages) > 100
            or any(not isinstance(m, dict) or m.get("role") not in ("user", "assistant", "tool")
                   or not (isinstance(m.get("content"), str) or
                           (m.get("role") == "assistant" and m.get("content") is None and isinstance(m.get("tool_calls"), list)))
                   or len(m.get("content") or "") > 100000 for m in messages)
            or sum(len(m.get("content") or "") for m in messages) > 500000):
        raise ValueError("Invalid or oversized chat history")
    result=[]
    for m in messages:
        item={"role":m["role"],"content":m["content"]}
        if m.get("role")=="tool":
            if not isinstance(m.get("tool_call_id"),str): raise ValueError("Missing tool call ID")
            item["tool_call_id"]=m["tool_call_id"]
        if m.get("tool_calls") and m["role"]=="assistant": item["tool_calls"]=m["tool_calls"]
        result.append(item)
    encoded=json.dumps(result,ensure_ascii=False)
    if len(encoded)>750000: raise ValueError("Chat history is too large")
    return encoded


def create_chat(title, project_id=None, messages=None, owner="admin"):
    if not isinstance(title, str) or not title.strip() or len(title.strip()) > 100:
        raise ValueError("Chat title must be 1–100 characters")
    encoded = valid_messages(messages if messages is not None else [])
    if project_id and project_id not in {p["id"] for p in projects(owner)}:
        raise ValueError("Project not found")
    item = {"id": str(uuid.uuid4()), "project_id": project_id, "title": title.strip(),
            "messages": encoded, "created": time.time(), "updated": time.time(), "owner": owner}
    try:
        with connection() as db:
            db.execute("INSERT INTO chats (id,project_id,title,messages,created,updated,owner) VALUES (:id,:project_id,:title,:messages,:created,:updated,:owner)", item)
    except sqlite3.IntegrityError as exc:
        raise ValueError("Project not found") from exc
    item["messages"] = json.loads(encoded)
    return item


def update_chat(chat_id, fields, owner="admin"):
    existing = get_chat(chat_id, owner)
    title = fields.get("title", existing["title"])
    project_id = fields.get("project_id", existing["project_id"])
    messages = fields.get("messages", existing["messages"])
    if not isinstance(title, str) or not title.strip() or len(title.strip()) > 100:
        raise ValueError("Chat title must be 1–100 characters")
    encoded = valid_messages(messages)
    if project_id and project_id not in {p["id"] for p in projects(owner)}:
        raise ValueError("Project not found")
    try:
        with connection() as db:
            db.execute("UPDATE chats SET title=?,project_id=?,messages=?,updated=? WHERE id=? AND owner=?",
                       (title.strip(), project_id, encoded, time.time(), chat_id, owner))
    except sqlite3.IntegrityError as exc:
        raise ValueError("Project not found") from exc
    return get_chat(chat_id, owner)


def delete_chat(chat_id, owner="admin"):
    with connection() as db:
        changed = db.execute("DELETE FROM chats WHERE id=? AND owner=?", (chat_id, owner)).rowcount
    if not changed:
        raise LookupError("Chat not found")


def users():
    with connection() as db:
        return [dict(row) for row in db.execute("SELECT username,role,created,disabled FROM users ORDER BY created")]


def get_user(username):
    with connection() as db:
        row = db.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
    return dict(row) if row else None


def authenticate_user(username, password):
    user = get_user(username)
    return user if user and not user["disabled"] and check_password_hash(user["password_hash"], password) else None


def create_user(username, role="chat"):
    if (not isinstance(username, str) or not 3 <= len(username) <= 32
            or not all(c.isalnum() or c in "-_" for c in username) or username.lower() == "admin"):
        raise ValueError("Username must be 3–32 letters, numbers, - or _")
    if role not in ("chat", "files", "admin"):
        raise ValueError("Invalid role")
    password = secrets.token_urlsafe(18)
    try:
        with connection() as db:
            db.execute("INSERT INTO users VALUES (?,?,?,?,0)",
                       (username, generate_password_hash(password), role, time.time()))
    except sqlite3.IntegrityError as exc:
        raise ValueError("Username already exists") from exc
    return {"username": username, "role": role, "password": password}


def update_user(username, *, role=None, reset=False, disabled=None):
    if not get_user(username):
        raise LookupError("User not found")
    if role is not None and role not in ("chat", "files", "admin"):
        raise ValueError("Invalid role")
    password = secrets.token_urlsafe(18) if reset else None
    with connection() as db:
        if role is not None: db.execute("UPDATE users SET role=? WHERE username=?", (role, username))
        if password: db.execute("UPDATE users SET password_hash=? WHERE username=?", (generate_password_hash(password), username))
        if disabled is not None: db.execute("UPDATE users SET disabled=? WHERE username=?", (int(bool(disabled)), username))
    return {"username": username, "password": password}
