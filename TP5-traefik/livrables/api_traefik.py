"""Affiche les routers et services HTTP connus de Traefik (API du dashboard, port local 8080)."""
import json
import urllib.request

BASE = "http://localhost:8080/api/http"

with urllib.request.urlopen(f"{BASE}/routers") as r:  # nosec B310 - API locale du labo
    for router in json.load(r):
        print(f"  router {router['name']:28} rule={router.get('rule', '-'):30} "
              f"entrypoints={router.get('entryPoints')} middlewares={router.get('middlewares', [])} "
              f"tls={'tls' in router} service={router['service']} status={router['status']}")

with urllib.request.urlopen(f"{BASE}/services") as r:  # nosec B310
    for svc in json.load(r):
        servers = [s["url"] for s in svc.get("loadBalancer", {}).get("servers", [])]
        print(f"  service {svc['name']:28} serveurs={servers} status={svc['status']}")
