# NOVA SERVICES - API Gateway et microservices sécurisés

TP : architecture microservices FastAPI (Users, Orders) derrière une API Gateway sécurisée, déployée avec Docker Compose et automatisée avec GitLab CI/CD.

## Structure

```
api/
├── users/            # Service Users (port interne 8000)
├── orders/           # Service Orders (port interne 8000)
├── gateway/          # API Gateway : auth Bearer, timeout, agrégation BFF
├── tests/            # Tests pytest de la Gateway (8 tests)
├── docs/             # Preuves : sorties des commandes, scan Trivy
├── docker-compose.yml
├── .gitlab-ci.yml    # test + audit des dépendances, puis build + Trivy + push
├── requirements-dev.txt
├── .env.example      # Modèle (le vrai .env n'est jamais commité)
├── .dockerignore
└── .gitignore
```

Les dépendances sont épinglées (`fastapi==0.162.0`, `uvicorn==0.54.0`, `httpx==0.28.1`) pour des builds reproductibles.

## Lancer le projet

```bash
cp .env.example .env
sed -i '' "s/COLLER_ICI_LE_JETON_GENERE/$(openssl rand -hex 32)/" .env   # macOS
docker compose up --build -d
docker compose ps
```

Tester :

```bash
set -a; source .env; set +a
curl -i http://localhost:3000/users                                              # 401
curl -i -H "Authorization: Bearer $GATEWAY_TOKEN" http://localhost:3000/users    # 200
curl -i -H "Authorization: Bearer $GATEWAY_TOKEN" http://localhost:3000/orders   # 200
curl -i -H "Authorization: Bearer $GATEWAY_TOKEN" http://localhost:3000/profile/1   # 200 (BFF)
curl -i -H "Authorization: Bearer $GATEWAY_TOKEN" http://localhost:3000/profile/999 # 404
curl -i http://localhost:3000/health                                             # 200
```

Tests unitaires :

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
GATEWAY_TOKEN=ci-test-token .venv/bin/python -m pytest -q
```

| Test | Vérifie |
| --- | --- |
| `test_health_is_public` | `/health` répond sans jeton |
| `test_users_requires_authentication` | 401 sans en-tête `Authorization` |
| `test_users_with_invalid_token` | 401 avec un mauvais jeton |
| `test_token_without_bearer_prefix_is_rejected` | 401 si le préfixe `Bearer ` manque |
| `test_profile_aggregates_user_and_orders` | Agrégation BFF : Alice + commandes 101 et 103 |
| `test_profile_unknown_user` | 404 pour un utilisateur inexistant |
| `test_backend_down_returns_generic_502` | Service injoignable : 502 générique, sans URL interne ni détail technique |
| `test_missing_token_configuration_refuses_access` | Sans `GATEWAY_TOKEN` configuré, aucune route métier ne passe |

Résultat : 8 / 8 réussis. Les sorties réelles des commandes (endpoints et vérifications de sécurité) sont dans [docs/sorties-commandes.txt](docs/sorties-commandes.txt).

## Analyse des dépendances et des images

- **pip-audit** sur les trois `requirements.txt` : aucune vulnérabilité connue.
- **Trivy 0.76.2** sur les trois images ([docs/scan-trivy.txt](docs/scan-trivy.txt)) : le premier scan a trouvé 2 vulnérabilités HIGH corrigeables dans le paquet Debian `zlib1g` de l'image `python:3.12-slim` (dont CVE-2026-85091, dépassement de tampon). Même avec `--pull`, l'image officielle n'intégrait pas encore le correctif. Ajout de `apt-get upgrade` dans les Dockerfiles : 0 vulnérabilité HIGH/CRITICAL corrigeable après reconstruction.
- Il reste 47 vulnérabilités HIGH sans correctif publié dans les paquets Debian. Elles ne bloquent pas le pipeline (`--ignore-unfixed`) mais doivent être suivies : rescans réguliers et reconstruction dès qu'un correctif sort. Une image plus minimale (distroless, Alpine) réduirait ce nombre.

Dans le pipeline, `dependency_audit` bloque le build si une dépendance est vulnérable, et Trivy bloque le `push` d'une image qui contient une vulnérabilité HIGH ou CRITICAL corrigeable.

## Mesures de sécurité mises en place

| Mesure | Où |
|---|---|
| `.env` exclu de Git et des images | `.gitignore`, `.dockerignore` |
| Jeton Bearer obligatoire sur `/users`, `/orders`, `/profile/{id}`, comparaison à temps constant (`secrets.compare_digest`) | `gateway/main.py` |
| Secret fourni par variable d'environnement ; Compose refuse de démarrer s'il manque (`${GATEWAY_TOKEN:?}`) | `docker-compose.yml` |
| Timeout de 5 s vers les microservices | `gateway/main.py` |
| Erreurs backend masquées (502 générique) | `gateway/main.py` |
| Users/Orders sans port publié, réseau `backend` en `internal: true` | `docker-compose.yml` |
| Gateway publiée uniquement sur `127.0.0.1:3000` | `docker-compose.yml` |
| Utilisateur non-root (`appuser`, UID 10001), image `python:3.12-slim`, `pip --no-cache-dir` | `*/Dockerfile` |
| FS en lecture seule, `cap_drop: ALL`, `no-new-privileges` | `docker-compose.yml` |
| Healthchecks + `depends_on: service_healthy` | `docker-compose.yml` |
| Login au Registry via `CI_REGISTRY_*` (variables prédéfinies), images taguées `$CI_COMMIT_SHA` | `.gitlab-ci.yml` |

## Pipeline GitLab CI/CD

1. **test** (deux jobs en parallèle) :
   - `test` : `python:3.12-slim`, installe les dépendances et lance `pytest` (jeton fictif `ci-test-token`), rapport JUnit ;
   - `dependency_audit` : `pip-audit` sur les trois `requirements.txt`.
2. **build** : Docker-in-Docker, pour chaque service : construction, scan Trivy (blocage si une vulnérabilité HIGH/CRITICAL corrigeable est présente), puis push vers `$CI_REGISTRY_IMAGE/<service>:$CI_COMMIT_SHA`. Uniquement sur la branche par défaut. Nécessite un runner autorisant le mode privilégié.

Le pipeline n'a pas été exécuté sur GitLab (aucun dépôt distant). Les commandes de chaque job ont été jouées en local avec les mêmes options : 8 tests réussis, `pip-audit` sans vulnérabilité, Trivy en code 0 sur les trois images.

Images attendues :
```
registry.gitlab.com/<groupe>/<projet>/users:<commit-sha>
registry.gitlab.com/<groupe>/<projet>/orders:<commit-sha>
registry.gitlab.com/<groupe>/<projet>/gateway:<commit-sha>
```

## Questions de compréhension

### 1. Quels avantages l'API Gateway apporte-t-elle ?
Elle offre un point d'entrée unique : le client ne connaît qu'une URL (`localhost:3000`) et ignore l'organisation interne (noms, ports, nombre de services). Elle centralise les règles transverses - authentification, timeouts, gestion des erreurs, et potentiellement limitation de débit, journalisation, CORS - au lieu de les dupliquer dans chaque service. Elle réduit la surface d'attaque puisque seuls ses ports sont exposés. Enfin, avec le pattern BFF, elle agrège plusieurs réponses : `/profile/1` combine Users et Orders en une seule requête (appels parallèles via `asyncio.gather`), ce qui diminue le nombre d'allers-retours côté client, particulièrement utile sur mobile.

### 2. Quels sont les inconvénients d'une API Gateway ?
- **Point de défaillance unique** : si elle tombe, toute l'API est indisponible ; il faut la redonder (plusieurs instances + load balancer).
- **Latence supplémentaire** : chaque requête traverse un saut réseau de plus.
- **Risque de « monolithe distribué »** : si on y met trop de logique métier, elle devient complexe, couplée à tous les services et difficile à faire évoluer.
- **Coût d'exploitation** : supervision, gestion des secrets, mises à jour de sécurité, montée en charge - elle devient un composant critique.

### 3. Comment gérer l'authentification et la sécurité ?
- À la Gateway : valider les jetons (ici Bearer statique ; en production OAuth 2.0/OIDC avec JWT courts, vérification de signature, d'expiration et d'audience) et appliquer les autorisations (rôles/scopes, et vérifier qu'un utilisateur ne consulte que *son* profil - authentification ≠ autorisation).
- **HTTPS/TLS** dès que le trafic sort de l'environnement local ; idéalement mTLS entre services.
- **Secrets** hors du code : variables masquées/protégées GitLab, Vault ou gestionnaire de secrets, avec rotation.
- **Limitation de débit** et quotas contre les abus.
- **Isolation réseau** : services internes non exposés - mais un réseau privé n'est pas une authentification, donc les microservices doivent aussi vérifier les autorisations sensibles sur leurs données (défense en profondeur / zero trust).
- **Durcissement** des conteneurs (non-root, lecture seule, capacités supprimées) et analyse des dépendances et images (SAST, scan de vulnérabilités) dans la pipeline.

### 4. Quelle différence entre une API Gateway et un reverse proxy NGINX ?
Un reverse proxy (NGINX) travaille surtout au niveau du trafic HTTP : routage par chemin/hôte, terminaison TLS, répartition de charge, cache, compression, réécriture d'en-têtes. Une API Gateway est orientée gestion d'API : authentification et autorisation, quotas et rate limiting par client, gestion des clés/consommateurs, transformation de requêtes, versioning, et agrégation BFF (comme `/profile/{id}` qui combine deux services - chose qu'un reverse proxy classique ne fait pas). Les frontières se recouvrent : NGINX (avec modules/Lua, ou Kong qui est construit dessus) peut jouer le rôle d'API Gateway, et une Gateway s'appuie souvent sur un reverse proxy en frontal pour TLS.

## Checklist de sécurité

- [x] Le fichier `.env` est exclu de Git.
- [x] La Gateway exige un jeton sur les endpoints métier.
- [x] Users et Orders ne publient aucun port sur l'hôte.
- [x] Les communications internes passent par un réseau Docker dédié.
- [x] Les conteneurs tournent avec un utilisateur non-root.
- [x] Les requêtes vers les microservices ont un timeout.
- [x] Les erreurs backend ne révèlent pas de détails techniques.
- [x] La pipeline utilise les variables prédéfinies du Registry GitLab.
- [x] Les images sont taguées avec le SHA du commit.
- [x] Les images et dépendances sont analysées avant la production (`pip-audit` et Trivy dans le pipeline ; voir [docs/scan-trivy.txt](docs/scan-trivy.txt)).

**10 / 10.**


## Arrêter

```bash
docker compose down
```
