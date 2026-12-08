# Scénario de démonstration

Durée : 15 à 20 minutes. Préparer la plateforme **avant** la séance (premier démarrage : plusieurs minutes).

## Avant la séance

```bash
make demo        # prérequis, assistant sur http://127.0.0.1:8765, puis démarrage ; attendre [FIN]
```

Ouvrir dans des onglets :

| Onglet | URL |
|---|---|
| Multica | http://localhost:3000 (connexion `admin@example.com`, code dans Mailpit) |
| DeskFlow | http://localhost:8090 |
| Grafana, tableau « Boutique de démo » | http://localhost:3001 |
| Boutique | http://localhost:8081 |

Vérifier que les 3 runtimes sont « online » dans Multica (Settings → Runtimes) et que la boutique répond.

## Déroulé

### 1. La panne (≈ 1 min 30)

```bash
make incident-cpu
```

Montrer le graphe CPU qui monte dans Grafana. Au bout d'une minute environ, l'alerte `ShopHighCPU` passe en *firing*.

### 2. Le ticket (≈ 30 s)

Alertmanager appelle DeskFlow avec **sa** clé (portée `alerts:ingest`) : un ticket « [Alerte] ShopHighCPU sur shopapp:8081 » apparaît dans DeskFlow.

Dans les 20 secondes, le pont le transforme en ticket Multica « [DeskFlow #N] … » assigné au **Manager**. Dans DeskFlow, l'historique indique « Pris en charge par l'équipe d'agents ».

### 3. La délégation

Dans Multica, le Manager crée un sous-ticket `[COMPLEXE] …` en **Phase : analyse**, au format de `protocole-delegation`, et l'assigne à l'Agent Complexe.

Points à montrer : le Manager n'a rien exécuté lui-même ; son instruction a un objectif, un périmètre et un critère de fin.

### 4. Le diagnostic

L'Agent Complexe lit le ticket par le MCP DeskFlow et interroge les métriques par le MCP Grafana. Il commente un retour au format `protocole-feedback-agent` : constat chiffré et horodaté, cause probable, remédiation proposée.

### 5. Le brouillon et la relecture humaine

Le Manager demande un brouillon (**Phase : brouillon**). L'Agent Complexe propose la note exacte qu'il écrira dans DeskFlow. Le Manager la recopie dans le ticket parent et le passe en **in_review**.

**C'est le moment clé** : un humain répond dans le fil, « Validé », ou corrige.

### 6. L'écriture

Le Manager donne la **Phase : écriture validée**. L'Agent Complexe écrit la note dans DeskFlow, exactement telle que validée. Dans DeskFlow, elle apparaît signée « Agent IA (via MCP) ».

### 7. Retour à la normale

```bash
make incident-reset
```

L'alerte se résout ; DeskFlow note « Alerte résolue côté supervision ».

## Variantes

| Commande | Alerte | Délai |
|---|---|---|
| `make incident-errors` | `ShopHighErrorRate` (60 % d'erreurs 500) | ≈ 1 min |
| `make incident-down` | `ShopDown` | ≈ 30 s |
| `make incident-disk` | `ShopDiskAlmostFull` | ≈ 30 s |

On peut aussi créer un ticket à la main dans DeskFlow (« + Nouveau ticket ») : le pont le confie au Manager de la même façon.

## Démonstrations de sécurité (optionnel)

- **Clé à portée limitée** : voir [securite-flux.md](securite-flux.md), section « Démontrer la portée des clés ».
- **Aucun secret côté agent** : `docker compose exec runtime-complex env | grep -Ei 'deskflow|grafana'` ne renvoie rien.
- **Agent Simple sans internet** : `docker compose exec runtime-simple curl -sm5 https://example.com` échoue.
- **Watcher** : passer `WATCHER_MODE=revert` dans `.env`, puis `docker compose up -d watcher`.

## Si ça coince

| Symptôme | Piste |
|---|---|
| Runtime manager ou complex qui redémarre en boucle | Accès au fournisseur absent ou refusé : relancer `make setup` (bouton « Tester »), puis `docker compose up -d runtime-manager runtime-complex` |
| Pas de ticket DeskFlow après l'alerte | `docker compose logs alertmanager` ; l'alerte est-elle *firing* dans Prometheus (http://localhost:9090/alerts) ? |
| Ticket DeskFlow non repris dans Multica | `docker compose logs bridge` |
| Agent Simple très lent | Normal sur CPU ; le scénario principal n'en dépend pas |
| Tout recommencer | `make reset`, puis `docker compose up -d --build` |
