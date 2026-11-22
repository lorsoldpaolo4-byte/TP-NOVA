"""Exporte les résultats de sécurité du projet SonarQube « tiwap ».

Usage : SONAR_TOKEN=... python3 sonar_report.py [fichier_json_sortie]
Le jeton est lu dans l'environnement ; il n'est jamais écrit sur disque.
"""
import base64
import json
import os
import sys
import urllib.parse
import urllib.request

BASE = os.getenv("SONAR_URL", "http://localhost:9000/api")
TOKEN = os.environ["SONAR_TOKEN"]
AUTH = "Basic " + base64.b64encode(f"{TOKEN}:".encode()).decode()


def get(path, **params):
    url = f"{BASE}/{path}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"Authorization": AUTH})
    with urllib.request.urlopen(req) as resp:  # nosec B310 - URL locale fixe
        return json.load(resp)


def main():
    measures = get(
        "measures/component",
        component="tiwap",
        metricKeys="ncloc,vulnerabilities,security_hotspots,bugs,code_smells,"
        "security_rating,reliability_rating,sqale_rating",
    )["component"]["measures"]
    issues = get("issues/search", componentKeys="tiwap", ps=500,
                 impactSoftwareQualities="SECURITY", issueStatuses="OPEN,CONFIRMED")
    hotspots = get("hotspots/search", project="tiwap", ps=500)

    print("== Mesures")
    for m in measures:
        print(f"  {m['metric']}: {m['value']}")

    print(f"\n== Problèmes de sécurité ouverts : {issues['total']}")
    for i in issues["issues"]:
        impact = ",".join(x["severity"] for x in i.get("impacts", []))
        loc = f"{i['component'].split(':', 1)[1]}:{i.get('line')}"
        print(f"  {i['key']} | {i['rule']} | {impact} | {loc} | {i['message']}")

    print(f"\n== Security Hotspots : {hotspots['paging']['total']}")
    for h in hotspots["hotspots"]:
        loc = f"{h['component'].split(':', 1)[1]}:{h.get('line')}"
        print(f"  {h['key']} | {h['ruleKey']} | {h['vulnerabilityProbability']} | "
              f"{h['securityCategory']} | {loc} | {h['message']}")

    if len(sys.argv) > 1:
        with open(sys.argv[1], "w", encoding="utf-8") as f:
            json.dump({"measures": measures, "issues": issues["issues"],
                       "hotspots": hotspots["hotspots"]}, f, indent=2, ensure_ascii=False)


if __name__ == "__main__":
    main()
