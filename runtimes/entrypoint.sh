#!/bin/sh
# Entrypoint commun aux 3 runtimes (étape manuelle 7 / phase P5).
#  1. attend le jeton personnel du compte de service (déposé par multica-init en P4)
#  2. se connecte une seule fois ; ensuite Multica renouvelle le jeton lui-même
#     dans ~/.multica (volume persistant)
#  3. lance le daemon au premier plan
set -eu

ROLE="${RUNTIME_ROLE:?RUNTIME_ROLE requis}"
TOKEN_FILE=/run/multica-secret/token
CONFIG="$HOME/.multica/config.json"

log() { echo "[runtime-$ROLE] $*"; }

# Hook spécifique au runtime (ex. génération config Hermes)
if [ -x /opt/mkd/pre-start.sh ]; then /opt/mkd/pre-start.sh; fi

if [ -s "$CONFIG" ] && multica auth status >/dev/null 2>&1; then
  log "session existante valide (jeton géré/renouvelé par Multica)"
else
  log "attente du jeton $TOKEN_FILE (déposé par multica-init, phase P4)…"
  while [ ! -s "$TOKEN_FILE" ]; do sleep 5; done
  TOKEN="$(cat "$TOKEN_FILE")"
  # --token=VALEUR : la forme avec '=' est obligatoire (le flag a une valeur par défaut "prompt")
  until multica login --server-url "$MULTICA_SERVER_URL" --token="$TOKEN" >/dev/null; do
    log "login refusé, nouvel essai dans 10 s"; sleep 10
  done
  unset TOKEN
  log "connecté"
fi

multica auth status || true
log "démarrage du daemon (premier plan)"
exec multica daemon start --foreground
