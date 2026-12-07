"""MCP "multica-manager" : la SEULE voie d'action du Manager Hermes.

Expose un sous-ensemble strict du CLI Multica, exécuté avec le jeton de la tâche
(MULTICA_TOKEN) injecté par le daemon :
  lecture  : list_agents, list_issues, get_issue, list_comments
  écriture : create_issue, assign_issue, set_status, add_comment
  (assignation : agents uniquement, résolus par identifiant — jamais un membre/compte de service)

Aucune autre commande n'est atteignable : pas de shell, arguments validés,
contenus longs passés par stdin.
"""
from __future__ import annotations

import json
import os
import re
import subprocess

from mcp.server.fastmcp import FastMCP

MULTICA = os.environ.get("MULTICA_CLI", "/usr/local/bin/multica")
ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
STATUSES = {"backlog", "todo", "in_progress", "in_review", "done", "blocked", "cancelled"}
PRIORITIES = {"urgent", "high", "medium", "low", "none"}

mcp = FastMCP("multica-manager")


def _env() -> dict:
    keep = ("MULTICA_TOKEN", "MULTICA_SERVER_URL", "MULTICA_WORKSPACE_ID",
            "MULTICA_TASK_ID", "MULTICA_AGENT_ID", "HOME", "PATH")
    env = {k: os.environ[k] for k in keep if os.environ.get(k)}
    env.setdefault("PATH", "/usr/local/bin:/usr/bin:/bin")
    return env


def _run(args: list[str], stdin: str | None = None) -> str:
    # stdin explicite : sans cela le CLI hériterait du flux stdio du protocole MCP.
    proc = subprocess.run([MULTICA, *args], input=stdin if stdin is not None else "",
                          capture_output=True, text=True, timeout=90, env=_env())
    if proc.returncode != 0:
        raise RuntimeError(f"multica {args[0]} {args[1] if len(args) > 1 else ''}: "
                           f"{(proc.stderr or proc.stdout).strip()[:500]}")
    return proc.stdout.strip()


def _id(value: str, what: str = "identifiant") -> str:
    value = (value or "").strip()
    if not ID_RE.match(value):
        raise ValueError(f"{what} invalide : {value!r}")
    return value


def _name(value: str) -> str:
    value = (value or "").strip()
    if not value or len(value) > 120 or value.startswith("-") or "\n" in value:
        raise ValueError(f"nom invalide : {value!r}")
    return value


def _agent_id(name: str) -> str:
    """Résout un NOM D'AGENT exact (casse ignorée) en identifiant. Refuse membres et comptes de service."""
    data = json.loads(_run(["agent", "list", "--output", "json"]) or "[]")
    agents = data if isinstance(data, list) else next((v for v in data.values() if isinstance(v, list)), [])
    wanted = _name(name).casefold()
    hits = [a for a in agents if (a.get("name") or "").casefold() == wanted and not a.get("archived_at")]
    if len(hits) != 1:
        raise ValueError(f"agent inconnu : {name!r} — agents disponibles : "
                         + ", ".join(sorted(a.get("name", "?") for a in agents)))
    return hits[0]["id"]


# ----------------------------------------------------------------- lecture
@mcp.tool()
def list_agents() -> str:
    """Liste les agents du workspace (nom, id) pour choisir à qui assigner."""
    return _run(["agent", "list", "--output", "json"])


@mcp.tool()
def list_issues(status: str = "", assignee: str = "", limit: int = 20) -> str:
    """Liste les tickets (filtre optionnel par statut ou assigné)."""
    args = ["issue", "list", "--output", "json", "--limit", str(max(1, min(int(limit), 50)))]
    if status:
        if status not in STATUSES:
            raise ValueError(f"statut inconnu ; valeurs : {sorted(STATUSES)}")
        args += ["--status", status]
    if assignee:
        args += ["--assignee", _name(assignee)]
    return _run(args)


@mcp.tool()
def get_issue(issue_id: str) -> str:
    """Détail d'un ticket (ex. LKIN-12 ou UUID)."""
    return _run(["issue", "get", _id(issue_id, "ticket"), "--output", "json"])


@mcp.tool()
def list_comments(issue_id: str, recent: int = 20) -> str:
    """Derniers commentaires d'un ticket (feedbacks des agents)."""
    return _run(["issue", "comment", "list", _id(issue_id, "ticket"),
                 "--recent", str(max(1, min(int(recent), 50))), "--output", "json"])


# ----------------------------------------------------------------- écriture
@mcp.tool()
def create_issue(title: str, description: str, parent_issue_id: str = "",
                 assignee: str = "", priority: str = "") -> str:
    """Crée un ticket d'instruction pour un agent (sous-ticket si parent fourni).
    `assignee` = nom exact d'un AGENT (cf. list_agents). La description suit la skill 'protocole-delegation'."""
    title = (title or "").strip()
    if not title or len(title) > 200:
        raise ValueError("titre requis (≤ 200 caractères)")
    args = ["issue", "create", "--title", title, "--description-stdin", "--output", "json"]
    if parent_issue_id:
        args += ["--parent", _id(parent_issue_id, "ticket parent")]
    if assignee:
        args += ["--assignee-id", _agent_id(assignee)]
    if priority:
        if priority not in PRIORITIES:
            raise ValueError(f"priorité inconnue ; valeurs : {sorted(PRIORITIES)}")
        args += ["--priority", priority]
    return _run(args, stdin=description or "")


@mcp.tool()
def assign_issue(issue_id: str, assignee: str) -> str:
    """Assigne un ticket à un AGENT (nom exact, cf. list_agents). Les humains se sollicitent par commentaire."""
    return _run(["issue", "assign", _id(issue_id, "ticket"), "--to-id", _agent_id(assignee), "--output", "json"])


@mcp.tool()
def set_status(issue_id: str, status: str) -> str:
    """Change le statut d'un ticket (suivi)."""
    if status not in STATUSES:
        raise ValueError(f"statut inconnu ; valeurs : {sorted(STATUSES)}")
    return _run(["issue", "status", _id(issue_id, "ticket"), status, "--no-start", "--output", "json"])


@mcp.tool()
def add_comment(issue_id: str, content: str, parent_comment_id: str = "") -> str:
    """Ajoute un commentaire (synthèse, consigne complémentaire, réponse à l'humain).
    Run déclenché par un commentaire : `parent_comment_id` OBLIGATOIRE = id du fil déclencheur
    (fourni dans les instructions de la tâche) — Multica refuse sinon un commentaire racine."""
    if not (content or "").strip():
        raise ValueError("contenu requis")
    args = ["issue", "comment", "add", _id(issue_id, "ticket"), "--content-stdin", "--output", "json"]
    if parent_comment_id:
        args += ["--parent", _id(parent_comment_id, "commentaire parent")]
    return _run(args, stdin=content)


if __name__ == "__main__":
    mcp.run()
