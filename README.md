# multikanban-demo

Démonstrateur reproductible d'une **équipe d'agents IA gouvernée** : un Manager qui délègue, des agents qui exécutent, des outils branchés par MCP, et un humain qui garde la main sur les écritures.

Tout le « SI » est fictif et tourne en local : un outil de ticketing (**DeskFlow**), une supervision (**Prometheus, Alertmanager, Grafana**) et un serveur supervisé (**shopapp**) dont on provoque les pannes. Seuls les **modèles d'IA sont réels** : chacun branche **son propre** accès, chez le fournisseur de son choix (Anthropic, Google Gemini, OpenAI, OpenRouter, ou un modèle local).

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
| Manager | Hermes | ✕ | ✕ (seulement `multica-manager`) | fournisseur de modèle | ✓ |
| Agent Complexe | Claude Code (Anthropic) ou OpenCode (autres fournisseurs) | ✓ | DeskFlow, Grafana (lecture) | fournisseur de modèle | ✕ |
| Agent Simple | OpenCode + Ollama (local) par défaut | ✓ | ✕ | ✕ (sauf fournisseur en ligne) | ✕ |

| Fournisseur | Manager | Agent Complexe | Agent Simple | Accès accepté |
|---|---|---|---|---|
| Anthropic | ✓ | ✓ (Claude Code) | ✓ | Clé API, ou **abonnement Claude** (connexion OAuth depuis l'assistant ; pas pour l'Agent Simple) |
| Google Gemini | ✓ | ✓ (OpenCode) | ✓ | Clé API Google AI Studio |
| OpenAI | ✓ | ✓ (OpenCode) | ✓ | Clé API |
| OpenRouter | ✓ | ✓ (OpenCode) | ✓ | Clé API |
| Ollama (local) | — | — | ✓ (par défaut) | Aucun |

> Le chemin **Anthropic** est celui qui a été éprouvé ; les autres fournisseurs sont pris en charge mais moins testés (voir [docs/limites.md](docs/limites.md)).

Pourquoi Multica **et** Hermes, plutôt qu'Hermes seul : [docs/architecture.md](docs/architecture.md).

## Prérequis

- Docker avec Compose **v2.24 ou plus** (Linux, macOS, ou Windows avec WSL 2). Prévoir 12 à 16 Go de RAM pour Docker.
- `make` (ou les commandes Docker équivalentes, indiquées dans le `Makefile`).
- Un accès **à votre nom** chez au moins un fournisseur : clé API Anthropic, Google AI Studio, OpenAI ou OpenRouter, ou un **abonnement Claude** (connexion OAuth depuis l'assistant).
- Internet pour construire les images et télécharger le modèle local.

## Démarrage

```bash
make demo
```

0. **Prérequis** : `make check` vérifie Docker, Compose ≥ 2.24, les ports, la mémoire, le disque et l'accès aux registres ; il bloque sur l'essentiel et avertit pour le reste.
1. **Étape préliminaire** : le conteneur `setup` démarre et affiche une interface sur **http://127.0.0.1:8765**. On y renseigne ses accès, on choisit le fournisseur et le modèle de chaque agent, puis on enregistre. L'assistant écrit `.env` et `secrets/models.env`, puis s'arrête.
2. **Plateforme** : `docker compose up -d --build` démarre tout ; `multica-init` reprend ces informations pour créer les agents sur les bons moteurs et les bons modèles. Attendre `[FIN]` dans les journaux (premier lancement : plusieurs minutes).

Étape par étape : `make check`, `make setup`, puis `make up`, puis `make init-logs`. Sans conteneur, l'assistant se lance aussi avec `python3 scripts/setup.py`.

Puis, dans Multica (http://localhost:3000), connectez-vous avec `admin@example.com` : le code arrive dans Mailpit (http://localhost:8025).

| Interface | URL | Identifiants |
|---|---|---|
| Multica | http://localhost:3000 | `admin@example.com` + code reçu dans Mailpit |
| Mailpit | http://localhost:8025 | — |
| DeskFlow | http://localhost:8090 | `technicien` / `DESKFLOW_UI_PASSWORD` (dans `.env`) |
| Grafana | http://localhost:3001 | `admin` / `GRAFANA_ADMIN_PASSWORD` (dans `.env`) |
| Boutique | http://localhost:8081 | — |

L'assistant permet de **tester** chaque clé, d'obtenir un jeton d'abonnement Claude par connexion OAuth, et de choisir **fournisseur et modèle pour chaque agent**. Pour changer plus tard : `make setup`, puis `docker compose up -d --build` et `docker compose up multica-init`.

Raccourcis : `make setup`, `make incident-cpu`, `make incident-errors`, `make incident-down`, `make incident-disk`, `make incident-reset`, `make reset` (remise à zéro complète).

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
| `scripts/check.sh` | Vérification des prérequis (`make check`) |
| `scripts/setup.py`, `setup/`, `docker-compose.setup.yml` | Assistant de configuration graphique (fournisseurs, accès, modèles), en conteneur ou sur le poste |

## Documentation

- [Architecture et choix de conception](docs/architecture.md)
- [Sécurité des flux et portée des jetons](docs/securite-flux.md)
- [Scénario de démonstration](docs/scenario-demo.md)
- [Limites assumées](docs/limites.md)
- [Plan de la masterclass](docs/masterclass.md)

## Avertissements

- **Multica est figé en v0.13.0** : l'initialisation automatique utilise son API interne, non documentée.
- **Vos accès aux modèles sont personnels.** Ils sont écrits dans `secrets/models.env`, ignoré par Git. Ne partagez jamais une clé ni un jeton d'abonnement.
- **Abonnement Gemini (Google AI Pro) ou ChatGPT** : ces abonnements grand public ne fournissent pas de clé API. Pour Gemini, une clé gratuite Google AI Studio fonctionne, avec des quotas réduits.
- La démo est faite pour un poste local : ports sur `127.0.0.1`, pas de TLS, authentification basique sur DeskFlow.
