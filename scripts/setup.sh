#!/usr/bin/env sh
# Conservé pour compatibilité : l'assistant est désormais graphique.
exec python3 "$(dirname "$0")/setup.py" "$@"
