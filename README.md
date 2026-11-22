# TP NOVA SERVICES - Pilotage & amélioration continue de la sécurité

Tous les travaux du module, un sous-dossier par TP. Chaque TP est autonome : il a son propre code, son propre environnement Python et ses propres conteneurs. L'ensemble est versionné dans un seul dépôt Git. Modifier ou lancer un TP ne touche pas aux autres.

| Dossier | Sujet | Compte rendu | Docker |
| --- | --- | --- | --- |
| [TD1-analyse-SI](TD1-analyse-SI/) | Identifier le SI, les actifs critiques et les besoins de sécurité | [TD1_NOVA_SERVICES_SI_actifs_critiques.docx](TD1-analyse-SI/TD1_NOVA_SERVICES_SI_actifs_critiques.docx) | Non |
| [TP1-pre-commit](TP1-pre-commit/) | Sécuriser un dépôt Python avec les hooks pre-commit | [README](TP1-pre-commit/README.md) + [docs/](TP1-pre-commit/docs/) | Non |
| [TP2-sonarqube](TP2-sonarqube/) | Détection et correction d'une injection SQL avec SonarQube | [COMPTE_RENDU_TP2.md](TP2-sonarqube/livrables/COMPTE_RENDU_TP2.md) | Oui |
| [TP3-zap](TP3-zap/) | DAST avec OWASP ZAP | [COMPTE_RENDU_TP3.md](TP3-zap/livrables/COMPTE_RENDU_TP3.md) | Oui |
| [TP4-api-gateway](TP4-api-gateway/) | API Gateway et microservices sécurisés | [README](TP4-api-gateway/README.md) + [docs/](TP4-api-gateway/docs/) | Oui |
| [TP5-traefik](TP5-traefik/) | Reverse proxy et load balancing avec Traefik | [COMPTE_RENDU_TP5.md](TP5-traefik/livrables/COMPTE_RENDU_TP5.md) | Oui |

## Comment les TP restent isolés

- **Code et Git** : chaque sous-dossier est un projet séparé, dans un dépôt commun. TP2 et TP3 ont chacun leur propre copie de TIWAP : la correction de l'injection SQL (TP2, branche `fix/sql-injection-lab`) ne modifie pas l'application scannée par ZAP (TP3, version d'origine).
- **Environnements Python** : un `.venv` par TP (TP1, TP2, TP4), jamais partagé.
- **Docker** : chaque fichier Compose déclare un nom de projet fixe (`name:`). Conteneurs, réseaux et volumes sont donc préfixés et propres à chaque TP, quel que soit l'emplacement du dossier :

| TP | Projet Compose | Lancer depuis | Port sur la machine |
| --- | --- | --- | --- |
| TP2 | `tp-sonarqube-nova` | `TP2-sonarqube/` | `127.0.0.1:9000` (SonarQube) |
| TP3 | `tp3-zap` | `TP3-zap/TIWAP/` | `127.0.0.1:5001` (TIWAP en HTTPS) |
| TP4 | `tp-api-gateway-nova` | `TP4-api-gateway/` | `127.0.0.1:3000` (Gateway) |
| TP5 | `tp5-traefik` | `TP5-traefik/` | 80 et 443 (Traefik), `127.0.0.1:8080` (dashboard) |

Aucun port n'est partagé : les stacks des TP2 à TP5 ont été démarrées en même temps pour le vérifier, et toutes répondaient. Tous les ports sont liés à `127.0.0.1`, sauf 80/443 de Traefik, que l'énoncé du TP5 publie.

Le TP5 utilise en plus le réseau Docker externe `frontend` (créé par `docker network create frontend`, comme dans l'énoncé) et son propre réseau `tp5-app3`. Aucun autre TP ne s'y connecte.

## CI GitLab

Le fichier [.gitlab-ci.yml](.gitlab-ci.yml) à la racine déclenche un pipeline enfant par TP qui a sa propre CI : TP1 (pre-commit, Bandit, pip-audit, pytest), TP3 (scan ZAP) et TP4 (tests, audit, build, Trivy, publication dans le Container Registry). Chaque pipeline enfant ne se lance que si des fichiers de son TP changent. TP3 et TP4 ont besoin d'un runner qui autorise Docker-in-Docker.

## Relancer un TP

```bash
cd TP2-sonarqube && docker compose up -d          # SonarQube : http://localhost:9000
cd TP3-zap/TIWAP && docker compose up -d          # TIWAP : https://localhost:5001
cd TP4-api-gateway && docker compose up -d        # Gateway : http://localhost:3000
cd TP5-traefik && docker compose up -d            # https://app1.localhost, dashboard http://localhost:8080
docker compose down                                # dans le dossier du TP, pour l'arrêter
```

Les fichiers `.env` (mots de passe et jetons de laboratoire), ainsi que `certs/` et `secrets/` du TP5 (autorité de certification locale, clés privées, identifiants), restent dans leur TP et sont exclus de Git.
