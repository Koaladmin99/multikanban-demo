# Raccourcis de la démo (Linux, macOS ou WSL)
.PHONY: check demo setup up down logs init-logs status incident-cpu incident-errors incident-down incident-disk incident-reset reset

check:            ## vérifie les prérequis (Docker, Compose ≥ 2.24, ports, mémoire, disque, internet)
	bash scripts/check.sh

demo: check       ## tout-en-un : prérequis, assistant de configuration, puis démarrage de la plateforme
	$(MAKE) setup
	docker compose up -d --build
	docker compose logs -f multica-init

setup:            ## assistant de configuration (conteneur) : http://127.0.0.1:8765
	docker compose -f docker-compose.setup.yml up --build --exit-code-from setup
	docker compose -f docker-compose.setup.yml down

up:               ## construit et démarre tout
	docker compose up -d --build

down:             ## arrête (les données sont conservées)
	docker compose down

logs:
	docker compose logs -f --tail 50

init-logs:        ## suit l'initialisation jusqu'à [FIN]
	docker compose logs -f multica-init

status:
	docker compose ps

incident-cpu:     ## sature le CPU de la boutique   → alerte ShopHighCPU (≈1 min)
	curl -s http://localhost:8081/chaos/cpu
incident-errors:  ## 60 % d'erreurs HTTP            → alerte ShopHighErrorRate (≈1 min)
	curl -s http://localhost:8081/chaos/errors
incident-down:    ## boutique en panne              → alerte ShopDown (≈30 s)
	curl -s http://localhost:8081/chaos/down
incident-disk:    ## disque presque plein            → alerte ShopDiskAlmostFull (≈30 s)
	curl -s http://localhost:8081/chaos/disk
incident-reset:   ## retour à la normale
	curl -s http://localhost:8081/chaos/reset

reset:            ## remise à zéro COMPLÈTE (volumes, jetons) — garde .env et secrets/models.env
	docker compose down -v
	rm -rf data/
