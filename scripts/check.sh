#!/usr/bin/env bash
# Vérification des prérequis de la démo (lancée par « make check » et en tête de « make demo »).
# Bloquant : Docker, démon, Compose ≥ 2.24, ports libres. Avertissement : make, mémoire, disque, internet.
set -u
cd "$(dirname "$0")/.."

ERR=0; WARN=0
ok()   { printf '  \033[32m✔\033[0m %s\n' "$1"; }
ko()   { printf '  \033[31m✖\033[0m %s\n      → %s\n' "$1" "$2"; ERR=$((ERR+1)); }
warn() { printf '  \033[33m!\033[0m %s\n      → %s\n' "$1" "$2"; WARN=$((WARN+1)); }

echo "Vérification des prérequis"

# --- Docker et Compose (bloquant) -------------------------------------------------
if ! command -v docker >/dev/null 2>&1; then
  ko "Docker introuvable" "installer Docker Desktop (Windows : avec WSL 2) ou Docker Engine"
else
  ok "Docker installé ($(docker --version | sed 's/Docker version //; s/,.*//'))"
  if docker info >/dev/null 2>&1; then
    ok "Démon Docker joignable"
  else
    ko "Démon Docker injoignable" "démarrer Docker Desktop, ou vérifier les droits (groupe docker)"
  fi
  CV="$(docker compose version --short 2>/dev/null | sed 's/^v//')"
  if [ -z "$CV" ]; then
    ko "Docker Compose v2 introuvable" "installer le plugin « docker compose » (v2.24 ou plus)"
  else
    MAJ="${CV%%.*}"; REST="${CV#*.}"; MIN="${REST%%.*}"
    if [ "${MAJ:-0}" -gt 2 ] 2>/dev/null || { [ "${MAJ:-0}" -eq 2 ] && [ "${MIN:-0}" -ge 24 ]; } 2>/dev/null; then
      ok "Docker Compose $CV"
    else
      ko "Docker Compose $CV trop ancien" "version 2.24 ou plus requise (env_file optionnels)"
    fi
  fi
fi

# --- Ports (bloquant, sauf s'ils sont tenus par la démo elle-même) -----------------
RUNNING="$(docker compose -p multikanban-demo ps -q 2>/dev/null | wc -l | tr -d ' ')"
if [ "${RUNNING:-0}" -gt 0 ]; then
  ok "Démo déjà démarrée : vérification des ports ignorée"
else
  BUSY=""
  for p in 3000 3001 8025 8080 8081 8090 9090 8765; do
    if (exec 3<>"/dev/tcp/127.0.0.1/$p") 2>/dev/null; then BUSY="$BUSY $p"; fi
  done
  if [ -z "$BUSY" ]; then
    ok "Ports libres (3000 3001 8025 8080 8081 8090 9090 8765)"
  else
    ko "Ports déjà utilisés :$BUSY" "arrêter le programme qui les occupe (ex. une autre stack Docker : docker ps)"
  fi
fi

# --- make (avertissement) ----------------------------------------------------------
if command -v make >/dev/null 2>&1; then
  ok "make disponible"
else
  warn "make introuvable" "installer make, ou lancer les commandes docker compose indiquées dans le Makefile"
fi

# --- Mémoire allouée à Docker (avertissement) ---------------------------------------
MEM="$(docker info --format '{{.MemTotal}}' 2>/dev/null | head -n1 | tr -dc '0-9')"
GB=$(( ${MEM:-0} / 1024 / 1024 / 1024 ))
if [ "$GB" -ge 12 ]; then
  ok "Mémoire disponible pour Docker : ${GB} Go"
elif [ "$GB" -gt 0 ]; then
  warn "Mémoire disponible pour Docker : ${GB} Go (12 à 16 Go conseillés)" \
       "augmenter la mémoire de Docker (Windows : fichier .wslconfig) ; sinon, Agent Simple sur un fournisseur en ligne"
fi

# --- Espace disque (avertissement) -------------------------------------------------
FREE_KB="$(df -Pk . 2>/dev/null | awk 'NR==2 {print $4}' | tr -dc '0-9')"
FREE_GB=$(( ${FREE_KB:-0} / 1024 / 1024 ))
if [ "$FREE_GB" -ge 20 ]; then
  ok "Espace disque libre : ${FREE_GB} Go"
else
  warn "Espace disque libre : ${FREE_GB} Go (20 Go conseillés : images et modèle local)" \
       "libérer de la place (docker system prune) ; l'espace utilisé par Docker peut être sur un autre disque"
fi

# --- Accès internet aux registres (avertissement) -----------------------------------
check_url() {  # $1 = nom, $2 = URL ; tout code HTTP (même 401) prouve que l'accès fonctionne
  local out
  out="$(curl -sS -o /dev/null -w '%{http_code}' --max-time 8 "$2" 2>&1)"
  if printf '%s' "$out" | grep -Eq '^[1-5][0-9][0-9]$' && [ "$out" != "000" ]; then
    ok "Accès à $1"
  elif printf '%s' "$out" | grep -qi 'certificate'; then
    warn "Accès à $1 : erreur de certificat" "proxy d'entreprise avec inspection TLS : fournir son certificat racine à Docker"
  else
    warn "Accès à $1 impossible" "vérifier la connexion ou le proxy ($(printf "%s" "$out" | head -n1))"
  fi
}
if command -v curl >/dev/null 2>&1; then
  check_url "Docker Hub"     https://registry-1.docker.io/v2/
  check_url "GitHub (images Multica)" https://ghcr.io/v2/
  check_url "npm"            https://registry.npmjs.org/
  check_url "PyPI"           https://pypi.org/simple/
else
  warn "curl introuvable : accès internet non vérifié" "installer curl"
fi

echo
if [ "$ERR" -gt 0 ]; then
  printf '\033[31m%d problème(s) bloquant(s)\033[0m, %d avertissement(s). Corriger puis relancer « make check ».\n' "$ERR" "$WARN"
  exit 1
fi
printf '\033[32mPrérequis OK\033[0m (%d avertissement(s)).\n' "$WARN"
