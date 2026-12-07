import concurrent.futures
import fcntl
import ipaddress
import os
import re
import socket
import ssl
import subprocess
import sys
import time
from datetime import date, datetime
from urllib.parse import urlencode, urljoin, urlsplit
from urllib.request import urlopen
from zoneinfo import ZoneInfo

from store import connect, parse_host_address, record_check

ZONE = ZoneInfo("Asia/Jakarta")


def check_ssl_days(host, ip, port):
    try:
        ctx = ssl.create_default_context()
        with socket.create_connection((str(ip), port), timeout=4) as sock:
            with ctx.wrap_socket(sock, server_hostname=host) as ssock:
                cert = ssock.getpeercert()
        not_after = cert.get("notAfter") if cert else None
        if not not_after:
            return None
        expiry_ts = ssl.cert_time_to_seconds(not_after)
        return int((expiry_ts - time.time()) // 86400)
    except (OSError, ValueError, ssl.SSLError):
        return None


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
            cmd = [
                "curl", "-q", "-4", "--globoff", "--noproxy", "*", "--proto", "=http,https",
                "--resolve", f"{host}:{port}:{ip}", "--silent", "--max-time", "6",
                "--output", "/dev/null", "--write-out", "%{http_code}\n%{redirect_url}", "--", url,
            ]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=8, check=True)
            code_str, redirect = result.stdout.split("\n", 1)
            code = int(code_str)
            if 300 <= code < 400 and redirect:
                url = urljoin(url, redirect)
                continue
            ms = round((time.monotonic() - start) * 1000)
            ssl_days = check_ssl_days(host, ip, port) if u.scheme == "https" else None
            status = "Online" if 200 <= code < 300 else f"HTTP {code}"
            return status, ms, code, ssl_days
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    return "Gagal", None, None, None


def probe_host(host_address, health_url):
    health_url = (health_url or "").strip()
    host_address = (host_address or "").strip()
    if health_url:
        return probe(health_url)
    if not host_address:
        return None, None, None, None
    try:
        host, explicit_port = parse_host_address(host_address)
        ports = [explicit_port] if explicit_port else [443, 80, 22]
        addresses = socket.getaddrinfo(host, ports[0], socket.AF_INET, socket.SOCK_STREAM)
        ip = ipaddress.ip_address(addresses[0][4][0])
        if not ip.is_global or ip.is_multicast:
            raise ValueError
        for port in ports:
            start = time.monotonic()
            try:
                with socket.create_connection((str(ip), port), timeout=5):
                    ms = round((time.monotonic() - start) * 1000)
                    return "Online", ms, None, None
            except OSError:
                continue
    except (OSError, ValueError):
        pass
    return "Gagal", None, None, None


def telegram(message):
    token, chat = os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if not token or not chat:
        return False
    try:
        with urlopen(
            f"https://api.telegram.org/bot{token}/sendMessage",
            data=urlencode({"chat_id": chat, "text": message}).encode(),
            timeout=10,
        ) as response:
            return response.status == 200
    except OSError:
        print("Pengiriman Telegram gagal", file=sys.stderr)
        return False


def _now_label():
    return datetime.now(ZONE).strftime("%d/%m %H:%M WIB")


def _apply_project_result(db, p, result, checked_at, notify=True):
    status, ms, http_code, ssl_days = result
    failures = 0 if status == "Online" else p["failures"] + 1
    incident = p["incident"]
    with db:
        updated = db.execute(
            "UPDATE projects SET status=?, ms=?, http_code=?, ssl_days=?, checked=?, failures=? WHERE id=? AND url=?",
            (status, ms, http_code, ssl_days, checked_at, failures, p["id"], p["url"]),
        )
        if not updated.rowcount:
            return status
        record_check(db, "project", p["id"], p["name"], status, http_code, ms, ssl_days, checked_at)
    if notify and (failures >= 3 and not incident or failures == 0 and incident):
        hosts = ", ".join(
            row[0]
            for row in db.execute(
                "SELECT h.name FROM hosts h JOIN project_hosts l ON l.asset=h.id WHERE l.project=?",
                (p["id"],),
            )
        )
        if telegram(f"{p['name']} · {status} · {hosts or 'Hosting belum diisi'}\n{p['url']}"):
            with db:
                db.execute(
                    "UPDATE projects SET incident=? WHERE id=? AND url=?",
                    (int(failures > 0), p["id"], p["url"]),
                )
    return status


def _apply_host_result(db, h, result, checked_at, notify=True):
    status, ms, http_code, ssl_days = result
    if status is None:
        return None
    failures = 0 if status == "Online" else h["failures"] + 1
    incident = h["incident"]
    with db:
        updated = db.execute(
            "UPDATE hosts SET status=?, ms=?, http_code=?, ssl_days=?, checked=?, failures=? WHERE id=?",
            (status, ms, http_code, ssl_days, checked_at, failures, h["id"]),
        )
        if not updated.rowcount:
            return status
        record_check(db, "host", h["id"], h["name"], status, http_code, ms, ssl_days, checked_at)
    if notify and (failures >= 3 and not incident or failures == 0 and incident):
        target = h["health_url"] or h["host_address"] or h["name"]
        if telegram(f"VPS/Hosting {h['name']} · {status}\n{target}"):
            with db:
                db.execute("UPDATE hosts SET incident=? WHERE id=?", (int(failures > 0), h["id"]))
    return status


def check_project(db, project_id, notify=True):
    p = db.execute("SELECT * FROM projects WHERE id=?", (project_id,)).fetchone()
    if not p or not (p["url"] or "").strip():
        return None
    result = probe(p["url"])
    return _apply_project_result(db, p, result, _now_label(), notify=notify)


def check_host(db, host_id, notify=True):
    h = db.execute("SELECT * FROM hosts WHERE id=?", (host_id,)).fetchone()
    if not h or not ((h["health_url"] or "").strip() or (h["host_address"] or "").strip()):
        return None
    result = probe_host(h["host_address"], h["health_url"])
    return _apply_host_result(db, h, result, _now_label(), notify=notify)


def run_checks(db, notify=True):
    projects = db.execute("SELECT * FROM projects WHERE url != ''").fetchall()
    hosts = db.execute(
        "SELECT * FROM hosts WHERE COALESCE(health_url, '') != '' OR COALESCE(host_address, '') != ''"
    ).fetchall()
    checked_at = _now_label()

    project_results = {}
    host_results = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        p_futures = {pool.submit(probe, p["url"]): p for p in projects}
        h_futures = {pool.submit(probe_host, h["host_address"], h["health_url"]): h for h in hosts}
        for fut, p in p_futures.items():
            project_results[p["id"]] = (p, fut.result())
        for fut, h in h_futures.items():
            host_results[h["id"]] = (h, fut.result())

    for p, res in project_results.values():
        _apply_project_result(db, p, res, checked_at, notify=notify)
    for h, res in host_results.values():
        _apply_host_result(db, h, res, checked_at, notify=notify)
    return len(project_results) + len(host_results)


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
    run_checks(db, notify=True)


if __name__ == "__main__":
    with open(os.getenv("MONITOR_DB", "monitor.sqlite3") + ".lock", "a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            sys.exit(0)
        run(connect())
