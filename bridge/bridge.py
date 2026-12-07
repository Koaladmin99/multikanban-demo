#!/usr/bin/env python3
"""bridge — pont DeskFlow → Multica.

Toutes les BRIDGE_INTERVAL secondes : chaque ticket DeskFlow ouvert et pas encore pris en charge
devient un ticket Multica assigné au MANAGER, qui décidera quoi déléguer.

Droits minimaux :
  - DeskFlow : clé « bridge » = tickets:read + tickets:link (ne peut ni commenter ni changer un statut) ;
  - Multica  : compte de service « bridge » (membre), qui ne fait que créer le ticket pour le Manager.
"""
from __future__ import annotations

import json
import os
import subprocess
import time
import urllib.request
from pathlib import Path

API = os.environ.get("DESKFLOW_URL", "http://deskflow:8080").rstrip("/")
KEY = os.environ["DESKFLOW_KEY_BRIDGE"]
INTERVAL = int(os.environ.get("BRIDGE_INTERVAL", "20"))
TOKEN_FILE = Path("/run/multica-secret/token")
STATE_FILE = Path("/run/multica-state/state.json")
PRIO = {4: "urgent", 3: "high", 2: "medium", 1: "low"}


def log(msg: str) -> None:
    print(f"[bridge] {msg}", flush=True)


def deskflow(method: str, path: str, body: dict | None = None):
    req = urllib.request.Request(API + path, method=method,
                                 data=json.dumps(body).encode() if body is not None else None)
    req.add_header("Authorization", f"Bearer {KEY}")
    req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode() or "null")


def wait_for(path: Path) -> None:
    while not (path.exists() and path.read_text().strip()):
        log(f"attente de {path} (multica-init)…")
        time.sleep(15)


wait_for(TOKEN_FILE)
wait_for(STATE_FILE)
STATE = json.loads(STATE_FILE.read_text())
ENV = {**os.environ, "MULTICA_WORKSPACE_ID": STATE["workspace_id"]}
MANAGER_ID = STATE["agents"]["manager"]["id"]

if subprocess.run(["multica", "auth", "status"], capture_output=True).returncode != 0:
    subprocess.run(["multica", "login", "--server-url", os.environ["MULTICA_SERVER_URL"],
                    f"--token={TOKEN_FILE.read_text().strip()}"], check=True, capture_output=True)
log(f"actif — intervalle {INTERVAL}s, tickets confiés au Manager ({MANAGER_ID})")

while True:
    try:
        for t in deskflow("GET", "/api/tickets?status=open&unlinked=true"):
            desc = (f"Ticket DeskFlow **#{t['id']}** ({t['url']}) — source : {t['source']}, "
                    f"priorité : {t['priority_label']}, groupe : {t['group']}.\n\n"
                    f"{t['description']}\n\n"
                    "Analyse ce ticket et délègue selon `protocole-delegation`. "
                    "Toute écriture dans DeskFlow suit `protocole-ecriture-itsm`.")
            p = subprocess.run(["multica", "issue", "create", "--title", f"[DeskFlow #{t['id']}] {t['subject']}"[:200],
                                "--description-stdin", "--assignee-id", MANAGER_ID,
                                "--priority", PRIO.get(t["priority"], "medium"), "--output", "json"],
                               input=desc, capture_output=True, text=True, timeout=90, env=ENV)
            if p.returncode != 0:
                log(f"#{t['id']} : création Multica refusée : {(p.stderr or p.stdout).strip()[:200]}")
                continue
            issue = json.loads(p.stdout)
            ref = issue.get("identifier") or issue.get("id")
            deskflow("PUT", f"/api/tickets/{t['id']}/link", {"multica_issue": ref})
            log(f"DeskFlow #{t['id']} → Multica {ref} (assigné au Manager)")
    except Exception as exc:  # le pont ne doit pas tomber
        log(f"erreur : {exc}")
    time.sleep(INTERVAL)
