# multikanban-demo

Démonstrateur reproductible d'une **équipe d'agents IA gouvernée** : un Manager qui délègue, des agents qui exécutent, des outils branchés par MCP, et un humain qui garde la main sur les écritures.

Tout le « SI » est fictif et tourne en local : un outil de ticketing (**DeskFlow**), une supervision (**Prometheus, Alertmanager, Grafana**) et un serveur supervisé (**shopapp**) dont on provoque les pannes. Seuls les **modèles d'IA sont réels**, et chacun branche **son propre** accès.

> Projet pédagogique. Aucun lien avec une organisation réelle ; toutes les données sont fictives.

---

## Ce que montre la démo

1. Une panne survient sur la boutique (`make incident-cpu`).
2. La supervision lève une alerte, qui crée un ticket dans DeskFlow.
3. Le pont transforme ce ticket en ticket Multica, assigné au **Manager**.
4. Le Manager délègue l'analyse à l'**Agent Complexe**.
5. L'Agent Complexe lit le ticket (MCP DeskFlow) et interroge les métriques (MCP Grafana), puis pose un diagnostic.
6. Il rédige un **brouillon** de réponse. Le Manager le soumet à la **relecture humaine** dans Multica.
7. Après validation humaine, l'agent écrit dans DeskFlow exactement ce qui a été validé.

Détail pas à pas : [docs/scenario-demo.md](docs/scenario-demo.md).

## Architecture

```
 Navigateur (127.0.0.1)
   ├─ :3000 Multica ─────────── backend :8080 ── postgres
   ├─ :8025 Mailpit (codes de connexion)
   ├─ :8090 DeskFlow (ticketing fictif)
   ├─ :3001 Grafana   ├─ :9090 Prometheus   └─ :8081 shopapp (pannes : /chaos/*)

 net_control : backend ↔ runtime-manager (Hermes)   ── MCP « multica-manager » uniquement
                       ↔ runtime-complex (Claude Code) ── net_tools ─┬─ mcp-deskflow ── net_itsm ── DeskFlow
                       ↔ runtime-simple  (OpenCode) ── net_llm ── ollama   └─ mcp-grafana  ── net_obs ── Grafana
                       ↔ bridge (DeskFlow → Multica), watcher, multica-init
 net_obs  : prometheus → shopapp ; prometheus → alertmanager ── net_itsm ──→ DeskFlow (création de tickets)
 net_egress (internet) : runtime-manager, runtime-complex (fournisseur de modèle), ollama (téléchargement)
```

| Agent | Moteur | Peut exécuter | Outils (MCP) | Internet | Assigne |
|---|---|---|---|---|---|
| Manager | Hermes + Anthropic | ✕ | ✕ (seulement `multica-manager`) | fournisseur de modèle | ✓ |
| Agent Complexe | Claude Code + Anthropic | ✓ | DeskFlow, Grafana (lecture) | fournisseur de modèle | ✕ |
| Agent Simple | OpenCode + Ollama (local) | ✓ | ✕ | ✕ | ✕ |

Pourquoi Multica **et** Hermes, plutôt qu'Hermes seul : [docs/architecture.md](docs/architecture.md).

## Prérequis

- Docker avec Compose **v2.24 ou plus** (Linux, macOS, ou Windows avec WSL 2). Prévoir 12 à 16 Go de RAM pour Docker.
- Un accès Anthropic **à votre nom**, au choix :
  - une **clé API** (console.anthropic.com) ;
  - un **abonnement Claude** : l'assistant lance la connexion OAuth (`claude setup-token`) dans votre navigateur.
- Internet pour construire les images et télécharger le modèle local.

## Démarrage

```bash
./scripts/setup.sh              # crée .env (secrets aléatoires) et branche VOTRE accès aux modèles
docker compose up -d --build    # premier lancement : plusieurs minutes
docker compose logs -f multica-init   # attendre [FIN]
```

Puis, dans Multica (http://localhost:3000), connectez-vous avec `admin@example.com` : le code arrive dans Mailpit (http://localhost:8025).

| Interface | URL | Identifiants |
|---|---|---|
| Multica | http://localhost:3000 | `admin@example.com` + code reçu dans Mailpit |
| Mailpit | http://localhost:8025 | — |
| DeskFlow | http://localhost:8090 | `technicien` / `DESKFLOW_UI_PASSWORD` (dans `.env`) |
| Grafana | http://localhost:3001 | `admin` / `GRAFANA_ADMIN_PASSWORD` (dans `.env`) |
| Boutique | http://localhost:8081 | — |

Raccourcis : `make incident-cpu`, `make incident-errors`, `make incident-down`, `make incident-disk`, `make incident-reset`, `make reset` (remise à zéro complète).

## Contenu du dépôt

| Dossier | Rôle |
|---|---|
| `runtimes/` | Les 3 runtimes Multica (un daemon et un seul moteur d'agent par conteneur) |
| `config/agents/` | Instructions des agents |
| `config/skills/` | Skills de protocole : délégation, retour d'agent, retex, circuit d'écriture, conventions DeskFlow |
| `config/mcp/library.json` | Bibliothèque MCP du workspace (URL internes uniquement, aucun secret) |
| `init/` | Initialisation automatique de Multica (workspace, comptes de service, jetons, agents, skills, MCP) |
| `deskflow/`, `mcp/deskflow/` | Ticketing fictif et son serveur MCP |
| `shopapp/`, `observability/` | Serveur supervisé, Prometheus, Alertmanager, Grafana |
| `bridge/` | Pont DeskFlow → Multica |
| `watcher/` | Détection des créations ou assignations faites par un autre agent que le Manager |
| `scripts/setup.sh` | Assistant de configuration |

## Documentation

- [Architecture et choix de conception](docs/architecture.md)
- [Sécurité des flux et portée des jetons](docs/securite-flux.md)
- [Scénario de démonstration](docs/scenario-demo.md)
- [Limites assumées](docs/limites.md)
- [Plan de la masterclass](docs/masterclass.md)

## Avertissements

- **Multica est figé en v0.13.0** : l'initialisation automatique utilise son API interne, non documentée.
- **Vos accès aux modèles sont personnels.** Ils sont écrits dans `secrets/models.env`, ignoré par Git. Ne partagez jamais un jeton d'abonnement.
- La démo est faite pour un poste local : ports sur `127.0.0.1`, pas de TLS, authentification basique sur DeskFlow.
