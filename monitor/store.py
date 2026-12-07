import os
import sqlite3
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

FIELDS = {
    "hosts": {"name": "Nama hosting", "kind": "Jenis", "provider": "Provider", "renewal": "Perpanjangan hosting"},
    "domains": {"name": "Domain", "registrar": "Registrar", "renewal": "Perpanjangan domain"},
    "projects": {"name": "Nama project", "url": "URL monitoring", "repo": "Repository", "notes": "Catatan deployment"},
}
SCHEMA = """
CREATE TABLE IF NOT EXISTS hosts(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT NOT NULL UNIQUE,kind TEXT NOT NULL,provider TEXT,renewal TEXT);
CREATE TABLE IF NOT EXISTS domains(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT NOT NULL UNIQUE,registrar TEXT,renewal TEXT);
CREATE TABLE IF NOT EXISTS projects(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT NOT NULL UNIQUE,url TEXT,repo TEXT,notes TEXT,status TEXT,checked TEXT,ms INTEGER,failures INTEGER NOT NULL DEFAULT 0,incident INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS project_hosts(project INTEGER REFERENCES projects ON DELETE CASCADE, asset INTEGER REFERENCES hosts ON DELETE CASCADE, PRIMARY KEY(project,asset));
CREATE TABLE IF NOT EXISTS project_domains(project INTEGER REFERENCES projects ON DELETE CASCADE, asset INTEGER REFERENCES domains ON DELETE CASCADE, PRIMARY KEY(project,asset));
CREATE TABLE IF NOT EXISTS notices(key TEXT PRIMARY KEY);
"""


def connect():
    path = Path(os.getenv("MONITOR_DB", "monitor.sqlite3"))
    db = sqlite3.connect(path, timeout=15)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    db.executescript(SCHEMA)
    return db


def save(db, kind, form):
    fields = FIELDS[kind]
    values = {k: form.get(k, [""])[0].strip() for k in fields}
    if not values["name"]:
        raise ValueError("Nama wajib diisi.")
    if values.get("renewal"):
        values["renewal"] = date.fromisoformat(values["renewal"]).isoformat()
    if kind == "hosts" and values["kind"] not in ("VPS", "Shared hosting"):
        raise ValueError("Pilih jenis hosting.")
    if values.get("url"):
        u = urlsplit(values["url"])
        if u.scheme not in ("http", "https") or not u.hostname or u.username is not None or u.port not in (None, 80, 443):
            raise ValueError("Gunakan URL HTTP/HTTPS publik.")
    row_id = form.get("id", [""])[0]
    if row_id:
        old = db.execute(f"SELECT * FROM {kind} WHERE id=?", (row_id,)).fetchone()
        if old is None:
            raise ValueError("Data sudah dihapus.")
        if kind == "projects" and values["url"] != old["url"]:
            db.execute("UPDATE projects SET status=NULL,checked=NULL,ms=NULL,failures=0,incident=0 WHERE id=?", (row_id,))
        db.execute(f"UPDATE {kind} SET " + ",".join(k + "=?" for k in fields) + " WHERE id=?", (*values.values(), row_id))
    else:
        row_id = db.execute(f"INSERT INTO {kind} ({','.join(fields)}) VALUES ({','.join('?' for _ in fields)})", tuple(values.values())).lastrowid
    if kind == "projects":
        for asset in ("hosts", "domains"):
            db.execute(f"DELETE FROM project_{asset} WHERE project=?", (row_id,))
            db.executemany(f"INSERT INTO project_{asset} VALUES (?,?)", [(row_id, i) for i in set(form.get(asset, []))])
