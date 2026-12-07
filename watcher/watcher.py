#!/usr/bin/env python3
"""watcher — niveau 3 (détection) de la règle « seul le Manager assigne ».

Toutes les WATCHER_INTERVAL secondes, parcourt les tickets mis à jour et leur
historique (actions `created` et `assignee_changed`). Toute action faite par un
AGENT autre que le Manager est une violation :
  - alert  : commentaire d'alerte sur le ticket + log
  - revert : idem + désassignation du ticket (sans relancer d'agent)
"""
from __future__ import annotations

import datetime as dt
import json
import os
import subprocess
import sys
import time
from pathlib import Path

MODE = os.environ.get("WATCHER_MODE", "alert")
INTERVAL = int(os.environ.get("WATCHER_INTERVAL", "30"))
TOKEN_FILE = Path("/run/multica-secret/token")
STATE_FILE = Path("/run/multica-state/state.json")
SEEN: set[str] = set()


def log(msg: str) -> None:
    print(f"[watcher] {msg}", flush=True)


def cli(*args: str, stdin: str | None = None, check: bool = True) -> str:
    p = subprocess.run(["multica", *args], input=stdin if stdin is not None else "", capture_output=True, text=True, timeout=90,
                       env={**os.environ, "MULTICA_WORKSPACE_ID": WS})
    if check and p.returncode != 0:
        raise RuntimeError((p.stderr or p.stdout).strip()[:300])
    return p.stdout.strip()


def as_list(data) -> list:
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for v in data.values():
            if isinstance(v, list):
                return v
    return []


def wait_for(path: Path) -> None:
    while not (path.exists() and path.read_text().strip()):
        log(f"attente de {path} (multica-init)…")
        time.sleep(15)


wait_for(TOKEN_FILE)
wait_for(STATE_FILE)
STATE = json.loads(STATE_FILE.read_text())
WS = STATE["workspace_id"]
MANAGER_ID = STATE["agents"]["manager"]["id"]

if subprocess.run(["multica", "auth", "status"], capture_output=True).returncode != 0:
    subprocess.run(["multica", "login", "--server-url", os.environ["MULTICA_SERVER_URL"],
                    f"--token={TOKEN_FILE.read_text().strip()}"], check=True, capture_output=True)
log(f"actif — mode={MODE}, intervalle={INTERVAL}s, Manager={MANAGER_ID}")

since = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(minutes=10)).strftime("%Y-%m-%dT%H:%M:%SZ")
while True:
    now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        issues = as_list(json.loads(cli("issue", "list", "--updated-since", since, "--limit", "100",
                                        "--output", "json") or "[]"))
        for issue in issues:
            ref = issue.get("identifier") or issue.get("id")
            raw = cli("issue", "timeline", issue["id"], "--action", "created,assignee_changed",
                      "--since", since, "--output", "json", check=False) or "[]"
            for ev in as_list(json.loads(raw)):
                if ev.get("id") in SEEN:
                    continue
                SEEN.add(ev.get("id"))
                if ev.get("actor_type") == "agent" and ev.get("actor_id") != MANAGER_ID:
                    who = ev.get("actor_name") or ev.get("actor_id")
                    log(f"VIOLATION {ref} : {ev.get('action')} par l'agent {who}")
                    msg = (f"⚠️ [watcher] Action « {ev.get('action')} » effectuée par l'agent **{who}**. "
                           "Seul le Manager crée et assigne des tickets ; les agents ne font que commenter.")
                    if MODE == "revert" and ev.get("action") == "assignee_changed":
                        cli("issue", "assign", issue["id"], "--unassign", "--no-start", check=False)
                        msg += " L'assignation a été annulée."
                    cli("issue", "comment", "add", issue["id"], "--content-stdin", stdin=msg, check=False)
        since = now
    except Exception as exc:  # on continue : un watcher ne doit pas tomber
        log(f"erreur : {exc}")
    time.sleep(INTERVAL)
