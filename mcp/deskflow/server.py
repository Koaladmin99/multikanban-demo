"""MCP « deskflow » : expose l'API de DeskFlow aux agents, avec la clé « mcp » (portée tickets:read + tickets:write).

Même rôle que le MCP officiel d'un ITSM SaaS : la clé API reste dans CE conteneur,
les agents appellent http://mcp-deskflow:8080/mcp sans aucun secret.
Pas d'outil de suppression : l'API n'en propose pas.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

from mcp.server.fastmcp import FastMCP

API = os.environ.get("DESKFLOW_URL", "http://deskflow:8080").rstrip("/")
KEY = os.environ["DESKFLOW_KEY_MCP"]

try:  # SDK récent : protection DNS-rebinding ; ici l'appelant est un conteneur, joint par son nom de service
    from mcp.server.transport_security import TransportSecuritySettings
    _security = {"transport_security": TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=["mcp-deskflow", "mcp-deskflow:8080", "localhost", "localhost:8080"],
        allowed_origins=[])}
except ImportError:
    _security = {}

mcp = FastMCP("deskflow", host="0.0.0.0", port=8080, stateless_http=True, **_security)


def call(method: str, path: str, body: dict | None = None):
    req = urllib.request.Request(API + path, method=method,
                                 data=json.dumps(body).encode() if body is not None else None)
    req.add_header("Authorization", f"Bearer {KEY}")
    req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read().decode() or "null")
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"DeskFlow {e.code} : {e.read().decode(errors='replace')[:300]}") from None


@mcp.tool()
def list_groups() -> str:
    """Groupes d'agents DeskFlow (identifiant et nom)."""
    return json.dumps(call("GET", "/api/groups"), ensure_ascii=False)


@mcp.tool()
def list_tickets(status: str = "", limit: int = 20) -> str:
    """Liste les tickets (filtre optionnel : open, in_progress, pending, resolved, closed)."""
    q = f"?limit={max(1, min(int(limit), 50))}" + (f"&status={status}" if status else "")
    return json.dumps(call("GET", "/api/tickets" + q), ensure_ascii=False)


@mcp.tool()
def get_ticket(ticket_id: int) -> str:
    """Détail d'un ticket avec tout son historique (notes, réponses, événements)."""
    return json.dumps(call("GET", f"/api/tickets/{int(ticket_id)}"), ensure_ascii=False)


@mcp.tool()
def add_note(ticket_id: int, body: str, private: bool = True) -> str:
    """Ajoute une note (privée par défaut) à un ticket. ÉCRITURE : uniquement en phase « écriture validée »."""
    return json.dumps(call("POST", f"/api/tickets/{int(ticket_id)}/notes", {"body": body, "private": private}))


@mcp.tool()
def reply_ticket(ticket_id: int, body: str) -> str:
    """Répond au demandeur (visible par lui). ÉCRITURE : uniquement en phase « écriture validée »."""
    return json.dumps(call("POST", f"/api/tickets/{int(ticket_id)}/replies", {"body": body}))


@mcp.tool()
def update_ticket(ticket_id: int, status: str = "", priority: int = 0, group_id: int = 0) -> str:
    """Change statut / priorité (1-4) / groupe d'un ticket. ÉCRITURE : uniquement en phase « écriture validée »."""
    body: dict = {}
    if status:
        body["status"] = status
    if priority:
        body["priority"] = int(priority)
    if group_id:
        body["group_id"] = int(group_id)
    return json.dumps(call("PATCH", f"/api/tickets/{int(ticket_id)}", body), ensure_ascii=False)


if __name__ == "__main__":
    mcp.run(transport="streamable-http")
