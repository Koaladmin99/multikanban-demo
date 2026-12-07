#!/bin/sh
# Génère la configuration Hermes à chaque démarrage (configuration « as code » : toute
# modification manuelle est écrasée). Le fournisseur et le modèle viennent de .env
# (MANAGER_PROVIDER, MANAGER_MODEL) ; les accès viennent de secrets/models.env.
set -eu
: "${MANAGER_PROVIDER:=anthropic}"
: "${MANAGER_MODEL:=claude-sonnet-4-6}"

# Correspondance fournisseur de la démo → identifiant de fournisseur Hermes, et variables d'accès utiles
case "$MANAGER_PROVIDER" in
  anthropic)  HP=anthropic;   VARS="CLAUDE_CODE_OAUTH_TOKEN ANTHROPIC_API_KEY" ;;
  google)     HP=gemini;      VARS="GOOGLE_API_KEY GEMINI_API_KEY" ;;
  openai)     HP=openai-api;  VARS="OPENAI_API_KEY" ;;
  openrouter) HP=openrouter;  VARS="OPENROUTER_API_KEY" ;;
  *) echo "[runtime-manager] MANAGER_PROVIDER inconnu : $MANAGER_PROVIDER" >&2; exit 1 ;;
esac

sed -e "s|__MANAGER_MODEL__|${MANAGER_MODEL}|g" -e "s|__HERMES_PROVIDER__|${HP}|g" \
    /opt/mkd/hermes-config.yaml > /opt/data/config.yaml

umask 077
: > /opt/data/.env
for v in $VARS; do
  eval "val=\${$v:-}"
  if [ -n "$val" ]; then printf "%s=%s\n" "$v" "$val" >> /opt/data/.env; fi
done
if [ ! -s /opt/data/.env ]; then
  echo "[runtime-manager] aucun accès pour ${MANAGER_PROVIDER} : lancer python3 scripts/setup.py" >&2
  exit 1
fi
echo "[runtime-manager] config Hermes générée (${HP} / ${MANAGER_MODEL})"
