"""shopapp — « serveur supervisé » de la démo : une mini-boutique qui expose ses métriques
et dont on peut provoquer les pannes (endpoints /chaos/*).

Métriques Prometheus (/metrics) :
  shop_http_requests_total{code}   trafic (un générateur interne simule des clients)
  shop_up                          1 si le service répond normalement, 0 en panne
  shop_disk_usage_ratio            taux d'occupation du « disque » de données (simulé)
  process_cpu_seconds_total        CPU consommé (fourni par prometheus_client)
"""
from __future__ import annotations

import multiprocessing as mp
import os
import random
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, generate_latest

PORT = int(os.environ.get("PORT", "8081"))
REQS = Counter("shop_http_requests_total", "Requêtes HTTP de la boutique", ["code"])
UP = Gauge("shop_up", "Service opérationnel (1) ou en panne (0)")
DISK = Gauge("shop_disk_usage_ratio", "Occupation du disque de données (0-1)")
STATE = {"down": False, "error_rate": 0.0, "disk": 0.42, "cpu_workers": []}
UP.set(1)
DISK.set(STATE["disk"])


def burn() -> None:  # sature un cœur (panne « CPU »)
    while True:
        pass


def chaos(kind: str) -> str:
    if kind == "cpu":
        for _ in range(2):
            p = mp.Process(target=burn, daemon=True)
            p.start()
            STATE["cpu_workers"].append(p)
        return "CPU : 2 processus de calcul lancés"
    if kind == "errors":
        STATE["error_rate"] = 0.6
        return "Erreurs : 60 % des requêtes répondent 500"
    if kind == "down":
        STATE["down"] = True
        UP.set(0)
        return "Panne : le service ne répond plus normalement"
    if kind == "disk":
        STATE["disk"] = 0.97
        DISK.set(0.97)
        return "Disque : occupation 97 %"
    if kind == "reset":
        for p in STATE["cpu_workers"]:
            p.terminate()
        STATE.update(down=False, error_rate=0.0, disk=0.42, cpu_workers=[])
        UP.set(1)
        DISK.set(0.42)
        return "Retour à la normale"
    return "inconnu (cpu, errors, down, disk, reset)"


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args) -> None:
        pass

    def send(self, code: int, body: str, ctype: str = "text/html; charset=utf-8") -> None:
        data = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        if self.path == "/metrics":
            self.send(200, generate_latest().decode(), CONTENT_TYPE_LATEST)
        elif self.path == "/health":
            self.send(503 if STATE["down"] else 200, "KO" if STATE["down"] else "OK", "text/plain")
        elif self.path.startswith("/chaos/"):
            self.send(200, chaos(self.path.split("/")[2]) + "\n", "text/plain; charset=utf-8")
        else:
            code = 503 if STATE["down"] else (500 if random.random() < STATE["error_rate"] else 200)
            REQS.labels(code=str(code)).inc()
            self.send(code, "<h1>Boutique de démo</h1><p>Catalogue indisponible</p>" if code != 200
                      else "<h1>Boutique de démo</h1><p>3 articles en stock.</p>")


def traffic() -> None:  # clients simulés : ~5 requêtes/s
    while True:
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{PORT}/", timeout=2).read()
        except Exception:
            pass
        time.sleep(0.2)


if __name__ == "__main__":
    threading.Thread(target=traffic, daemon=True).start()
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
