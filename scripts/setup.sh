#!/usr/bin/env bash
# Assistant de configuration de la démo.
#  1. crée .env à partir de .env.example avec des secrets aléatoires (une seule fois) ;
#  2. branche VOS accès aux modèles dans secrets/models.env (jamais commité) :
#       - clé API Anthropic, ou
#       - jeton d'abonnement Claude obtenu par connexion OAuth (comme le CLI Claude Code).
set -euo pipefail
cd "$(dirname "$0")/.."

rand() { head -c 24 /dev/urandom | od -An -tx1 | tr -d ' \n'; }

if [ ! -f .env ]; then
  cp .env.example .env
  for var in POSTGRES_PASSWORD JWT_SECRET DESKFLOW_UI_PASSWORD DESKFLOW_KEY_MCP \
             DESKFLOW_KEY_ALERTMANAGER DESKFLOW_KEY_BRIDGE GRAFANA_ADMIN_PASSWORD MCP_GRAFANA_PASSWORD; do
    sed -i.bak "s|^${var}=[^#]*|${var}=$(rand)   |" .env
  done
  rm -f .env.bak
  chmod 600 .env
  echo "✔ .env créé avec des secrets aléatoires"
else
  echo "• .env existe déjà : conservé"
fi

mkdir -p secrets && chmod 700 secrets
echo
echo "Comment le Manager et l'Agent Complexe accèdent-ils aux modèles Anthropic ?"
echo "  1) Clé API Anthropic (console.anthropic.com)"
echo "  2) Abonnement Claude : connexion OAuth dans le navigateur (claude setup-token)"
echo "  3) Plus tard (garder la configuration actuelle)"
read -rp "Choix [1-3] : " choice

case "$choice" in
  1)
    read -rsp "Clé API (sk-ant-api…) : " key; echo
    printf 'ANTHROPIC_API_KEY=%s\n' "$key" > secrets/models.env
    ;;
  2)
    echo "Construction de l'image de l'Agent Complexe (contient le CLI Claude Code)…"
    docker compose build runtime-complex
    echo
    echo "Ouvrez l'URL affichée, connectez-vous avec VOTRE compte Claude, puis collez le code demandé."
    echo "À la fin, le CLI affiche un jeton sk-ant-oat… : copiez-le."
    docker compose run --rm --no-deps --entrypoint claude runtime-complex setup-token || true
    read -rsp "Collez le jeton sk-ant-oat… : " tok; echo
    printf 'CLAUDE_CODE_OAUTH_TOKEN=%s\n' "$tok" > secrets/models.env
    ;;
  *)
    echo "• accès aux modèles inchangés"
    ;;
esac
[ -f secrets/models.env ] && chmod 600 secrets/models.env

echo
echo "Prochaines étapes :"
echo "  docker compose up -d --build"
echo "  docker compose logs -f multica-init     # jusqu'à [FIN]"
echo
echo "Interfaces (identifiants dans .env) :"
echo "  Multica   http://localhost:3000   (ADMIN_EMAIL, code de connexion dans Mailpit)"
echo "  Mailpit   http://localhost:8025"
echo "  DeskFlow  http://localhost:8090   (technicien / DESKFLOW_UI_PASSWORD)"
echo "  Grafana   http://localhost:3001   (admin / GRAFANA_ADMIN_PASSWORD)"
echo "  Boutique  http://localhost:8081   (pannes : make incident-cpu, -errors, -down, -disk)"
