import fcntl
import ipaddress
import os
import re
import socket
import subprocess
import sys
import time
from datetime import date, datetime
from urllib.parse import urlencode, urljoin, urlsplit
from urllib.request import urlopen
from zoneinfo import ZoneInfo

from store import connect

ZONE = ZoneInfo("Asia/Jakarta")


def probe(url):
    start = time.monotonic()
    try:
        for _ in range(5):
            u = urlsplit(url)
            if u.scheme not in ("http", "https") or u.username is not None or u.port not in (None, 80, 443):
                raise ValueError
            host = (u.hostname or "").encode("idna").decode()
            if not re.fullmatch(r"[A-Za-z0-9.-]+", host):
                raise ValueError
            if any(ord(c) < 33 or ord(c) == 127 for c in url) or chr(92) in url:
                raise ValueError
            # Rebuild the authority so curl and the DNS validator use the same host.
            url = u._replace(netloc=host + (f":{u.port}" if u.port else ""), fragment="").geturl()
            port = u.port or (443 if u.scheme == "https" else 80)
            addresses = socket.getaddrinfo(host, port, socket.AF_INET, socket.SOCK_STREAM)
            ip = ipaddress.ip_address(addresses[0][4][0])
            if not ip.is_global or ip.is_multicast:
                raise ValueError
            # Pin the validated address for this hop, including TLS hostname verification.
            cmd = ["curl", "-q", "-4", "--globoff", "--noproxy", "*", "--proto", "=http,https",
                   "--resolve", f"{host}:{port}:{ip}", "--silent", "--max-time", "8",
                   "--output", "/dev/null", "--write-out", "%{http_code}\n%{redirect_url}", "--", url]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=10, check=True)
            code, redirect = result.stdout.split("\n", 1)
            if 300 <= int(code) < 400 and redirect:
                url = urljoin(url, redirect)
                continue
            return ("Online" if 200 <= int(code) < 300 else "HTTP " + code), round((time.monotonic()-start)*1000)
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    return "Gagal", None


def telegram(message):
    token, chat = os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if not token or not chat:
        return False
    try:
        with urlopen(f"https://api.telegram.org/bot{token}/sendMessage",
                     data=urlencode({"chat_id": chat, "text": message}).encode(), timeout=10) as response:
            return response.status == 200
    except OSError:
        print("Pengiriman Telegram gagal", file=sys.stderr)
        return False


def run(db):
    today = datetime.now(ZONE).date()
    for table in ("hosts", "domains"):
        for asset in db.execute(f"SELECT * FROM {table} WHERE renewal != ''").fetchall():
            days = (date.fromisoformat(asset["renewal"]) - today).days
            if days not in (30, 7, 1):
                continue
            key = f"{table}/{asset['id']}/{asset['renewal']}/{days}"
            if not db.execute("SELECT 1 FROM notices WHERE key=?", (key,)).fetchone():
                if telegram(f"H-{days} · Perpanjangan {asset['name']} pada {asset['renewal']}"):
                    with db:
                        db.execute("INSERT OR IGNORE INTO notices VALUES (?)", (key,))
    for p in db.execute("SELECT * FROM projects WHERE url != ''").fetchall():
        status, ms = probe(p["url"])
        failures = 0 if status == "Online" else p["failures"] + 1
        incident = p["incident"]
        with db:
            updated = db.execute("UPDATE projects SET status=?, ms=?, checked=?, failures=? WHERE id=? AND url=?",
                                 (status, ms, datetime.now(ZONE).strftime("%d/%m %H:%M WIB"), failures, p["id"], p["url"]))
        if not updated.rowcount:
            continue
        if failures >= 3 and not incident or failures == 0 and incident:
            hosts = ", ".join(row[0] for row in db.execute("SELECT h.name FROM hosts h JOIN project_hosts l ON l.asset=h.id WHERE l.project=?", (p["id"],)))
            if telegram(f"{p['name']} · {status} · {hosts or 'Hosting belum diisi'}\n{p['url']}"):
                with db:
                    db.execute("UPDATE projects SET incident=? WHERE id=? AND url=?", (int(failures > 0), p["id"], p["url"]))


if __name__ == "__main__":
    with open(os.getenv("MONITOR_DB", "monitor.sqlite3") + ".lock", "a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            sys.exit(0)
        run(connect())
