# Sécurité des flux et portée des jetons

Principe : **chaque flux a son réseau, chaque client a son jeton, chaque jeton a le minimum de droits.**

## Réseaux

| Réseau | Interne | Qui y est |
|---|---|---|
| `net_db` | oui | postgres, backend |
| `net_control` | oui | backend, runtimes, init, bridge, watcher |
| `net_mail` | oui | backend, init, Mailpit |
| `net_tools` | oui | runtime-complex, mcp-deskflow, mcp-grafana |
| `net_itsm` | oui | DeskFlow, mcp-deskflow, bridge, Alertmanager |
| `net_obs` | oui | Prometheus, Alertmanager, Grafana, mcp-grafana, shopapp |
| `net_llm` | oui | runtime-simple, Ollama |
| `net_egress` | **non** | runtime-manager, runtime-complex, Ollama (accès internet) |
| `net_edge` | **non** | interfaces web publiées sur `127.0.0.1` |

Si l'Agent Simple utilise un **fournisseur en ligne** au lieu d'Ollama, l'assistant active `docker-compose.simple-online.yml` : le runtime reçoit vos accès et rejoint `net_egress`. Il perd alors son isolement réseau ; c'est un choix à expliquer, pas un détail.

Conséquences (configuration par défaut) :

- l'**Agent Simple** n'a ni internet ni outil : il ne voit que Multica et Ollama ;
- le **Manager** ne voit ni les MCP ni les outils : il n'a que Multica et son fournisseur de modèle ;
- seul l'**Agent Complexe** joint les MCP, et les MCP seuls joignent les outils ;
- **Mailpit** n'est pas sur `net_control` : aucun agent ne peut lire les codes de connexion des humains.

## Matrice des flux

| # | De | Vers | Réseau | Authentification | Droits |
|---|---|---|---|---|---|
| 1 | Navigateur | Multica | edge (127.0.0.1) | Code à usage unique reçu par mail | Rôle Multica de l'utilisateur |
| 2 | Navigateur | DeskFlow | edge | Authentification basique `technicien` | Interface humaine |
| 3 | Navigateur | Grafana | edge | Compte `admin` | Administration Grafana |
| 4 | backend | postgres | db | Mot de passe | Base Multica |
| 5 | backend, init | Mailpit | mail | — | Envoi et lecture des codes (init) |
| 6 | runtime-* | backend | control | Jeton personnel du **compte de service** du runtime (`mul_…`), renouvelé par Multica | Membre du workspace |
| 7 | Agent pendant une tâche | backend | control | Jeton **de la tâche** (`MULTICA_TOKEN`), injecté par le daemon | Voir [limites.md](limites.md) |
| 8 | runtime-manager, runtime-complex | Fournisseur de modèle choisi (Anthropic, Google, OpenAI, OpenRouter) | egress | **Votre** clé API ou jeton d'abonnement | Votre compte |
| 9 | runtime-complex | mcp-deskflow, mcp-grafana | tools | **Aucun secret** | — |
| 10 | mcp-deskflow | DeskFlow | itsm | Clé `mcp` | `tickets:read`, `tickets:write` (pas de suppression : l'API n'en a pas) |
| 11 | mcp-grafana | Grafana | obs | Compte `mcp-reader` | Rôle **Viewer** + outils d'écriture désactivés (`--disable-write`) |
| 12 | Alertmanager | DeskFlow | itsm | Clé `alertmanager` | `alerts:ingest` uniquement |
| 13 | bridge | DeskFlow | itsm | Clé `bridge` | `tickets:read`, `tickets:link` (ne peut ni commenter ni changer un statut) |
| 14 | bridge, watcher | backend | control | Jeton de leur compte de service | Membre du workspace |
| 15 | runtime-simple | Ollama | llm | — | Modèle local |
| 16 | Prometheus | shopapp | obs | — | Lecture des métriques |
| 17 | multica-init | backend | control | Jeton admin **temporaire (1 jour), révoqué** en fin d'init | Configuration du workspace |

## Inventaire des secrets

| Secret | Où il vit | Qui le connaît |
|---|---|---|
| Accès aux fournisseurs de modèles (clés API, jeton d'abonnement Claude) | `secrets/models.env`, écrit par l'assistant | runtime-manager, runtime-complex (et runtime-simple s'il utilise un fournisseur en ligne) |
| `POSTGRES_PASSWORD`, `JWT_SECRET` | `.env` | postgres, backend |
| Clés DeskFlow `mcp`, `alertmanager`, `bridge` | `.env` | DeskFlow et **le seul** client concerné |
| `DESKFLOW_UI_PASSWORD`, `GRAFANA_ADMIN_PASSWORD` | `.env` | Humains |
| `MCP_GRAFANA_PASSWORD` | `.env` | grafana-init, mcp-grafana |
| Jetons des comptes de service Multica | `data/secrets/<rôle>/token`, puis le volume du runtime | Le runtime concerné |

`.env`, `secrets/` et `data/` sont ignorés par Git. En production, ils iraient dans un coffre-fort de secrets.

L'assistant de configuration (`setup`) ne tourne que pendant l'étape préliminaire : son interface est publiée sur `127.0.0.1:8765` uniquement, il refuse les requêtes venant d'une autre origine, et il s'arrête dès l'enregistrement. Il a accès à internet pour tester les clés et pour la connexion OAuth Claude.

## Ce que l'agent voit, et ne voit pas

L'Agent Complexe appelle `http://mcp-deskflow:8080/mcp` et `http://mcp-grafana:8000/mcp` **sans aucun secret** : les clés restent dans les conteneurs MCP. Les variables d'environnement de son runtime ne contiennent aucun identifiant d'outil. Vérification :

```bash
docker compose exec runtime-complex env | grep -Ei 'deskflow|grafana'    # → vide
```

## Démontrer la portée des clés

```bash
source .env
# La clé du pont peut lire et lier, pas écrire :
docker compose exec bridge python3 -c "
import urllib.request as u; r=u.Request('http://deskflow:8080/api/tickets/1/notes', data=b'{\"body\":\"x\"}', method='POST',
  headers={'Authorization':'Bearer $DESKFLOW_KEY_BRIDGE','Content-Type':'application/json'})
try: u.urlopen(r)
except Exception as e: print(e.code, e.read().decode())"
# → 403 « la clé « bridge » n'a pas la portée tickets:write »
```
