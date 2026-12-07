import os
import platform
import re
import shutil
import sqlite3
import subprocess
import sys
import time
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

ALLOWED_HOST_PORTS = {22, 80, 443, 8080, 8443}

FIELDS = {
    "hosts": {
        "name": "Nama VPS / Hosting",
        "kind": "Jenis",
        "host_address": "IP / Hostname",
        "health_url": "URL Health Check (opsional)",
        "provider": "Provider",
        "region": "Region / Lokasi",
        "spec": "Spesifikasi",
        "renewal": "Tanggal Perpanjangan",
    },
    "domains": {
        "name": "Domain",
        "registrar": "Registrar",
        "renewal": "Tanggal Perpanjangan",
    },
    "projects": {
        "name": "Nama project",
        "url": "URL monitoring",
        "repo": "Repository",
        "notes": "Catatan deployment",
    },
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS hosts(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    kind TEXT NOT NULL,
    host_address TEXT DEFAULT '',
    health_url TEXT DEFAULT '',
    provider TEXT,
    region TEXT DEFAULT '',
    spec TEXT DEFAULT '',
    renewal TEXT,
    status TEXT,
    checked TEXT,
    ms INTEGER,
    http_code INTEGER,
    ssl_days INTEGER,
    failures INTEGER NOT NULL DEFAULT 0,
    incident INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS domains(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    registrar TEXT,
    renewal TEXT
);
CREATE TABLE IF NOT EXISTS projects(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    url TEXT,
    repo TEXT,
    notes TEXT,
    status TEXT,
    checked TEXT,
    ms INTEGER,
    http_code INTEGER,
    ssl_days INTEGER,
    failures INTEGER NOT NULL DEFAULT 0,
    incident INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS project_hosts(
    project INTEGER REFERENCES projects ON DELETE CASCADE,
    asset INTEGER REFERENCES hosts ON DELETE CASCADE,
    PRIMARY KEY(project, asset)
);
CREATE TABLE IF NOT EXISTS project_domains(
    project INTEGER REFERENCES projects ON DELETE CASCADE,
    asset INTEGER REFERENCES domains ON DELETE CASCADE,
    PRIMARY KEY(project, asset)
);
CREATE TABLE IF NOT EXISTS notices(key TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS check_logs(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    target_type TEXT NOT NULL,
    target_id INTEGER NOT NULL,
    target_name TEXT NOT NULL,
    status TEXT NOT NULL,
    http_code INTEGER,
    ms INTEGER,
    ssl_days INTEGER,
    checked_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_check_logs_target ON check_logs(target_type, target_id, id DESC);
"""

MIGRATIONS = {
    "hosts": [
        ("host_address", "TEXT DEFAULT ''"),
        ("health_url", "TEXT DEFAULT ''"),
        ("region", "TEXT DEFAULT ''"),
        ("spec", "TEXT DEFAULT ''"),
        ("status", "TEXT"),
        ("checked", "TEXT"),
        ("ms", "INTEGER"),
        ("http_code", "INTEGER"),
        ("ssl_days", "INTEGER"),
        ("failures", "INTEGER NOT NULL DEFAULT 0"),
        ("incident", "INTEGER NOT NULL DEFAULT 0"),
    ],
    "projects": [
        ("http_code", "INTEGER"),
        ("ssl_days", "INTEGER"),
    ],
}


def connect():
    path = Path(os.getenv("MONITOR_DB", "monitor.sqlite3"))
    db = sqlite3.connect(path, timeout=15)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    db.executescript(SCHEMA)
    for table, columns in MIGRATIONS.items():
        existing = {row["name"] for row in db.execute(f"PRAGMA table_info({table})").fetchall()}
        for col_name, col_def in columns:
            if col_name not in existing:
                db.execute(f"ALTER TABLE {table} ADD COLUMN {col_name} {col_def}")
    db.commit()
    return db


def validate_public_url(raw_url):
    if any(ord(c) < 33 or ord(c) == 127 for c in raw_url) or "\\" in raw_url:
        raise ValueError("URL tidak valid.")
    u = urlsplit(raw_url)
    if u.scheme not in ("http", "https") or not u.hostname or u.username is not None or u.port not in (None, 80, 443):
        raise ValueError("Gunakan URL HTTP/HTTPS publik.")
    try:
        ascii_host = u.hostname.encode("idna").decode()
    except UnicodeError as exc:
        raise ValueError("Hostname URL tidak valid.") from exc
    if not re.fullmatch(r"[A-Za-z0-9.-]+", ascii_host):
        raise ValueError("Hostname URL tidak valid.")


def parse_host_address(raw_addr):
    addr = raw_addr.strip()
    if not addr:
        return None, None
    if any(ord(c) < 33 or ord(c) == 127 for c in addr) or any(ch in addr for ch in ("\\", "/", "@", "?", "#")):
        raise ValueError("IP atau hostname tidak valid.")
    if ":" in addr:
        host, port_str = addr.rsplit(":", 1)
        if not host or not port_str.isdigit():
            raise ValueError("Format IP/hostname atau port tidak valid.")
        port = int(port_str)
        if port not in ALLOWED_HOST_PORTS:
            raise ValueError("Port host hanya mendukung 22, 80, 443, 8080, atau 8443.")
    else:
        host, port = addr, None
    try:
        ascii_host = host.encode("idna").decode()
    except UnicodeError as exc:
        raise ValueError("Hostname tidak valid.") from exc
    if not re.fullmatch(r"[A-Za-z0-9.-]+", ascii_host):
        raise ValueError("IP atau hostname tidak valid.")
    return ascii_host, port


def save(db, kind, form):
    fields = FIELDS[kind]
    values = {k: form.get(k, [""])[0].strip() for k in fields}
    if not values["name"]:
        raise ValueError("Nama wajib diisi.")
    if values.get("renewal"):
        values["renewal"] = date.fromisoformat(values["renewal"]).isoformat()
    if kind == "hosts":
        if values["kind"] not in ("VPS", "Shared hosting"):
            raise ValueError("Pilih jenis hosting.")
        if values.get("host_address"):
            parse_host_address(values["host_address"])
        if values.get("health_url"):
            validate_public_url(values["health_url"])
    if values.get("url"):
        validate_public_url(values["url"])

    row_id = form.get("id", [""])[0].strip()
    if row_id:
        old = db.execute(f"SELECT * FROM {kind} WHERE id=?", (row_id,)).fetchone()
        if old is None:
            raise ValueError("Data sudah dihapus.")
        if kind == "projects" and values["url"] != (old["url"] or ""):
            db.execute(
                "UPDATE projects SET status=NULL,checked=NULL,ms=NULL,http_code=NULL,ssl_days=NULL,failures=0,incident=0 WHERE id=?",
                (row_id,),
            )
        if kind == "hosts" and (
            values["host_address"] != (old["host_address"] or "")
            or values["health_url"] != (old["health_url"] or "")
        ):
            db.execute(
                "UPDATE hosts SET status=NULL,checked=NULL,ms=NULL,http_code=NULL,ssl_days=NULL,failures=0,incident=0 WHERE id=?",
                (row_id,),
            )
        db.execute(
            f"UPDATE {kind} SET " + ",".join(k + "=?" for k in fields) + " WHERE id=?",
            (*values.values(), row_id),
        )
    else:
        row_id = db.execute(
            f"INSERT INTO {kind} ({','.join(fields)}) VALUES ({','.join('?' for _ in fields)})",
            tuple(values.values()),
        ).lastrowid

    if kind == "projects":
        for asset in ("hosts", "domains"):
            db.execute(f"DELETE FROM project_{asset} WHERE project=?", (row_id,))
            valid_ids = {str(r["id"]) for r in db.execute(f"SELECT id FROM {asset}").fetchall()}
            chosen = [(row_id, i) for i in set(form.get(asset, [])) if i in valid_ids]
            db.executemany(f"INSERT INTO project_{asset} VALUES (?,?)", chosen)


def delete_record(db, table, row_id):
    db.execute(f"DELETE FROM {table} WHERE id=?", (row_id,))
    if table == "projects":
        db.execute("DELETE FROM check_logs WHERE target_type='project' AND target_id=?", (row_id,))
    elif table == "hosts":
        db.execute("DELETE FROM check_logs WHERE target_type='host' AND target_id=?", (row_id,))


def record_check(db, target_type, target_id, target_name, status, http_code, ms, ssl_days, checked_at):
    db.execute(
        """
        INSERT INTO check_logs (target_type, target_id, target_name, status, http_code, ms, ssl_days, checked_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (target_type, target_id, target_name, status, http_code, ms, ssl_days, checked_at),
    )
    db.execute(
        """
        DELETE FROM check_logs
        WHERE target_type=? AND target_id=?
          AND id NOT IN (
            SELECT id FROM check_logs
            WHERE target_type=? AND target_id=?
            ORDER BY id DESC
            LIMIT 20
          )
        """,
        (target_type, target_id, target_type, target_id),
    )


def _format_uptime(seconds):
    total_minutes = max(0, int(seconds // 60))
    days, rem_min = divmod(total_minutes, 1440)
    hours, minutes = divmod(rem_min, 60)
    if days > 0:
        return f"{days} hari {hours} jam"
    if hours > 0:
        return f"{hours} jam {minutes} menit"
    return f"{minutes} menit"


def _read_memory():
    try:
        if sys.platform.startswith("linux"):
            meminfo = {}
            with open("/proc/meminfo", encoding="utf-8") as fh:
                for line in fh:
                    key, _, rest = line.partition(":")
                    val = rest.strip().split(" ", 1)[0]
                    if val.isdigit():
                        meminfo[key] = int(val) * 1024
            total = meminfo.get("MemTotal")
            avail = meminfo.get("MemAvailable")
            if total and avail is not None:
                used = max(0, total - avail)
                return {
                    "used_gb": round(used / (1024 ** 3), 1),
                    "total_gb": round(total / (1024 ** 3), 1),
                    "pct": round((used / total) * 100),
                }
        elif sys.platform == "darwin":
            total_out = subprocess.check_output(["sysctl", "-n", "hw.memsize"], text=True, timeout=2).strip()
            total = int(total_out)
            vm_out = subprocess.check_output(["vm_stat"], text=True, timeout=2)
            page_match = re.search(r"page size of (\d+) bytes", vm_out)
            page_size = int(page_match.group(1)) if page_match else 4096
            pages = {}
            for line in vm_out.splitlines():
                m = re.match(r"^([^:]+):\s+(\d+)\.", line)
                if m:
                    pages[m.group(1).strip()] = int(m.group(2))
            used_pages = (
                pages.get("Pages active", 0)
                + pages.get("Pages wired down", 0)
                + pages.get("Pages occupied by compressor", 0)
            )
            used = min(total, used_pages * page_size)
            if total > 0:
                return {
                    "used_gb": round(used / (1024 ** 3), 1),
                    "total_gb": round(total / (1024 ** 3), 1),
                    "pct": round((used / total) * 100),
                }
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    return None


def _read_uptime():
    try:
        if sys.platform.startswith("linux"):
            with open("/proc/uptime", encoding="utf-8") as fh:
                secs = float(fh.read().split()[0])
            return _format_uptime(secs)
        if sys.platform == "darwin":
            out = subprocess.check_output(["sysctl", "-n", "kern.boottime"], text=True, timeout=2)
            m = re.search(r"sec\s*=\s*(\d+)", out)
            if m:
                return _format_uptime(time.time() - int(m.group(1)))
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    return None


def system_health():
    try:
        load = tuple(round(v, 2) for v in os.getloadavg())
    except (AttributeError, OSError):
        load = None
    try:
        usage = shutil.disk_usage("/")
        disk = {
            "used_gb": round(usage.used / (1024 ** 3), 1),
            "total_gb": round(usage.total / (1024 ** 3), 1),
            "pct": round((usage.used / usage.total) * 100) if usage.total else 0,
        }
    except OSError:
        disk = None
    return {
        "hostname": platform.node() or "unknown",
        "os": f"{platform.system()} {platform.release()}".strip(),
        "cpu_count": os.cpu_count(),
        "load": load,
        "disk": disk,
        "memory": _read_memory(),
        "uptime": _read_uptime(),
    }
