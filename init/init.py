#!/usr/bin/env python3
"""multica-init — initialisation automatisée de la plateforme (démo multikanban).

Chaque phase correspond à une étape de la procédure manuelle du README :

  P1 ↔ étape 1   attendre backend + Mailpit
  P2 ↔ étapes 2-3 connexion admin (code lu dans Mailpit) + création du workspace
  P3 ↔ étape 4   invitation des comptes de service
  P4 ↔ étapes 5-6 connexion des comptes de service, acceptation, création des jetons
  P5 ↔ étape 7   attente des runtimes (ils se connectent seuls avec leur jeton)
  P6 ↔ étape 8   skills de protocole, agents, squad, concurrence

Ré-exécutable : chaque phase vérifie d'abord si son travail est déjà fait.
⚠ P2/P4 utilisent l'API interne (non documentée) de Multica (dont PATCH /api/me) ; tout le reste passe par le CLI officiel.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

# --------------------------------------------------------------------------- config
E = os.environ.get
BACKEND = E("MULTICA_SERVER_URL", "http://backend:8080").rstrip("/")
MAILPIT = E("MAILPIT_URL", "http://mailpit:8025").rstrip("/")
ADMIN_EMAIL = E("ADMIN_EMAIL") or sys.exit("ADMIN_EMAIL manquant")
WS_NAME = E("WORKSPACE_NAME", "Démo - Agents IA")
WS_SLUG = E("WORKSPACE_SLUG", "demo-agents")
WS_PREFIX = E("WORKSPACE_ISSUE_PREFIX", "DEMO")
SECRETS = Path("/secrets")
CONFIG = Path("/config")
RUNTIME_UID = int(E("RUNTIME_UID", "10001"))
PAT_DAYS = int(E("RUNTIME_PAT_DAYS", "90"))

SERVICE_ACCOUNTS = {  # rôle -> email du compte de service
    "manager": E("SVC_MANAGER_EMAIL", "svc-manager@example.com"),
    "complex": E("SVC_COMPLEX_EMAIL", "svc-complex@example.com"),
    "simple": E("SVC_SIMPLE_EMAIL", "svc-simple@example.com"),
    "watcher": E("SVC_WATCHER_EMAIL", "svc-watcher@example.com"),
    "bridge": E("SVC_BRIDGE_EMAIL", "svc-bridge@example.com"),   # pont ticketing → Multica
}
RUNTIME_ROLES = ("manager", "complex", "simple")

# Fournisseur de modèle choisi pour chaque agent (assistant scripts/setup.py) → moteur Multica et identifiant de modèle
MANAGER_PROVIDER = E("MANAGER_PROVIDER", "anthropic")
COMPLEX_PROVIDER = E("COMPLEX_PROVIDER", "anthropic")
SIMPLE_PROVIDER = E("SIMPLE_PROVIDER", "ollama")
OPENCODE_PREFIX = {"google": "google", "openai": "openai", "openrouter": "openrouter",
                   "anthropic": "anthropic", "ollama": "ollama"}
PROVIDER = {"manager": "hermes",
            "complex": "claude" if COMPLEX_PROVIDER == "anthropic" else "opencode",
            "simple": "opencode"}


def opencode_model(provider: str, model: str) -> str:
    """OpenCode attend « fournisseur/modèle » (ex. google/gemini-2.5-pro, ollama/qwen3:1.7b)."""
    return f"{OPENCODE_PREFIX[provider]}/{model}"

AGENTS = {
    "manager": {"name": E("MANAGER_AGENT_NAME", "Manager"),
                "model": E("MANAGER_MODEL", "claude-sonnet-4-6"),
                "instructions": "manager.md", "concurrency": 1,
                "skills": ["protocole-delegation", "protocole-retex", "protocole-ecriture-itsm"]},
    "complex": {"name": E("COMPLEX_AGENT_NAME", "Agent Complexe"),
                "model": (E("COMPLEX_MODEL", "claude-sonnet-4-6") if COMPLEX_PROVIDER == "anthropic"
                          else opencode_model(COMPLEX_PROVIDER, E("COMPLEX_MODEL", ""))),
                "instructions": "complex.md", "concurrency": int(E("COMPLEX_MAX_CONCURRENCY", "3")),
                "skills": ["protocole-feedback-agent", "protocole-ecriture-itsm",
                           "conventions-deskflow"]},
    "simple": {"name": E("SIMPLE_AGENT_NAME", "Agent Simple"),
               "model": opencode_model(SIMPLE_PROVIDER, E("SIMPLE_MODEL", "qwen3:1.7b")),
               "instructions": "simple.md", "concurrency": 1,
               "skills": ["protocole-feedback-agent"]},
}
SQUAD_NAME = E("SQUAD_NAME", "Squad Run")


def log(phase: str, step: str, msg: str) -> None:
    print(f"[{phase} ↔ étape {step}] {msg}", flush=True)


# --------------------------------------------------------------------------- HTTP
def http(method: str, url: str, token: str | None = None, body=None, ok=(200, 201, 204)):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Accept", "application/json")
    if data is not None:
        req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read().decode() or "null"
            return r.status, json.loads(raw) if raw.strip()[:1] in "[{n" else raw
    except urllib.error.HTTPError as e:
        raw = e.read().decode(errors="replace")
        return e.code, raw
    except (urllib.error.URLError, OSError) as e:  # service pas encore démarré
        return 0, str(e)


def api(method: str, path: str, token: str | None = None, body=None):
    return http(method, BACKEND + path, token, body)


# --------------------------------------------------------------------------- Mailpit
def mailpit_messages(email: str) -> list[dict]:
    q = urllib.parse.quote(f'to:"{email}" subject:"verification code"')
    status, data = http("GET", f"{MAILPIT}/api/v1/search?query={q}&limit=10")
    return (data or {}).get("messages", []) if status == 200 and isinstance(data, dict) else []


def mailpit_delete(ids: list[str]) -> None:
    if ids:
        http("DELETE", f"{MAILPIT}/api/v1/messages", body={"IDs": ids})


def login_with_email_code(email: str) -> str:
    """Étapes manuelles 2 et 5 : demander un code, le lire dans Mailpit, le valider → JWT."""
    mailpit_delete([m["ID"] for m in mailpit_messages(email)])
    status, data = api("POST", "/auth/send-code", body={"email": email})
    if status not in (200, 201):
        raise RuntimeError(f"send-code {email} → {status} {data}")
    for _ in range(30):
        time.sleep(2)
        msgs = mailpit_messages(email)
        if msgs:
            st, msg = http("GET", f"{MAILPIT}/api/v1/message/{msgs[0]['ID']}")
            text = (msg.get("Text") or "") + " " + re.sub(r"<[^>]+>", " ", msg.get("HTML") or "")
            m = re.search(r"\b(\d{6})\b", text)
            if m:
                mailpit_delete([x["ID"] for x in msgs])
                st, res = api("POST", "/auth/verify-code", body={"email": email, "code": m.group(1)})
                if st == 200 and isinstance(res, dict) and res.get("token"):
                    return res["token"]
                raise RuntimeError(f"verify-code {email} → {st} {res}")
    raise RuntimeError(f"aucun code reçu dans Mailpit pour {email} (SMTP_HOST=mailpit ?)")


# --------------------------------------------------------------------------- CLI
def cli(profile: str, *args: str, stdin: str | None = None, check: bool = True, ws: str | None = None):
    env = {**os.environ, "MULTICA_SERVER_URL": BACKEND, "HOME": "/root"}
    env.pop("MULTICA_TOKEN", None)
    if ws:
        env["MULTICA_WORKSPACE_ID"] = ws
    cmd = ["multica", "--profile", profile, *args]
    p = subprocess.run(cmd, input=stdin if stdin is not None else "", capture_output=True, text=True, timeout=120, env=env)
    if check and p.returncode != 0:
        raise RuntimeError(f"`multica {' '.join(a if not a.startswith('--token=') else '--token=***' for a in args[:4])}` "
                           f"→ {(p.stderr or p.stdout).strip()[:400]}")
    return p


def cli_json(profile: str, *args: str, ws: str | None = None):
    out = cli(profile, *args, ws=ws).stdout.strip()
    return json.loads(out) if out else None


def as_list(data) -> list:
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for v in data.values():
            if isinstance(v, list):
                return v
    return []


def cli_login(profile: str, token: str) -> None:
    cli(profile, "login", "--server-url", BACKEND, f"--token={token}")


# --------------------------------------------------------------------------- secrets
def write_secret(role: str, token: str) -> None:
    d = SECRETS / role
    d.mkdir(parents=True, exist_ok=True)
    f = d / "token"
    f.write_text(token)
    os.chown(d, RUNTIME_UID, RUNTIME_UID)
    os.chown(f, RUNTIME_UID, RUNTIME_UID)
    os.chmod(d, 0o700)
    os.chmod(f, 0o400)


def read_secret(role: str) -> str | None:
    f = SECRETS / role / "token"
    return f.read_text().strip() if f.exists() and f.read_text().strip() else None


def token_valid(token: str) -> bool:
    status, _ = api("GET", "/api/workspaces", token)
    return status == 200


def rename_service_account(role: str, token: str) -> None:
    """Nom explicite dans Multica pour ne pas confondre le compte technique avec l'agent (API interne ⚠)."""
    st, _ = api("PATCH", "/api/me", token, {"name": f"⚙ Compte technique – {role}"})
    log("P4", "5", f"compte {role} renommé « ⚙ Compte technique – {role} » ({st})")


# --------------------------------------------------------------------------- phases
def p1_wait() -> None:
    log("P1", "1", f"attente du backend ({BACKEND}) et de Mailpit…")
    for _ in range(120):
        b, _ = http("GET", BACKEND + "/readyz")
        m, _ = http("GET", MAILPIT + "/api/v1/info")
        if b == 200 and m == 200:
            log("P1", "1", "backend et Mailpit prêts")
            return
        time.sleep(5)
    sys.exit("backend/Mailpit indisponibles après 10 min")


def p2_admin_workspace() -> tuple[str, str]:
    log("P2", "2", f"connexion de l'admin {ADMIN_EMAIL} (code lu dans Mailpit)")
    jwt = login_with_email_code(ADMIN_EMAIL)
    _, wss = api("GET", "/api/workspaces", jwt)
    ws = next((w for w in as_list(wss) if w.get("slug") == WS_SLUG), None)
    if ws:
        log("P2", "3", f"workspace « {WS_NAME} » déjà présent ({ws['id']})")
    else:
        st, ws = api("POST", "/api/workspaces", jwt,
                     {"name": WS_NAME, "slug": WS_SLUG, "issue_prefix": WS_PREFIX,
                      "description": "Démo plateforme d'agents IA (Manager Hermes + agents)"})
        if st not in (200, 201):
            raise RuntimeError(f"création workspace → {st} {ws}")
        log("P2", "3", f"workspace « {WS_NAME} » créé ({ws['id']})")
    return jwt, ws["id"]


def p3_invite(jwt: str, ws: str) -> None:
    for role, email in SERVICE_ACCOUNTS.items():
        st, res = api("POST", f"/api/workspaces/{ws}/members", jwt, {"email": email, "role": "member"})
        if st in (200, 201):
            log("P3", "4", f"{email} invité (rôle member)")
        elif st == 409:
            log("P3", "4", f"{email} déjà membre ou invité")
        else:
            raise RuntimeError(f"invitation {email} → {st} {res}")


def p4_tokens(ws: str) -> None:
    for role, email in SERVICE_ACCOUNTS.items():
        existing = read_secret(role)
        if existing and token_valid(existing):
            log("P4", "5-6", f"{email} : jeton existant valide, conservé (renouvelé par Multica)")
            rename_service_account(role, existing)
            continue
        log("P4", "5", f"{email} : connexion (code lu dans Mailpit)")
        jwt = login_with_email_code(email)
        _, invs = api("GET", "/api/invitations", jwt)
        for inv in as_list(invs):
            if inv.get("workspace_id") == ws and inv.get("status") in (None, "pending"):
                st, res = api("POST", f"/api/invitations/{inv['id']}/accept", jwt)
                log("P4", "5", f"{email} : invitation acceptée ({st})")
        st, pat = api("POST", "/api/tokens", jwt, {"name": f"runtime-{role}", "expires_in_days": PAT_DAYS})
        if st not in (200, 201) or not isinstance(pat, dict) or not pat.get("token"):
            raise RuntimeError(f"création jeton {email} → {st} {pat}")
        write_secret(role, pat["token"])
        rename_service_account(role, pat["token"])
        log("P4", "6", f"{email} : jeton {PAT_DAYS} j créé → data/secrets/{role}/token")


def p5_wait_runtimes(ws: str) -> dict[str, str]:
    runtimes: dict[str, str] = {}
    for role in RUNTIME_ROLES:
        cli_login(f"init-{role}", read_secret(role))
    log("P5", "7", "attente des 3 runtimes en ligne (premier build : plusieurs minutes)…")
    deadline = time.time() + 900
    while time.time() < deadline and len(runtimes) < len(RUNTIME_ROLES):
        for role in RUNTIME_ROLES:
            if role in runtimes:
                continue
            for rt in as_list(cli_json(f"init-{role}", "runtime", "list", "--output", "json", ws=ws)):
                if rt.get("provider") == PROVIDER[role] and rt.get("status") == "online":
                    runtimes[role] = rt["id"]
                    log("P5", "7", f"runtime-{role} en ligne ({PROVIDER[role]}, {rt['id']})")
                    break
        if len(runtimes) < len(RUNTIME_ROLES):
            time.sleep(10)
    missing = set(RUNTIME_ROLES) - set(runtimes)
    if missing:
        sys.exit(f"runtimes hors ligne : {missing} — voir `docker compose logs runtime-<role>`")
    return runtimes


def skill_meta(path: Path) -> tuple[str, str]:
    text = path.read_text()
    name = re.search(r"^name:\s*(.+)$", text, re.M)
    desc = re.search(r"^description:\s*(.+)$", text, re.M)
    return (name.group(1).strip() if name else path.parent.name,
            desc.group(1).strip() if desc else "")


def p6_configure(ws: str, admin_profile: str, runtimes: dict[str, str]) -> dict:
    state: dict = {"workspace_id": ws, "agents": {}, "skills": {}}

    # Skills de protocole → banque Multica (source de vérité, modifiable par un humain)
    existing = {s.get("name"): s.get("id") for s in as_list(cli_json(admin_profile, "skill", "list", "--output", "json", ws=ws))}
    for skill_md in sorted((CONFIG / "skills").glob("*/SKILL.md")):
        name, desc = skill_meta(skill_md)
        if name in existing:
            log("P6", "8", f"skill « {name} » déjà dans la banque")
            state["skills"][name] = existing[name]
            current = (cli_json(admin_profile, "skill", "get", existing[name], "--with-content", "--output", "json", ws=ws) or {}).get("content")
            if (current or "").strip() != skill_md.read_text().strip():
                cli(admin_profile, "skill", "update", existing[name], "--content-file", str(skill_md), ws=ws)
                log("P6", "8", f"skill « {name} » resynchronisée depuis config/skills/{skill_md.parent.name}")
            continue
        res = cli_json(admin_profile, "skill", "create", "--name", name, "--description", desc,
                       "--content-file", str(skill_md), "--output", "json", ws=ws)
        state["skills"][name] = res.get("id")
        log("P6", "8", f"skill « {name} » ajoutée à la banque")

    # Agents : chacun créé par le compte de service qui possède le runtime
    for role, a in AGENTS.items():
        profile = f"init-{role}"
        found = next((x for x in as_list(cli_json(profile, "agent", "list", "--output", "json", ws=ws))
                      if x.get("name") == a["name"]), None)
        if found:
            agent_id = found["id"]
            log("P6", "8", f"agent « {a['name']} » déjà présent")
            wanted = (CONFIG / "agents" / a["instructions"]).read_text()
            current_agent = cli_json(profile, "agent", "get", agent_id, "--output", "json", ws=ws) or {}
            if (current_agent.get("instructions") or "").strip() != wanted.strip():
                cli(profile, "agent", "update", agent_id, "--instructions", wanted, ws=ws)
                log("P6", "8", f"instructions de « {a['name']} » resynchronisées depuis config/agents/{a['instructions']}")
            if current_agent.get("runtime_id") and current_agent.get("runtime_id") != runtimes[role]:
                # Fournisseur changé dans l'assistant → moteur différent (ex. Claude Code → OpenCode)
                p_rt = cli(profile, "agent", "update", agent_id, "--runtime-id", runtimes[role], check=False, ws=ws)
                log("P6", "8", f"« {a['name']} » déplacé sur le moteur {PROVIDER[role]}"
                    + ("" if p_rt.returncode == 0 else f" — REFUSÉ ({p_rt.stderr.strip()[:120]}) : `make reset` puis relancer"))
            if current_agent.get("model") and current_agent.get("model") != a["model"]:
                p_upd = cli(profile, "agent", "update", agent_id, "--model", a["model"], check=False, ws=ws)
                log("P6", "8", f"modèle de « {a['name']} » : {current_agent.get('model')} → {a['model']}"
                    + ("" if p_upd.returncode == 0 else f" (refusé : {p_upd.stderr.strip()[:120]})"))
        else:
            args = ["agent", "create", "--name", a["name"], "--runtime-id", runtimes[role],
                    "--instructions", (CONFIG / "agents" / a["instructions"]).read_text(),
                    "--description", f"Démo multikanban — {role}",
                    "--max-concurrent-tasks", str(a["concurrency"]),
                    "--permission-mode", "public_to", "--public-to-workspace", "--output", "json"]
            p = cli(profile, *args, "--model", a["model"], check=False, ws=ws)
            if p.returncode != 0:  # modèle refusé par le catalogue du runtime → défaut du runtime
                log("P6", "8", f"modèle {a['model']} refusé ({p.stderr.strip()[:120]}), défaut du runtime utilisé")
                p = cli(profile, *args, ws=ws)
            agent_id = json.loads(p.stdout)["id"]
            log("P6", "8", f"agent « {a['name']} » créé sur runtime-{role}")
        state["agents"][role] = {"id": agent_id, "name": a["name"]}
        skill_ids = [state["skills"][s] for s in a["skills"] if state["skills"].get(s)]
        if skill_ids:
            cli(admin_profile, "agent", "skills", "set", agent_id, "--skill-ids", ",".join(skill_ids), ws=ws)
            log("P6", "8", f"skills liées à « {a['name']} » : {', '.join(a['skills'])}")

    # Connecteurs MCP : bibliothèque du workspace + attribution par agent (administrable dans l'UI)
    state["mcp"] = p6_mcp_library(ws, admin_profile, state)

    # Concurrence du runtime Manager : 1 (mémoire Hermes)
    cli("init-manager", "runtime", "concurrency", runtimes["manager"], "1", ws=ws, check=False)

    # Squad : le Manager est leader, les agents d'exécution sont membres
    squads = as_list(cli_json(admin_profile, "squad", "list", "--output", "json", ws=ws))
    squad = next((s for s in squads if s.get("name") == SQUAD_NAME), None)
    if not squad:
        squad = cli_json(admin_profile, "squad", "create", "--name", SQUAD_NAME,
                         "--leader", state["agents"]["manager"]["id"],
                         "--description", "Le Manager interprète et délègue ; les agents exécutent et commentent.",
                         "--output", "json", ws=ws)
        log("P6", "8", f"squad « {SQUAD_NAME} » créée (leader : Manager)")
    for role in ("complex", "simple"):
        cli(admin_profile, "squad", "member", "add", squad["id"], "--member-id", state["agents"][role]["id"],
            "--type", "agent", ws=ws, check=False)
    state["squad_id"] = squad["id"]
    log("P6", "8", "membres de la squad : Agent Complexe, Agent Simple")
    return state


def p6_mcp_library(ws: str, admin_profile: str, state: dict) -> dict:
    """Étape manuelle 8 : Settings → MCP (bibliothèque) puis Agent → MCP (attribution).
    Source : config/mcp/library.json ({nom: {"assign_to": [rôles], "config": {...}}}).
    Les entrées ne contiennent que des URL internes : les secrets restent dans les conteneurs MCP."""
    library = json.loads((CONFIG / "mcp" / "library.json").read_text())
    existing = {m.get("name"): m.get("id")
                for m in as_list(cli_json(admin_profile, "workspace", "mcp", "list", "--output", "json", ws=ws))}
    ids: dict[str, str] = {}
    for name, entry in library.items():
        if name in existing:
            ids[name] = existing[name]
            log("P6", "8", f"MCP « {name} » déjà dans la bibliothèque")
        else:
            cfg = Path(f"/tmp/mcp-{name}.json")
            cfg.write_text(json.dumps(entry["config"]))
            res = cli_json(admin_profile, "workspace", "mcp", "add", name,
                           "--server-config-file", str(cfg), "--output", "json", ws=ws)
            cfg.unlink(missing_ok=True)
            if isinstance(res, list):  # `workspace mcp add` renvoie une liste d'un élément
                res = res[0] if res else {}
            ids[name] = (res or {}).get("id") or next(
                (m.get("id") for m in as_list(cli_json(admin_profile, "workspace", "mcp", "list", "--output", "json", ws=ws))
                 if m.get("name") == name), None)
            log("P6", "8", f"MCP « {name} » ajouté à la bibliothèque du workspace")
        for role in entry.get("assign_to", []):
            agent = state["agents"].get(role)
            if agent and ids.get(name):
                cli(admin_profile, "agent", "mcp", "add", agent["id"], ids[name], ws=ws)  # no-op si déjà attribué
                log("P6", "8", f"MCP « {name} » attribué à « {agent['name']} »")
    return ids


def main() -> None:
    p1_wait()
    jwt, ws = p2_admin_workspace()
    p3_invite(jwt, ws)
    p4_tokens(ws)
    runtimes = p5_wait_runtimes(ws)

    # Jeton admin temporaire (1 jour) pour le CLI, révoqué en fin d'init
    st, pat = api("POST", "/api/tokens", jwt, {"name": "multica-init (temporaire)", "expires_in_days": 1})
    admin_profile = "init-admin"
    try:
        cli_login(admin_profile, pat["token"])
        state = p6_configure(ws, admin_profile, runtimes)
    finally:
        if isinstance(pat, dict) and pat.get("id"):
            api("DELETE", f"/api/tokens/{pat['id']}", jwt)
        shutil.rmtree(f"/root/.multica/profiles/{admin_profile}", ignore_errors=True)

    sdir = SECRETS / "state"
    sdir.mkdir(parents=True, exist_ok=True)
    (sdir / "state.json").write_text(json.dumps(state, indent=2))
    os.chmod(sdir / "state.json", 0o444)
    log("FIN", "-", "plateforme initialisée — http://localhost:3000 (codes de connexion : http://localhost:8025)")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # message lisible + code retour non nul
        print(f"[ERREUR] {exc}", file=sys.stderr, flush=True)
        sys.exit(1)
