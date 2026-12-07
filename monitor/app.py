import base64
import hashlib
import hmac
import os
import sqlite3
from contextlib import closing
from datetime import date, datetime
from html import escape
from pathlib import Path
from urllib.parse import parse_qs, urlencode
from wsgiref.simple_server import make_server
from zoneinfo import ZoneInfo

from store import FIELDS, connect, save

ROOT = "/admin/projects"
LABEL = {"projects": "Project", "hosts": "Hosting", "domains": "Domain"}
CSS = Path(__file__).with_name("dashboard.css").read_text()


def e(value):
    return escape(str(value if value is not None else ""))


def link(label, **query):
    return f'<a href="{ROOT}?{e(urlencode(query))}">{e(label)}</a>'


def related(db, asset, project):
    return db.execute(f"SELECT a.* FROM {asset} a JOIN project_{asset} l ON l.asset=a.id WHERE l.project=? ORDER BY a.name", (project,)).fetchall()


def edit(db, table, key, token):
    row = db.execute(f"SELECT * FROM {table} WHERE id=?", (key,)).fetchone() if key else {}
    if row is None:
        raise ValueError("Data tidak ditemukan.")
    form = f'<input type="hidden" name="csrf" value="{token}"><input type="hidden" name="table" value="{table}"><input type="hidden" name="id" value="{e(key)}">'
    for field, label in FIELDS[table].items():
        val = row[field] if row else ""
        if field == "kind":
            control = '<select name="kind">' + ''.join(f'<option {"selected" if val == opt else ""}>{opt}</option>' for opt in ("VPS", "Shared hosting")) + '</select>'
        elif field == "notes":
            control = f'<textarea name="notes">{e(val)}</textarea>'
        else:
            typ = {"renewal": "date", "url": "url"}.get(field, "text")
            control = f'<input type="{typ}" name="{field}" value="{e(val)}" {"required" if field == "name" else ""}>'
        form += f'<label>{label}{control}</label>'
    if table == "projects":
        for asset in ("hosts", "domains"):
            selected = {r["id"] for r in related(db, asset, key)}
            options = ''.join(f'<label class="check"><input type="checkbox" name="{asset}" value="{r["id"]}" {"checked" if r["id"] in selected else ""}>{e(r["name"])}</label>' for r in db.execute(f"SELECT * FROM {asset} ORDER BY name"))
            form += f'<fieldset><legend>{LABEL[asset]}</legend>{options or "Belum ada data."}</fieldset>'
    form += '<button name="action" value="save">Simpan</button>'
    if key:
        form += '<details><summary>Hapus data</summary><p>Hubungan data ini dengan project juga akan dilepas.</p><button formnovalidate name="action" value="delete">Konfirmasi hapus</button></details>'
    return f'<h1>{("Edit" if key else "Tambah")} {LABEL[table]}</h1><form method="post" action="{ROOT}" class="editor">{form}</form>'


def dashboard(db, table, q):
    rows = []
    for r in db.execute(f"SELECT * FROM {table} ORDER BY name"):
        cells = [link(r["name"], tab=table, edit=r["id"])]
        search = [str(r[k] or "") for k in FIELDS[table]]
        if table == "projects":
            for asset in ("hosts", "domains"):
                assets = related(db, asset, r["id"])
                search.extend(a["name"] for a in assets)
                cells.append("<br>".join(link(a["name"], tab=asset, edit=a["id"]) for a in assets) or "—")
            cells += [e(r["status"] or ("Menunggu cek" if r["url"] else "Tanpa URL")), e(r["checked"] or "—"),
                      f'{r["ms"]} ms' if r["ms"] is not None else "—"]
        else:
            projects = db.execute(f"SELECT p.name,p.id FROM projects p JOIN project_{table} l ON l.project=p.id WHERE l.asset=? ORDER BY p.name", (r["id"],)).fetchall()
            search.extend(p["name"] for p in projects)
            cells += [e(r[k]) or "—" for k in list(FIELDS[table])[1:]]
            cells.append("<br>".join(link(p["name"], tab="projects", edit=p["id"]) for p in projects) or "—")
        if not q or any(q.casefold() in s.casefold() for s in search):
            rows.append("<tr>" + "".join(f"<td>{c}</td>" for c in cells) + "</tr>")
    labels = ["Project", "Hosting", "Domain", "Status website", "Terakhir dicek", "Respons"] if table == "projects" else [*FIELDS[table].values(), "Project terkait"]
    heads = "".join(f"<th>{l}</th>" for l in labels)
    empty = f'<tr><td colspan="{len(labels)}">{"Data tidak ditemukan." if q else "Belum ada " + LABEL[table].lower() + "."}</td></tr>'
    today = datetime.now(ZoneInfo("Asia/Jakarta")).date()
    due = []
    for asset in ("domains", "hosts"):
        for r in db.execute(f"SELECT * FROM {asset} WHERE renewal != ''"):
            days = (date.fromisoformat(r["renewal"]) - today).days
            if days <= 30:
                due.append((days, f'<li>{link(r["name"], tab=asset, edit=r["id"])} · {LABEL[asset]} · {e(r["renewal"])} {"(lewat jatuh tempo)" if days < 0 else ""}</li>'))
    return f"""<h1>Project Monitor</h1><section><div class="bar"><h2>{LABEL[table]}</h2>{link("Tambah " + LABEL[table], tab=table, edit="")}</div>
    <form><input type="hidden" name="tab" value="{table}"><input type="search" name="q" aria-label="Cari" placeholder="Cari project, domain, atau hosting" value="{e(q)}"><button>Cari</button></form>
    <div class="scroll"><table><thead><tr>{heads}</tr></thead><tbody>{''.join(rows) or empty}</tbody></table></div></section>
    <section><h2>Perpanjangan dalam 30 hari</h2>{'<ul>' + ''.join(item for _, item in sorted(due)) + '</ul>' if due else 'Belum ada jadwal jatuh tempo.'}</section>"""


def app(env, respond):
    def reply(status, body="", headers=()):
        respond(status, [("Content-Type", "text/html; charset=utf-8"), ("Cache-Control", "no-store"), ("X-Robots-Tag", "noindex, nofollow"), *headers])
        return [body.encode()]
    if env["PATH_INFO"] != ROOT:
        return reply("404 Not Found")
    password = os.environ["MONITOR_PASSWORD"]
    expected = "Basic " + base64.b64encode(("admin:" + password).encode()).decode()
    if not password or not hmac.compare_digest(env.get("HTTP_AUTHORIZATION", "").encode(), expected.encode()):
        return reply("401 Unauthorized", headers=[("WWW-Authenticate", 'Basic realm="NataSEO Project Monitor", charset="UTF-8"')])
    token = hmac.new(password.encode(), b"nataseo-monitor-form-v1", hashlib.sha256).hexdigest()
    with closing(connect()) as db:
        try:
            if env["REQUEST_METHOD"] == "POST":
                length = int(env.get("CONTENT_LENGTH") or 0)
                if not 0 < length <= 65536:
                    return reply("413 Payload Too Large")
                data = parse_qs(env["wsgi.input"].read(length).decode(), keep_blank_values=True)
                if not hmac.compare_digest(data.get("csrf", [""])[0].encode(), token.encode()):
                    return reply("403 Forbidden")
                table = data.get("table", [""])[0]
                if table not in FIELDS:
                    raise ValueError("Kategori tidak dikenal.")
                with db:
                    if data.get("action") == ["delete"]:
                        db.execute(f"DELETE FROM {table} WHERE id=?", (data["id"][0],))
                    else:
                        save(db, table, data)
                return reply("303 See Other", headers=[("Location", ROOT + "?tab=" + table)])
            if env["REQUEST_METHOD"] != "GET":
                return reply("405 Method Not Allowed", headers=[("Allow", "GET, POST")])
            params = parse_qs(env["QUERY_STRING"], keep_blank_values=True)
            table = params.get("tab", ["projects"])[0]
            if table not in FIELDS:
                raise ValueError("Kategori tidak dikenal.")
            body = edit(db, table, params["edit"][0], token) if "edit" in params else dashboard(db, table, params.get("q", [""])[0])
        except (ValueError, KeyError, sqlite3.IntegrityError):
            return reply("400 Bad Request", "Gagal menyimpan atau membuka data. Periksa nama unik, tanggal, URL, dan pilihan hosting/domain. " + link("Kembali"))
    nav = "".join(link(label, tab=t) for t, label in LABEL.items())
    return reply("200 OK", f'<!doctype html><html lang="id"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Project Monitor · NataSEO</title><style>{CSS}</style><header><b>NataSEO</b><nav>{nav}</nav></header><main>{body}</main></html>')


if __name__ == "__main__":
    if not os.getenv("MONITOR_PASSWORD"):
        raise SystemExit("Isi MONITOR_PASSWORD terlebih dahulu.")
    with make_server("127.0.0.1", 8765, app) as server:
        server.serve_forever()
