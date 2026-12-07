#!/usr/bin/env python3
"""Assistant de configuration graphique de la démo (bibliothèque standard Python uniquement).

    make setup   (ou make demo)       → conteneur « setup », interface sur http://127.0.0.1:8765
    python3 scripts/setup.py          → même interface, lancée directement sur le poste

Il permet, sans éditer de fichier :
  1. de générer les secrets internes de la plateforme (une seule fois) ;
  2. de renseigner VOS accès aux fournisseurs de modèles (Anthropic, Google Gemini, OpenAI, OpenRouter),
     de les tester, et pour Anthropic de se connecter avec un abonnement Claude (OAuth, comme le CLI Claude Code) ;
  3. de choisir, pour chaque agent, son fournisseur et son modèle.

Fichiers écrits (tous ignorés par Git) :
  .env                  configuration et secrets internes
  secrets/models.env    vos clés et jetons d'accès aux modèles
"""
from __future__ import annotations

import html
import json
import os
import re
import secrets
import select
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

IN_CONTAINER = os.environ.get("SETUP_IN_CONTAINER") == "1"
ROOT = Path(os.environ.get("SETUP_ROOT") or Path(__file__).resolve().parent.parent)
ENV = ROOT / ".env"
EXAMPLE = ROOT / ".env.example"
MODELS_ENV = ROOT / "secrets" / "models.env"
PORT = int(os.environ.get("SETUP_PORT", "8765"))
BIND = "0.0.0.0" if IN_CONTAINER else "127.0.0.1"   # en conteneur : publié sur 127.0.0.1 par Compose
STOP = threading.Event()

INTERNAL_SECRETS = ["POSTGRES_PASSWORD", "JWT_SECRET", "DESKFLOW_UI_PASSWORD", "DESKFLOW_KEY_MCP",
                    "DESKFLOW_KEY_ALERTMANAGER", "DESKFLOW_KEY_BRIDGE", "GRAFANA_ADMIN_PASSWORD",
                    "MCP_GRAFANA_PASSWORD"]

# Fournisseurs : variable(s) d'environnement écrites dans secrets/models.env et modèles proposés par défaut.
PROVIDERS = {
    "anthropic":  {"label": "Anthropic (Claude)", "vars": ["ANTHROPIC_API_KEY"],
                   "models": ["claude-sonnet-4-6", "claude-opus-4-6", "claude-haiku-4-5"]},
    "google":     {"label": "Google Gemini", "vars": ["GEMINI_API_KEY", "GOOGLE_API_KEY", "GOOGLE_GENERATIVE_AI_API_KEY"],
                   "models": ["gemini-2.5-pro", "gemini-2.5-flash"]},
    "openai":     {"label": "OpenAI (GPT)", "vars": ["OPENAI_API_KEY"],
                   "models": ["gpt-5", "gpt-5-mini"]},
    "openrouter": {"label": "OpenRouter (tous fournisseurs)", "vars": ["OPENROUTER_API_KEY"],
                   "models": ["anthropic/claude-sonnet-4.5", "google/gemini-2.5-pro", "openai/gpt-5"]},
    "ollama":     {"label": "Ollama (local, sans compte)", "vars": [],
                   "models": ["qwen3:1.7b", "qwen3:4b"]},
}
# Fournisseurs possibles par agent
AGENT_PROVIDERS = {
    "MANAGER": ["anthropic", "google", "openai", "openrouter"],
    "COMPLEX": ["anthropic", "google", "openai", "openrouter"],
    "SIMPLE":  ["ollama", "anthropic", "google", "openai", "openrouter"],
}
AGENT_LABELS = {"MANAGER": "Manager (Hermes)", "COMPLEX": "Agent Complexe", "SIMPLE": "Agent Simple"}


# --------------------------------------------------------------------------- fichiers
def read_env(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    if path.exists():
        for line in path.read_text().splitlines():
            m = re.match(r"^([A-Z0-9_]+)=(.*)$", line)
            if m:
                out[m.group(1)] = re.sub(r"\s+#.*$", "", m.group(2)).strip()
    return out


def write_env(updates: dict[str, str]) -> None:
    """Met à jour .env en conservant ses commentaires ; ajoute les variables absentes à la fin."""
    lines = ENV.read_text().splitlines() if ENV.exists() else EXAMPLE.read_text().splitlines()
    seen = set()
    for i, line in enumerate(lines):
        m = re.match(r"^([A-Z0-9_]+)=(.*)$", line)
        if m and m.group(1) in updates:
            comment = re.search(r"\s+#.*$", m.group(2))
            lines[i] = f"{m.group(1)}={updates[m.group(1)]}" + (f"   {comment.group(0).strip()}" if comment else "")
            seen.add(m.group(1))
    lines += [f"{k}={v}" for k, v in updates.items() if k not in seen]
    ENV.write_text("\n".join(lines) + "\n")
    ENV.chmod(0o600)


def ensure_env() -> list[str]:
    """Crée .env et génère les secrets internes manquants. Renvoie la liste des secrets générés."""
    current = read_env(ENV) if ENV.exists() else {}
    if not ENV.exists():
        ENV.write_text(EXAMPLE.read_text())
    missing = {k: secrets.token_hex(24) for k in INTERNAL_SECRETS if not current.get(k)}
    if missing:
        write_env(missing)
    return sorted(missing)


def read_keys() -> dict[str, str]:
    return read_env(MODELS_ENV)


def write_keys(keys: dict[str, str]) -> None:
    MODELS_ENV.parent.mkdir(exist_ok=True)
    MODELS_ENV.parent.chmod(0o700)
    MODELS_ENV.write_text("".join(f"{k}={v}\n" for k, v in sorted(keys.items()) if v))
    MODELS_ENV.chmod(0o600)


# --------------------------------------------------------------------------- test des clés
def http_json(url: str, headers: dict[str, str]) -> tuple[int, object]:
    req = urllib.request.Request(url, headers={"User-Agent": "multikanban-setup", **headers})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status, json.loads(r.read().decode() or "null")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode(errors="replace")[:300]
    except Exception as e:  # réseau, proxy, DNS…
        return 0, str(e)


def test_key(provider: str, key: str) -> dict:
    """Vérifie la clé auprès du fournisseur et renvoie quelques modèles disponibles."""
    if not key:
        return {"ok": False, "msg": "clé vide"}
    if provider == "anthropic":
        if key.startswith("sk-ant-oat"):
            return {"ok": True, "msg": "jeton d'abonnement : vérifié au premier usage par l'agent", "models": []}
        st, data = http_json("https://api.anthropic.com/v1/models?limit=50",
                             {"x-api-key": key, "anthropic-version": "2023-06-01"})
        ids = [m["id"] for m in data.get("data", [])] if isinstance(data, dict) else []
    elif provider == "google":
        st, data = http_json("https://generativelanguage.googleapis.com/v1beta/models?pageSize=100&key="
                             + urllib.parse.quote(key), {})
        ids = [m["name"].removeprefix("models/") for m in data.get("models", [])
               if "generateContent" in m.get("supportedGenerationMethods", [])] if isinstance(data, dict) else []
    elif provider == "openai":
        st, data = http_json("https://api.openai.com/v1/models", {"Authorization": f"Bearer {key}"})
        ids = sorted(m["id"] for m in data.get("data", []) if m["id"].startswith(("gpt", "o"))) if isinstance(data, dict) else []
    elif provider == "openrouter":
        st, data = http_json("https://openrouter.ai/api/v1/key", {"Authorization": f"Bearer {key}"})
        ids = []
    else:
        return {"ok": True, "msg": "aucune clé nécessaire", "models": []}
    if st == 200:
        return {"ok": True, "msg": "clé valide", "models": ids[:60]}
    return {"ok": False, "msg": f"refusée ({st}) : {str(data)[:160]}"}


# --------------------------------------------------------------------------- connexion OAuth Claude
OAUTH = {"state": "idle", "log": "", "url": "", "token": "", "fd": None, "proc": None}
ANSI = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b\][^\x07]*\x07")


def oauth_worker() -> None:
    """Construit l'image de l'Agent Complexe puis lance `claude setup-token` dans un pseudo-terminal."""
    try:
        if IN_CONTAINER:  # le CLI Claude Code est installé dans l'image de l'assistant
            cmd = ["claude", "setup-token"]
        else:             # lancé sur le poste : on passe par l'image de l'Agent Complexe
            OAUTH.update(state="build", log="Construction de l'image de l'Agent Complexe (première fois : quelques minutes)…\n")
            b = subprocess.run(["docker", "compose", "build", "runtime-complex"], cwd=ROOT,
                               capture_output=True, text=True)
            if b.returncode != 0:
                OAUTH.update(state="error", log=OAUTH["log"] + b.stderr[-1500:])
                return
            cmd = ["docker", "compose", "run", "--rm", "--no-deps", "--entrypoint", "claude",
                   "runtime-complex", "setup-token"]
        OAUTH.update(state="login", log=OAUTH["log"] + "Démarrage de la connexion…\n")
        import pty  # Linux, macOS, WSL et conteneur
        pid, fd = pty.fork()
        if pid == 0:
            os.chdir(ROOT)
            os.execvp(cmd[0], cmd)
        OAUTH["fd"] = fd
        buf = ""
        while True:
            r, _, _ = select.select([fd], [], [], 1)
            if r:
                try:
                    chunk = os.read(fd, 4096).decode(errors="replace")
                except OSError:
                    break
                if not chunk:
                    break
                buf += ANSI.sub("", chunk)
                OAUTH["log"] = OAUTH["log"][-4000:] + ANSI.sub("", chunk)
                url = re.search(r"https://\S+oauth\S+", buf.replace("\n", "").replace("\r", ""))
                if url and not OAUTH["url"]:
                    OAUTH.update(url=url.group(0), state="code")
                tok = re.search(r"sk-ant-oat[0-9A-Za-z_\-]+", buf.replace("\n", "").replace("\r", ""))
                if tok:
                    OAUTH.update(token=tok.group(0), state="done")
            if os.waitpid(pid, os.WNOHANG)[0] != 0:
                break
        if OAUTH["state"] != "done":
            OAUTH["state"] = "error"
    except Exception as e:
        OAUTH.update(state="error", log=OAUTH["log"] + f"\n{e}")


def give_back_ownership() -> None:
    """En conteneur (root), redonne les fichiers écrits au propriétaire du dossier du projet."""
    if not IN_CONTAINER:
        return
    st = ROOT.stat()
    for p in (ENV, MODELS_ENV.parent, MODELS_ENV):
        if p.exists():
            os.chown(p, st.st_uid, st.st_gid)


# --------------------------------------------------------------------------- page
def page() -> str:
    env, keys = read_env(ENV), read_keys()

    def opt(values, current, labels=None):
        return "".join(f"<option value='{v}' {'selected' if v == current else ''}>"
                       f"{html.escape((labels or {}).get(v, v))}</option>" for v in values)

    prov_blocks = ""
    for p in ("anthropic", "google", "openai", "openrouter"):
        var = PROVIDERS[p]["vars"][0]
        val = keys.get(var) or (keys.get("CLAUDE_CODE_OAUTH_TOKEN", "") if p == "anthropic" else "")
        extra = ("<p class=hint>Abonnement Claude (Pro/Max) : <button type=button onclick='oauth()'>Se connecter avec "
                 "mon compte Claude</button> <span id=oauth-status></span></p><pre id=oauth-log></pre>"
                 "<p id=oauth-code style='display:none'>Code affiché après connexion : <input id=code> "
                 "<button type=button onclick='sendCode()'>Envoyer</button></p>") if p == "anthropic" else ""
        hint = {"google": "Clé gratuite sur aistudio.google.com/apikey (quotas limités en offre gratuite).",
                "openai": "Clé sur platform.openai.com/api-keys (l'abonnement ChatGPT ne donne pas de clé API).",
                "openrouter": "Une clé donne accès à de nombreux modèles (openrouter.ai/keys)."}.get(p, "Clé API (console.anthropic.com) ou jeton d'abonnement sk-ant-oat…")
        prov_blocks += f"""<fieldset><legend>{PROVIDERS[p]['label']}</legend>
          <p><input type=password name=key_{p} value="{html.escape(val)}" placeholder="clé ou jeton" style="width:70%">
          <button type=button onclick="testKey('{p}')">Tester</button> <span id=test_{p}></span></p>
          <p class=hint>{hint}</p>{extra}</fieldset>"""

    agent_blocks = ""
    for a, provs in AGENT_PROVIDERS.items():
        cur_p = env.get(f"{a}_PROVIDER") or provs[0]
        cur_m = env.get(f"{a}_MODEL") or PROVIDERS[cur_p]["models"][0]
        agent_blocks += f"""<tr><td>{AGENT_LABELS[a]}</td>
          <td><select name={a}_PROVIDER onchange="fillModels('{a}')">{opt(provs, cur_p, {k: v['label'] for k, v in PROVIDERS.items()})}</select></td>
          <td><input name={a}_MODEL value="{html.escape(cur_m)}" list=models_{a} style="width:95%"><datalist id=models_{a}></datalist></td></tr>"""

    return f"""<!doctype html><html lang=fr><head><meta charset=utf-8><title>Configuration de la démo</title><style>
body{{font-family:system-ui,sans-serif;max-width:900px;margin:2rem auto;padding:0 1rem;color:#1d2330}}
fieldset{{border:1px solid #d6dbe6;border-radius:.5rem;margin:.8rem 0;padding:.4rem 1rem}}legend{{font-weight:600}}
.hint{{color:#5b6475;font-size:.9em;margin:.2rem 0}}table{{width:100%;border-collapse:collapse}}td,th{{padding:.4rem;text-align:left}}
.ok{{color:#1e8e4e}}.ko{{color:#c62828}}pre{{background:#f6f7fb;max-height:9rem;overflow:auto;font-size:.8em}}
button{{cursor:pointer}}#result{{white-space:pre-wrap;background:#eef8f1;padding:.8rem;display:none}}</style></head><body>
<h1>Configuration de la démo</h1>
<p>Vos accès restent sur ce poste : ils sont écrits dans <code>secrets/models.env</code>, ignoré par Git.
Utilisez <b>votre</b> compte ; ne partagez jamais une clé ou un jeton.</p>
<form id=f onsubmit="save(event)">
<h2>1. Accès aux fournisseurs</h2><p class=hint>Ne renseignez que ceux que vous utilisez.</p>
{prov_blocks}
<h2>2. Fournisseur et modèle de chaque agent</h2>
<table><tr><th>Agent</th><th>Fournisseur</th><th>Modèle</th></tr>{agent_blocks}</table>
<p class=hint>Agent Complexe : Claude Code avec Anthropic, OpenCode avec les autres fournisseurs.
Agent Simple : « Ollama » le garde sans internet ; un fournisseur en ligne lui ouvre l'accès internet.</p>
<h2>3. Enregistrer</h2><p><button>Enregistrer la configuration</button></p></form>
<div id=result></div>
<script>
const MODELS = {json.dumps({k: v["models"] for k, v in PROVIDERS.items()})};
function fillModels(a) {{
  const p = document.querySelector(`[name=${{a}}_PROVIDER]`).value, dl = document.getElementById('models_'+a);
  dl.innerHTML = (MODELS[p]||[]).map(m => `<option value="${{m}}">`).join('');
  const inp = document.querySelector(`[name=${{a}}_MODEL]`); if (!(MODELS[p]||[]).includes(inp.value)) inp.value = (MODELS[p]||[''])[0];
}}
['MANAGER','COMPLEX','SIMPLE'].forEach(a => {{ const p=document.querySelector(`[name=${{a}}_PROVIDER]`).value;
  document.getElementById('models_'+a).innerHTML=(MODELS[p]||[]).map(m=>`<option value="${{m}}">`).join(''); }});
async function post(url, body) {{ const r = await fetch(url, {{method:'POST', headers:{{'Content-Type':'application/json'}}, body: JSON.stringify(body)}}); return r.json(); }}
async function testKey(p) {{
  const el = document.getElementById('test_'+p); el.textContent = '…';
  const r = await post('/test', {{provider:p, key: document.querySelector(`[name=key_${{p}}]`).value}});
  el.className = r.ok ? 'ok' : 'ko'; el.textContent = r.msg;
  if (r.models && r.models.length) {{ MODELS[p] = r.models; ['MANAGER','COMPLEX','SIMPLE'].forEach(a => {{
    if (document.querySelector(`[name=${{a}}_PROVIDER]`).value === p)
      document.getElementById('models_'+a).innerHTML = r.models.map(m=>`<option value="${{m}}">`).join(''); }}); }}
}}
async function oauth() {{ await post('/oauth/start', {{}}); poll(); }}
async function poll() {{
  const r = await (await fetch('/oauth/status')).json();
  document.getElementById('oauth-status').textContent = {{build:'construction de l\\'image…', login:'démarrage…',
    code:'ouvrez le lien, connectez-vous, puis collez le code ci-dessous', done:'✔ jeton obtenu', error:'échec (voir le journal)'}}[r.state]||'';
  document.getElementById('oauth-log').textContent = r.log;
  if (r.url) {{ document.getElementById('oauth-code').style.display='block';
    if (!window._opened) {{ window._opened = 1; window.open(r.url, '_blank'); }} }}
  if (r.state === 'done') {{ document.querySelector('[name=key_anthropic]').value = r.token; return; }}
  if (r.state !== 'error') setTimeout(poll, 1500);
}}
async function sendCode() {{ await post('/oauth/code', {{code: document.getElementById('code').value}}); }}
async function save(e) {{
  e.preventDefault(); const data = Object.fromEntries(new FormData(document.getElementById('f')));
  const r = await post('/save', data); const el = document.getElementById('result');
  el.style.display='block'; el.className = r.ok ? '' : 'ko'; el.textContent = r.msg; el.scrollIntoView();
}}
</script></body></html>"""


# --------------------------------------------------------------------------- enregistrement
def save(data: dict) -> dict:
    errors = []
    keys = read_keys()
    for p in ("anthropic", "google", "openai", "openrouter"):
        val = (data.get(f"key_{p}") or "").strip()
        for var in PROVIDERS[p]["vars"] + (["CLAUDE_CODE_OAUTH_TOKEN"] if p == "anthropic" else []):
            keys.pop(var, None)
        if not val:
            continue
        if p == "anthropic" and val.startswith("sk-ant-oat"):
            keys["CLAUDE_CODE_OAUTH_TOKEN"] = val        # abonnement : variable dédiée (pas ANTHROPIC_API_KEY)
        else:
            for var in PROVIDERS[p]["vars"]:
                keys[var] = val
    updates = {}
    for a, provs in AGENT_PROVIDERS.items():
        p, m = data.get(f"{a}_PROVIDER", ""), (data.get(f"{a}_MODEL") or "").strip()
        if p not in provs:
            errors.append(f"{AGENT_LABELS[a]} : fournisseur invalide")
            continue
        if p != "ollama" and not any(keys.get(v) for v in PROVIDERS[p]["vars"] + ["CLAUDE_CODE_OAUTH_TOKEN"] * (p == "anthropic")):
            errors.append(f"{AGENT_LABELS[a]} : aucun accès renseigné pour {PROVIDERS[p]['label']}")
        if not m:
            errors.append(f"{AGENT_LABELS[a]} : modèle requis")
        updates[f"{a}_PROVIDER"], updates[f"{a}_MODEL"] = p, m
    if updates.get("SIMPLE_PROVIDER") == "anthropic" and not keys.get("ANTHROPIC_API_KEY"):
        errors.append("Agent Simple : avec Anthropic, OpenCode a besoin d'une clé API (le jeton d'abonnement ne suffit pas)")
    if errors:
        return {"ok": False, "msg": "Rien n'a été enregistré :\n- " + "\n- ".join(errors)}
    # Agent Simple en ligne : le fichier compose complémentaire lui ouvre l'accès internet.
    updates["COMPOSE_FILE"] = ("docker-compose.yml:docker-compose.simple-online.yml"
                               if updates["SIMPLE_PROVIDER"] != "ollama" else "docker-compose.yml")
    write_keys(keys)
    write_env(updates)
    give_back_ownership()
    if IN_CONTAINER:
        threading.Timer(1.0, STOP.set).start()   # l'étape préliminaire se termine, la plateforme peut démarrer
        return {"ok": True, "msg": (
            "✔ Configuration enregistrée (.env et secrets/models.env).\n\n"
            "L'assistant s'arrête ; si vous avez lancé « make demo », la plateforme démarre maintenant.\n"
            "Sinon : docker compose up -d --build\n\n"
            "Interfaces : Multica http://localhost:3000 · Mailpit http://localhost:8025 · "
            "DeskFlow http://localhost:8090 · Grafana http://localhost:3001")}
    return {"ok": True, "msg": (
        "✔ Configuration enregistrée (.env et secrets/models.env).\n\n"
        "Démarrage ou prise en compte des changements :\n"
        "  docker compose up -d --build\n"
        "  docker compose up multica-init      # met à jour les agents, puis attendre [FIN]\n\n"
        "Interfaces : Multica http://localhost:3000 · Mailpit http://localhost:8025 · "
        "DeskFlow http://localhost:8090 · Grafana http://localhost:3001\n"
        "Vous pouvez fermer cette page et arrêter l'assistant (Ctrl+C).")}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args) -> None:
        pass

    def reply(self, code: int, body: str, ctype: str = "application/json") -> None:
        data = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", f"{ctype}; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def body(self) -> dict:
        n = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(n) or b"{}")

    def do_GET(self) -> None:
        if self.path == "/":
            self.reply(200, page(), "text/html")
        elif self.path == "/oauth/status":
            self.reply(200, json.dumps({k: OAUTH[k] for k in ("state", "log", "url")} |
                                       {"token": OAUTH["token"] if OAUTH["state"] == "done" else ""}))
        else:
            self.reply(404, "{}")

    def do_POST(self) -> None:
        if self.headers.get("Host", "").split(":")[0] not in ("127.0.0.1", "localhost"):
            return self.reply(403, "{}")       # appels depuis une autre origine refusés
        if self.path == "/test":
            b = self.body()
            self.reply(200, json.dumps(test_key(b.get("provider", ""), (b.get("key") or "").strip())))
        elif self.path == "/save":
            self.reply(200, json.dumps(save(self.body())))
        elif self.path == "/oauth/start":
            if OAUTH["state"] in ("idle", "done", "error"):
                OAUTH.update(state="build", log="", url="", token="")
                threading.Thread(target=oauth_worker, daemon=True).start()
            self.reply(200, "{}")
        elif self.path == "/oauth/code":
            code = (self.body().get("code") or "").strip()
            if OAUTH["fd"] is not None and code:
                os.write(OAUTH["fd"], (code + "\r").encode())
            self.reply(200, "{}")
        else:
            self.reply(404, "{}")


def main() -> None:
    generated = ensure_env()
    give_back_ownership()
    if generated:
        print(f"✔ .env créé ; secrets internes générés : {', '.join(generated)}", flush=True)
    url = f"http://127.0.0.1:{PORT}/"
    server = ThreadingHTTPServer((BIND, PORT), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    print(f"\n  ➜  Assistant de configuration : {url}\n", flush=True)
    if not IN_CONTAINER:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        STOP.wait()
        print("Configuration enregistrée : fin de l'assistant.", flush=True)
    except KeyboardInterrupt:
        print("\nAu revoir.")
    server.shutdown()


if __name__ == "__main__":
    main()
