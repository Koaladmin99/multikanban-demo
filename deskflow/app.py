"""DeskFlow — outil de ticketing FICTIF pour la démo (remplace un ITSM SaaS).

- Interface web pour les humains (authentification basique) : liste, détail, notes, statuts.
- API REST protégée par des clés à PORTÉE LIMITÉE (une clé par client, cf. SCOPES) :
  c'est le point pédagogique « moindre privilège » de la démo.
- Réception des alertes Alertmanager : un ticket par alerte (déduplication par empreinte).

Aucune suppression n'existe, ni dans l'API ni dans l'interface.
"""
from __future__ import annotations

import html
import json
import os
import secrets
import sqlite3
import time
from contextlib import closing
from typing import Optional

from fastapi import Depends, FastAPI, Form, Header, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials

DB = os.environ.get("DESKFLOW_DB", "/data/deskflow.db")
PUBLIC_URL = os.environ.get("DESKFLOW_PUBLIC_URL", "http://localhost:8090").rstrip("/")
UI_USER = os.environ.get("DESKFLOW_UI_USER", "technicien")
UI_PASSWORD = os.environ.get("DESKFLOW_UI_PASSWORD", "")

# Une clé = un client = des droits minimaux. Les valeurs viennent de l'environnement (secrets).
SCOPES = {
    "mcp":          {"key": os.environ.get("DESKFLOW_KEY_MCP", ""),          "author": "Agent IA (via MCP)",
                     "scopes": {"tickets:read", "tickets:write"}},
    "alertmanager": {"key": os.environ.get("DESKFLOW_KEY_ALERTMANAGER", ""), "author": "Supervision",
                     "scopes": {"alerts:ingest"}},
    "bridge":       {"key": os.environ.get("DESKFLOW_KEY_BRIDGE", ""),       "author": "Pont Multica",
                     "scopes": {"tickets:read", "tickets:link"}},
}
STATUSES = {"open": "Ouvert", "in_progress": "En cours", "pending": "En attente",
            "resolved": "Résolu", "closed": "Fermé"}
PRIORITIES = {1: "Basse", 2: "Moyenne", 3: "Haute", 4: "Urgente"}
GROUPS = {1: "Infrastructure", 2: "Applicatif", 3: "Helpdesk"}

app = FastAPI(title="DeskFlow (fictif)", docs_url=None, redoc_url=None)
basic = HTTPBasic()


# --------------------------------------------------------------------------- base
def db() -> sqlite3.Connection:
    con = sqlite3.connect(DB, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    return con


def init_db() -> None:
    os.makedirs(os.path.dirname(DB), exist_ok=True)
    with closing(db()) as con, con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS tickets(
          id INTEGER PRIMARY KEY AUTOINCREMENT, subject TEXT NOT NULL, description TEXT NOT NULL,
          status TEXT NOT NULL DEFAULT 'open', priority INTEGER NOT NULL DEFAULT 2,
          group_id INTEGER NOT NULL DEFAULT 1, source TEXT NOT NULL DEFAULT 'portal',
          fingerprint TEXT, multica_issue TEXT, created_at REAL NOT NULL, updated_at REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS entries(
          id INTEGER PRIMARY KEY AUTOINCREMENT, ticket_id INTEGER NOT NULL REFERENCES tickets(id),
          kind TEXT NOT NULL, private INTEGER NOT NULL DEFAULT 1, author TEXT NOT NULL,
          body TEXT NOT NULL, created_at REAL NOT NULL);
        """)


@app.on_event("startup")
def _startup() -> None:
    init_db()


def ticket_dict(row: sqlite3.Row, con: sqlite3.Connection, with_entries: bool = False) -> dict:
    t = dict(row)
    t["status_label"] = STATUSES.get(t["status"], t["status"])
    t["priority_label"] = PRIORITIES.get(t["priority"], str(t["priority"]))
    t["group"] = GROUPS.get(t["group_id"], str(t["group_id"]))
    t["url"] = f"{PUBLIC_URL}/tickets/{t['id']}"
    if with_entries:
        t["entries"] = [dict(e) for e in con.execute(
            "SELECT kind, private, author, body, created_at FROM entries WHERE ticket_id=? ORDER BY id", (t["id"],))]
    return t


def get_ticket_row(con, tid: int) -> sqlite3.Row:
    row = con.execute("SELECT * FROM tickets WHERE id=?", (tid,)).fetchone()
    if not row:
        raise HTTPException(404, "ticket inconnu")
    return row


def add_entry(con, tid: int, kind: str, author: str, body: str, private: bool = True) -> None:
    now = time.time()
    con.execute("INSERT INTO entries(ticket_id, kind, private, author, body, created_at) VALUES(?,?,?,?,?,?)",
                (tid, kind, int(private), author, body, now))
    con.execute("UPDATE tickets SET updated_at=? WHERE id=?", (now, tid))


# --------------------------------------------------------------------------- authentification API
def client(scope: str):
    """Dépendance FastAPI : vérifie la clé (Authorization: Bearer <clé>) ET sa portée."""
    def check(authorization: str = Header(default="")) -> dict:
        key = authorization.removeprefix("Bearer ").strip()
        for name, c in SCOPES.items():
            if c["key"] and secrets.compare_digest(key, c["key"]):
                if scope not in c["scopes"]:
                    raise HTTPException(403, f"la clé « {name} » n'a pas la portée {scope}")
                return {"name": name, **c}
        raise HTTPException(401, "clé API absente ou invalide")
    return check


def human(creds: HTTPBasicCredentials = Depends(basic)) -> str:
    ok = UI_PASSWORD and secrets.compare_digest(creds.username, UI_USER) \
        and secrets.compare_digest(creds.password, UI_PASSWORD)
    if not ok:
        raise HTTPException(401, "identifiants invalides", headers={"WWW-Authenticate": "Basic"})
    return creds.username


# --------------------------------------------------------------------------- API
@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/groups")
def api_groups(_=Depends(client("tickets:read"))) -> list:
    return [{"id": k, "name": v} for k, v in GROUPS.items()]


@app.get("/api/tickets")
def api_list(status: str = "", unlinked: bool = False, limit: int = 50, _=Depends(client("tickets:read"))) -> list:
    q, args = "SELECT * FROM tickets WHERE 1=1", []
    if status:
        q += " AND status=?"; args.append(status)
    if unlinked:
        q += " AND multica_issue IS NULL"
    q += " ORDER BY id DESC LIMIT ?"; args.append(max(1, min(limit, 200)))
    with closing(db()) as con:
        return [ticket_dict(r, con) for r in con.execute(q, args)]


@app.get("/api/tickets/{tid}")
def api_get(tid: int, _=Depends(client("tickets:read"))) -> dict:
    with closing(db()) as con:
        return ticket_dict(get_ticket_row(con, tid), con, with_entries=True)


@app.post("/api/tickets/{tid}/notes")
async def api_note(tid: int, request: Request, c=Depends(client("tickets:write"))) -> dict:
    body = await request.json()
    text = (body.get("body") or "").strip()
    if not text:
        raise HTTPException(400, "body requis")
    with closing(db()) as con, con:
        get_ticket_row(con, tid)
        add_entry(con, tid, "note", c["author"], text, private=bool(body.get("private", True)))
    return {"ok": True}


@app.post("/api/tickets/{tid}/replies")
async def api_reply(tid: int, request: Request, c=Depends(client("tickets:write"))) -> dict:
    body = await request.json()
    text = (body.get("body") or "").strip()
    if not text:
        raise HTTPException(400, "body requis")
    with closing(db()) as con, con:
        get_ticket_row(con, tid)
        add_entry(con, tid, "reply", c["author"], text, private=False)
    return {"ok": True}


@app.patch("/api/tickets/{tid}")
async def api_update(tid: int, request: Request, c=Depends(client("tickets:write"))) -> dict:
    body = await request.json()
    changes = []
    with closing(db()) as con, con:
        row = get_ticket_row(con, tid)
        if "status" in body:
            if body["status"] not in STATUSES:
                raise HTTPException(400, f"statut inconnu : {sorted(STATUSES)}")
            con.execute("UPDATE tickets SET status=? WHERE id=?", (body["status"], tid))
            changes.append(f"statut {STATUSES[row['status']]} → {STATUSES[body['status']]}")
        if "priority" in body:
            if int(body["priority"]) not in PRIORITIES:
                raise HTTPException(400, f"priorité inconnue : {sorted(PRIORITIES)}")
            con.execute("UPDATE tickets SET priority=? WHERE id=?", (int(body["priority"]), tid))
            changes.append(f"priorité → {PRIORITIES[int(body['priority'])]}")
        if "group_id" in body:
            if int(body["group_id"]) not in GROUPS:
                raise HTTPException(400, f"groupe inconnu : {sorted(GROUPS)}")
            con.execute("UPDATE tickets SET group_id=? WHERE id=?", (int(body["group_id"]), tid))
            changes.append(f"groupe → {GROUPS[int(body['group_id'])]}")
        if not changes:
            raise HTTPException(400, "rien à modifier (status, priority, group_id)")
        add_entry(con, tid, "system", c["author"], " ; ".join(changes))
    return {"ok": True, "changes": changes}


@app.put("/api/tickets/{tid}/link")
async def api_link(tid: int, request: Request, c=Depends(client("tickets:link"))) -> dict:
    ref = ((await request.json()).get("multica_issue") or "").strip()
    if not ref:
        raise HTTPException(400, "multica_issue requis")
    with closing(db()) as con, con:
        get_ticket_row(con, tid)
        con.execute("UPDATE tickets SET multica_issue=? WHERE id=?", (ref, tid))
        add_entry(con, tid, "system", c["author"], f"Pris en charge par l'équipe d'agents (ticket Multica {ref})")
    return {"ok": True}


@app.post("/api/alertmanager")
async def api_alerts(request: Request, c=Depends(client("alerts:ingest"))) -> dict:
    """Webhook Alertmanager : 1 ticket par alerte active (empreinte), note à la résolution."""
    payload = await request.json()
    created = 0
    with closing(db()) as con, con:
        for a in payload.get("alerts", []):
            fp, labels, ann = a.get("fingerprint"), a.get("labels", {}), a.get("annotations", {})
            open_t = con.execute("SELECT id FROM tickets WHERE fingerprint=? AND status NOT IN ('resolved','closed')",
                                 (fp,)).fetchone()
            if a.get("status") == "resolved":
                if open_t:
                    add_entry(con, open_t["id"], "system", c["author"], "Alerte résolue côté supervision.")
                continue
            if open_t:
                continue  # déjà un ticket ouvert pour cette alerte
            sev = labels.get("severity", "warning")
            prio = {"critical": 4, "warning": 3}.get(sev, 2)
            subject = f"[Alerte] {labels.get('alertname', 'Alerte')} sur {labels.get('instance', labels.get('job', '?'))}"
            desc = "\n".join([ann.get("summary", ""), ann.get("description", ""), "",
                              "Étiquettes : " + json.dumps(labels, ensure_ascii=False),
                              f"Début : {a.get('startsAt', '?')}"]).strip()
            now = time.time()
            cur = con.execute("INSERT INTO tickets(subject, description, priority, group_id, source, fingerprint, "
                              "created_at, updated_at) VALUES(?,?,?,?,?,?,?,?)",
                              (subject, desc, prio, 1, "alert", fp, now, now))
            add_entry(con, cur.lastrowid, "system", c["author"], "Ticket créé automatiquement par la supervision.")
            created += 1
    return {"ok": True, "created": created}


# --------------------------------------------------------------------------- interface humaine
CSS = """body{font-family:system-ui,sans-serif;max-width:980px;margin:2rem auto;padding:0 1rem;color:#1d2330}
a{color:#2457c5;text-decoration:none}table{width:100%;border-collapse:collapse}td,th{padding:.45rem;border-bottom:1px solid #e3e6ee;text-align:left}
.badge{padding:.1rem .45rem;border-radius:.4rem;background:#eef1f7;font-size:.85em}.p4,.p3{background:#fde8e8}
.entry{border-left:3px solid #c9d2e3;padding:.3rem .8rem;margin:.6rem 0}.reply{border-color:#2f9e6e}.system{border-color:#aaa;color:#555}
textarea{width:100%;min-height:5rem}header{display:flex;justify-content:space-between;align-items:center}"""


def page(title: str, body: str) -> HTMLResponse:
    return HTMLResponse(f"<!doctype html><html lang=fr><head><meta charset=utf-8><title>{html.escape(title)}</title>"
                        f"<style>{CSS}</style></head><body><header><h1><a href='/'>DeskFlow</a></h1>"
                        f"<small>outil de ticketing fictif — démo</small></header>{body}</body></html>")


def fmt(ts: float) -> str:
    return time.strftime("%d/%m %H:%M", time.localtime(ts))


@app.get("/", response_class=HTMLResponse)
def ui_list(user: str = Depends(human)):
    with closing(db()) as con:
        rows = [ticket_dict(r, con) for r in con.execute("SELECT * FROM tickets ORDER BY id DESC LIMIT 200")]
    lines = "".join(
        f"<tr><td>#{t['id']}</td><td><a href='/tickets/{t['id']}'>{html.escape(t['subject'])}</a></td>"
        f"<td><span class='badge'>{t['status_label']}</span></td><td><span class='badge p{t['priority']}'>"
        f"{t['priority_label']}</span></td><td>{t['group']}</td><td>{html.escape(t['multica_issue'] or '—')}</td>"
        f"<td>{fmt(t['updated_at'])}</td></tr>" for t in rows)
    return page("Tickets", "<p><a href='/new'>+ Nouveau ticket</a></p><table><tr><th>#</th><th>Sujet</th><th>Statut</th>"
                f"<th>Priorité</th><th>Groupe</th><th>Multica</th><th>Mis à jour</th></tr>{lines}</table>")


@app.get("/new", response_class=HTMLResponse)
def ui_new_form(user: str = Depends(human)):
    groups = "".join(f"<option value={k}>{v}</option>" for k, v in GROUPS.items())
    return page("Nouveau ticket", f"""<h2>Nouveau ticket</h2><form method=post action='/new'>
      <p><input name=subject placeholder='Sujet' required style='width:100%'></p>
      <p><textarea name=description placeholder='Description' required></textarea></p>
      <p>Groupe <select name=group_id>{groups}</select> Priorité <select name=priority>
      {''.join(f'<option value={k} {"selected" if k == 2 else ""}>{v}</option>' for k, v in PRIORITIES.items())}</select></p>
      <button>Créer</button></form>""")


@app.post("/new")
def ui_new(subject: str = Form(...), description: str = Form(...), group_id: int = Form(1),
           priority: int = Form(2), user: str = Depends(human)):
    now = time.time()
    with closing(db()) as con, con:
        cur = con.execute("INSERT INTO tickets(subject, description, priority, group_id, source, created_at, updated_at) "
                          "VALUES(?,?,?,?,?,?,?)", (subject, description, priority, group_id, "portal", now, now))
        add_entry(con, cur.lastrowid, "system", user, "Ticket créé depuis le portail.")
    return RedirectResponse(f"/tickets/{cur.lastrowid}", status_code=303)


@app.get("/tickets/{tid}", response_class=HTMLResponse)
def ui_ticket(tid: int, user: str = Depends(human)):
    with closing(db()) as con:
        t = ticket_dict(get_ticket_row(con, tid), con, with_entries=True)
    entries = "".join(
        f"<div class='entry {e['kind']}'><small><b>{html.escape(e['author'])}</b> · {fmt(e['created_at'])} · "
        f"{ {'note': 'note privée' if e['private'] else 'note', 'reply': 'réponse au demandeur', 'system': 'système'}[e['kind']] }"
        f"</small><div>{html.escape(e['body']).replace(chr(10), '<br>')}</div></div>" for e in t["entries"])
    statuses = "".join(f"<option value={k} {'selected' if k == t['status'] else ''}>{v}</option>" for k, v in STATUSES.items())
    return page(t["subject"], f"""<h2>#{t['id']} {html.escape(t['subject'])}</h2>
      <p><span class=badge>{t['status_label']}</span> <span class='badge p{t['priority']}'>{t['priority_label']}</span>
      <span class=badge>{t['group']}</span> <span class=badge>source : {t['source']}</span>
      <span class=badge>Multica : {html.escape(t['multica_issue'] or '—')}</span></p>
      <pre style='white-space:pre-wrap;background:#f6f7fb;padding:.8rem'>{html.escape(t['description'])}</pre>
      <h3>Historique</h3>{entries or '<p>Aucune entrée.</p>'}
      <h3>Intervenir</h3><form method=post action='/tickets/{tid}/act'>
      <p><textarea name=body placeholder='Note privée (laisser vide pour ne changer que le statut)'></textarea></p>
      <p>Statut <select name=status>{statuses}</select> <button>Enregistrer</button></p></form>""")


@app.post("/tickets/{tid}/act")
def ui_act(tid: int, body: str = Form(""), status: str = Form(...), user: str = Depends(human)):
    with closing(db()) as con, con:
        row = get_ticket_row(con, tid)
        if body.strip():
            add_entry(con, tid, "note", user, body.strip())
        if status in STATUSES and status != row["status"]:
            con.execute("UPDATE tickets SET status=? WHERE id=?", (status, tid))
            add_entry(con, tid, "system", user, f"statut {STATUSES[row['status']]} → {STATUSES[status]}")
    return RedirectResponse(f"/tickets/{tid}", status_code=303)
