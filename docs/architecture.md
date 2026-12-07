# Architecture et choix de conception

## Le besoin

Faire travailler des agents IA dans une équipe d'exploitation, sans perdre le contrôle :

- **mutualiser** le calcul IA plutôt que chacun ait son assistant dans son coin ;
- **capitaliser** les façons de faire dans des procédures écrites (skills), relues par des humains ;
- **séparer les pouvoirs** : celui qui décide n'exécute pas, celui qui exécute n'assigne pas ;
- **garder un humain** sur toute écriture dans les outils de l'équipe ;
- pouvoir **choisir le modèle** selon la tâche, y compris un modèle auto-hébergé.

## R&D : Hermes seul, ou Multica + Hermes ?

Hermes (Nous Research) est un agent autonome : mémoire persistante, création de skills, nombreux outils. La première idée était de s'appuyer uniquement sur lui.

| Critère | Hermes seul | Multica + Hermes |
|---|---|---|
| Organisation du travail | Un agent unique, des conversations | Des tickets, des statuts, des commentaires, un historique |
| Séparation des pouvoirs | Le même agent réfléchit et exécute | Le Manager délègue sans exécuter ; les exécutants n'assignent pas |
| Choix du modèle | Un fournisseur par agent | Un moteur et un modèle par rôle, fournisseur au choix pour chacun (y compris un modèle local) |
| Connaissances | Mémoire et skills propres à l'agent | Banque de skills partagée par toute l'équipe, modifiée par des humains |
| Accès aux outils | Configurés dans l'agent | Bibliothèque MCP administrable, attribuée agent par agent |
| Administration | Celle d'un agent | Comptes, rôles, accès aux agents, runtimes |

**Résultat** : Multica orchestre, et Hermes devient **le Manager**. On garde ce qu'il fait bien (mémoire, raisonnement, apprentissage encadré) et on lui retire l'exécution : il n'agit qu'à travers un MCP restreint (`multica-manager`) qui sait lire, créer, assigner, commenter et changer un statut, rien d'autre.

## Les rôles

| Rôle | Fait | Ne fait jamais |
|---|---|---|
| **Manager** (Hermes) | Interprète la demande, délègue selon `protocole-delegation`, suit, synthétise, soumet les brouillons à la relecture | Exécuter une commande, toucher un outil, modifier une skill |
| **Agent Complexe** (Claude Code ou OpenCode) | Diagnostique avec les outils (DeskFlow, Grafana), rédige les brouillons, écrit après validation | Créer ou assigner un ticket Multica, écrire sans phase « écriture validée » |
| **Agent Simple** (OpenCode + Ollama) | Petites tâches de texte (résumer, reformuler, trier) | Accéder à un outil ou à internet |
| **Humain** | Pose les demandes, **valide les brouillons**, fait évoluer les skills | — |

## Un moteur adapté au fournisseur

| Agent | Anthropic | Google Gemini, OpenAI, OpenRouter | Local |
|---|---|---|---|
| Manager | Hermes | Hermes (fournisseurs natifs `gemini`, `openai-api`, `openrouter`) | — |
| Agent Complexe | Claude Code | OpenCode | — |
| Agent Simple | OpenCode | OpenCode | OpenCode + Ollama (par défaut) |

Les deux moteurs sont installés dans le runtime de l'Agent Complexe ; `multica-init` crée l'agent sur celui qui correspond au fournisseur choisi dans l'assistant. Les garde-fous existent pour les deux : règles *managed* de Claude Code, permissions d'OpenCode.

## Les composants

| Composant | Rôle |
|---|---|
| Multica (backend, frontend, PostgreSQL) | Orchestration : tickets, agents, runtimes, skills, bibliothèque MCP, comptes |
| `runtime-*` | Un daemon Multica et un seul moteur d'agent par conteneur, chacun avec son compte de service |
| `multica-init` | Initialisation automatique et rejouable |
| DeskFlow + `mcp-deskflow` | Ticketing fictif, exposé aux agents par un MCP qui garde la clé API |
| Prometheus, Alertmanager, Grafana + `mcp-grafana` | Supervision ; MCP officiel de Grafana en lecture seule |
| shopapp | Serveur supervisé, avec pannes déclenchables |
| bridge | Chaque ticket DeskFlow ouvert devient un ticket Multica pour le Manager |
| watcher | Signale toute création ou assignation faite par un autre agent que le Manager |
| Mailpit | Reçoit les codes de connexion ; aucun vrai mail ne part |
| setup (étape préliminaire) | Assistant de configuration : écrit `.env` et `secrets/models.env`, puis s'arrête ; `multica-init` les reprend |

## Les garde-fous, en trois niveaux

| Niveau | Mesure |
|---|---|
| 1. Consigne | Instructions des agents et skills de protocole (délégation, retour, circuit d'écriture) |
| 2. Prévention | Manager sans outil d'exécution ; règles *deny* de Claude Code ; permissions d'OpenCode ; réseaux cloisonnés ; clés à portée limitée ; MCP Grafana sans outils d'écriture |
| 3. Détection | `watcher` : alerte (ou annule) toute création ou assignation faite par un agent autre que le Manager |

Le niveau 2 n'est pas une garantie absolue : voir [limites.md](limites.md).

## Le circuit d'écriture

Aucune écriture dans DeskFlow sans validation humaine (skill `protocole-ecriture-itsm`) :

```
analyse → brouillon → relecture humaine (ticket Multica en « in_review ») → écriture validée → compte rendu
```

Le brouillon vit dans le ticket Multica ; rien n'est écrit dans DeskFlow avant le feu vert.
