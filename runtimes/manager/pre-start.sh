#!/bin/sh
# Génère la configuration Hermes (source home) à chaque démarrage : la config est
# "as code" (hermes-config.yaml dans l'image), toute modification manuelle est écrasée.
# Multica en dérive ensuite un HERMES_HOME par tâche (skills liées + mémoire de l'agent).
set -eu
: "${MANAGER_MODEL:=claude-sonnet-4-6}"
sed "s|__MANAGER_MODEL__|${MANAGER_MODEL}|g" /opt/mkd/hermes-config.yaml > /opt/data/config.yaml
umask 077
if [ -n "${CLAUDE_CODE_OAUTH_TOKEN:-}" ]; then printf "CLAUDE_CODE_OAUTH_TOKEN=%s\n" "$CLAUDE_CODE_OAUTH_TOKEN" > /opt/data/.env; elif [ -n "${ANTHROPIC_API_KEY:-}" ]; then printf "ANTHROPIC_API_KEY=%s\n" "$ANTHROPIC_API_KEY" > /opt/data/.env; else echo "ANTHROPIC_API_KEY ou CLAUDE_CODE_OAUTH_TOKEN requis" >&2; exit 1; fi
echo "[runtime-manager] config Hermes générée (modèle ${MANAGER_MODEL})"
