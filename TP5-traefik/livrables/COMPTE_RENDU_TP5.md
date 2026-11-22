# TP5 - Reverse proxy et load balancing avec Traefik

Contexte DevTech Solutions, appliqué au fil rouge NOVA SERVICES · Réalisé le 16/11/2026 sur Docker Desktop (Engine 29.1.3) · Traefik 3.7.19.

Traefik route 3 applications par nom d'hôte sur un point d'entrée unique, répartit app1 en round-robin sur 2 instances (50/50 sur 100 requêtes) et sort automatiquement une instance en panne grâce au contrôle de santé. Tout le trafic applicatif passe en HTTPS avec un certificat vérifié sans `curl -k`, TLS 1.2 minimum. L'application privée app3 exige une authentification et vit sur un réseau séparé. Les 5 critères d'acceptation de sécurité sont vérifiés par des tests (section 3).

## 1. Écart avec l'énoncé : version de Traefik

L'énoncé impose `traefik:v3.5.2`. Avec cette version, la phase 1 fonctionne, mais dès l'activation du provider Docker, Traefik boucle sur l'erreur suivante :

```
ERR pkg/provider/docker/pdocker.go:85 > Failed to retrieve information of the docker client and server host
error="Error response from daemon: API returned a 400 (Bad Request) but provided no error-message" providerName=docker
```

Docker Engine 29 refuse les clients d'API antérieurs à 1.44, et Traefik 3.5.2 négocie une version plus ancienne : aucun router n'est créé et tout répond 404. Forcer `DOCKER_API_VERSION=1.44` sur le conteneur n'a eu aucun effet. Correction retenue : `traefik:v3.7.19`, dernière version v3 publiée, qui fonctionne sans erreur. Détail : [preuves/ecart-version-traefik.txt](preuves/ecart-version-traefik.txt).

Ce cas illustre un point de l'énoncé : une version figée doit être suivie et mise à jour de façon contrôlée. Une dépendance d'infrastructure (ici le moteur Docker) peut rendre un composant inutilisable sans qu'aucun fichier du projet n'ait changé.

## 2. Architecture finale

```
                    Clients (navigateur, curl)
                               │
            :80 (web)  ──────────┼──────────  :443 (websecure, TLS ≥ 1.2, cert. AC locale)
                               ▼
  ┌──────────────────────── Traefik 3.7.19 ────────────────────────┐
  │ providers : docker (exposedByDefault: false) + file (TLS, middlewares)
  │ web       : tout router HTTP → middleware redirect-to-https     │
  │ dashboard / API : 127.0.0.1:8080 uniquement                     │
  └────────┬───────────────────────┬───────────────────────┬────────┘
           │ réseau frontend        │ réseau frontend        │ réseau tp5-app3 (internal)
           ▼                        ▼                        ▼
   app1.localhost            app2.localhost           app3.localhost
   security-headers          security-headers         auth-app3 (BasicAuth)
   rate-limit                rate-limit               security-headers, rate-limit
   service app1 (healthcheck /, 5 s)                  service app3
     ├── nginx-app1           nginx-app2              nginx-app3
     └── nginx-app1b

   nginx-interne : sur frontend, SANS traefik.enable=true → aucune route
```

| Fichier | Rôle |
| --- | --- |
| [docker-compose.yml](../docker-compose.yml) | Traefik + 5 Nginx (app1, app1b, app2, app3, interne), réseaux, labels de routage |
| [config/traefik.yaml](../config/traefik.yaml) | Configuration statique : entrypoints, API/dashboard, providers docker et file, journaux |
| [config/dynamic/securite.yaml](../config/dynamic/securite.yaml) | Configuration dynamique : certificat, options TLS, middlewares |
| `certs/`, `secrets/` | AC locale, certificat serveur, fichier htpasswd et identifiants app3. Droits `700`/`600`, exclus de Git |
| [api_traefik.py](api_traefik.py) | Liste routers et services via l'API du dashboard |

**Durcissement des applications** : image `nginxinc/nginx-unprivileged:stable` (utilisateur `nginx`, uid 101, port interne 8080), système de fichiers en lecture seule, `cap_drop: ALL`, `no-new-privileges`, contenu monté en lecture seule, aucun port publié. Traefik : lecture seule, `no-new-privileges`.

## 3. Critères d'acceptation

| Critère | Résultat | Preuve |
| --- | --- | --- |
| Traefik démarre correctement | Oui, 0 erreur dans les journaux (v3.7.19) | [phases2-5-routage.txt](preuves/phases2-5-routage.txt) |
| Dashboard accessible dans le laboratoire | `http://localhost:8080/dashboard/` → 200 | [phase1-traefik.txt](preuves/phase1-traefik.txt) |
| Deux applications découvertes automatiquement | Routers `app1@docker` et `app2@docker`, statut `enabled` | phases2-5 |
| Accès par nom d'hôte | `app1.localhost` → App1, `app2.localhost` → App2 ; même port 80 | phases2-5 |
| Pas d'exposition sans autorisation explicite | `nginx-interne` (label de route mais sans `traefik.enable=true`) : aucun router, `Host: interne.localhost` → 404 | phases2-5 |
| Routes et services visibles dans le dashboard | `/api/http/routers` et `/api/http/services` | phases2-5 |
| Troisième instance pour le load balancing | `app1b` ajoutée, service app1 à 2 serveurs | [phase6-load-balancing.txt](preuves/phase6-load-balancing.txt) |
| Sécurité - aucun port Nginx publié | `PortBindings={}` pour tous les Nginx | phases2-5 |
| Sécurité - conteneur sans `traefik.enable=true` sans route | Vérifié (`nginx-interne`) | phases2-5 |
| Sécurité - dashboard et API inaccessibles depuis une machine non autorisée | Via l'IP du Mac sur le réseau local, port 8080 → connexion refusée ; via le port 80 public (`/dashboard/`, `/api`) → 404 ; seul `127.0.0.1:8080` → 200 | [phases7-8-https-securite.txt](preuves/phases7-8-https-securite.txt) §7 |
| Sécurité - aucun secret dans les labels ni dans Git | 0 occurrence de mot de passe, jeton ou clé dans les labels ; `certs/` et `secrets/` ignorés par Git | phases7-8 §9 |
| Sécurité - certificat vérifié sans `curl -k` | `curl --cacert certs/ca.crt https://app1.localhost` → `SSL certificate verify ok`, `subjectAltName matched` ; sans l'AC → refus `(60)` | phases7-8 §2 |

Les preuves de la phase 1 ont été produites avec la v3.5.2. Celles de la phase 6 datent d'avant le durcissement : image `nginx:stable`, port 80, HTTP. Les tests HTTPS et sécurité ([phases7-8](preuves/phases7-8-https-securite.txt), [phase8-sante-debit](preuves/phase8-sante-debit.txt)) portent sur l'architecture finale.

## 4. Exercices

### Exercice 1 - Déploiement initial

Réseau `frontend` créé (`docker network create frontend`), Traefik déployé, dashboard accessible sur `http://localhost:8080/dashboard/` (200).

Ports exposés : `0.0.0.0:80`, `0.0.0.0:443` (points d'entrée publics) et `127.0.0.1:8080` (dashboard, machine locale uniquement).

**Entrypoint vs router** : l'entrypoint est la porte réseau d'entrée (un port et un protocole, par exemple `web` sur `:80`). Le router est la règle qui, pour une requête arrivée par un entrypoint, choisit la destination (`Host(app1.localhost)` → service `app1`). Un entrypoint reçoit le trafic de nombreux routers.

### Exercice 2 - Routage par nom d'hôte

`curl http://app1.localhost` → « App1 - Bonjour depuis App1 », `curl http://app2.localhost` → « App2 - Bonjour depuis App2 », sur le même port 80. Routers et services visibles dans le dashboard et l'API (`app1@docker` → `http://172.27.0.4:80`, `app2@docker` → `http://172.27.0.5:80`). Un nom d'hôte inconnu reçoit 404.

### Exercice 3 - Load balancing

`app1b` reprend exactement les noms de router et de service d'app1. Le service `app1` contient alors 2 serveurs. Sur 100 requêtes : 50 vers l'instance A, 50 vers l'instance B, en alternance stricte (round-robin pondéré, poids égaux par défaut).

- **Instance arrêtée** (`docker stop`) : le provider Docker la retire du service, et 10 requêtes sur 10 réussissent.
- **Instance figée** (`docker pause`, le conteneur existe toujours) : c'est le contrôle de santé qui la marque `DOWN`, et 10 requêtes sur 10 réussissent. Elle repasse `UP` au rétablissement.

**Load balancing vs routage par nom d'hôte** : le routage choisit *quelle application* reçoit la requête, selon une règle (`Host`). Le load balancing choisit *quelle instance* de cette application la traite. Le premier sépare des services différents, le second répartit la charge et assure la continuité d'un même service.

### Exercice 4 - Sécurité

**Risque de `api.insecure: true`** : l'API et le dashboard sont servis sur l'entrypoint dédié `:8080`, sans authentification ni TLS. Quiconque joint ce port voit toute la configuration : domaines, adresses IP internes, middlewares appliqués ou absents. C'est une carte idéale pour préparer une attaque. Ici, le port n'est publié que sur `127.0.0.1` (vérifié : refusé depuis l'IP réseau du Mac).

**Pourquoi le socket Docker est sensible** : `/var/run/docker.sock` donne accès à l'API complète du moteur Docker. Celui qui y accède peut créer un conteneur privilégié montant `/` de l'hôte, donc prendre le contrôle de la machine. Le suffixe `:ro` ne protège que le fichier socket lui-même, pas les appels API qui transitent par lui : ce n'est pas une API en lecture seule. Une faille dans Traefik deviendrait donc une compromission de l'hôte.

**Protéger le dashboard** (approche proposée) :
1. `api.insecure: false` et plus de publication du port 8080 ;
2. un router dédié `traefik.<domaine-admin>` vers le service `api@internal`, sur `websecure` uniquement ;
3. les middlewares d'authentification (BasicAuth via un fichier protégé, ou mieux ForwardAuth vers Keycloak avec MFA, cohérent avec le SI de NOVA) et `ipAllowList` limité au réseau d'administration ou au VPN ;
4. pour le socket : un proxy de socket (par exemple `tecnativa/docker-socket-proxy`) qui n'autorise que les lectures nécessaires (`CONTAINERS=1`, `NETWORKS=1`, tout le reste refusé), sur un réseau interne non publié.

**`traefik.enable=true` plutôt que l'exposition automatique** : avec `exposedByDefault: false`, un conteneur n'est publié que si on le décide explicitement. Sinon, toute base de données ou interface d'administration démarrée sur le réseau deviendrait accessible par erreur. Le test `nginx-interne` le prouve : un label de route sans `traefik.enable=true` ne crée rien. Limite : toute personne qui peut créer des conteneurs ou modifier leurs labels peut aussi s'exposer elle-même, d'où la restriction des droits sur Docker et les pipelines.

**TLS activé vs certificat valide** : `tls=true` sur un router active le chiffrement, mais si aucun certificat adapté n'est fourni, Traefik présente son certificat auto-signé par défaut. Le trafic est chiffré mais le client ne peut pas savoir s'il parle au bon serveur (attaque de l'homme du milieu). Un certificat valide correspond au nom demandé, n'est pas expiré et est signé par une autorité de confiance pour le client. C'est vérifié ici sans `-k`, et le refus sans l'AC locale le démontre.

### Exercice 5 - Évolution de l'architecture

L'architecture de la section 2 répond à chaque besoin et a été déployée et testée, pas seulement proposée :

| Besoin | Mise en œuvre | Vérification |
| --- | --- | --- |
| Trois applications différentes | app1, app2, app3 | 3 routers HTTPS actifs |
| Deux instances pour l'application principale | app1 + app1b, même service, labels partagés par ancre YAML | 50/50 en round-robin |
| Une route HTTPS | Routers `*-secure` sur `websecure`, `tls=true`, certificat de l'AC locale via le provider file, `minVersion: VersionTLS12`, `sniStrict` | Vérification sans `-k` ; TLS 1.1 refusé, TLS 1.2 et 1.3 acceptés |
| Un middleware d'authentification | `auth-app3` (BasicAuth, `usersFile` monté depuis `secrets/`, hash apr1, `removeHeader`) | Sans identifiant → 401, mauvais mot de passe → 401, bons identifiants → 200 |
| Politique de santé et de disponibilité | `healthcheck` (path `/`, intervalle 5 s, timeout 2 s) sur le service app1 + `restart: unless-stopped` | Instance figée → `DOWN`, 0 erreur client ; rétablissement → `UP` |
| Dashboard non accessible publiquement | Port 8080 lié à `127.0.0.1` ; ni `/dashboard` ni `/api` sur les entrypoints publics | Refus depuis l'IP réseau, 404 via le port 80 |

Labels essentiels (extrait, voir le fichier Compose) :

```yaml
- "traefik.http.routers.app1-secure.rule=Host(`app1.localhost`)"
- "traefik.http.routers.app1-secure.entrypoints=websecure"
- "traefik.http.routers.app1-secure.tls=true"
- "traefik.http.routers.app1-secure.middlewares=security-headers@file,rate-limit@file"
- "traefik.http.services.app1.loadbalancer.healthcheck.path=/"
- "traefik.http.routers.app3-secure.middlewares=auth-app3@file,security-headers@file,rate-limit@file"
```

Protections ajoutées en plus des besoins listés :
- **Redirection** HTTP → HTTPS (301) sur tous les routers `web` ;
- **En-têtes de sécurité** : CSP, `X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy`, `Permissions-Policy`, HSTS limité à un jour en laboratoire, et suppression de l'en-tête `Server` ;
- **Limitation de débit** : moyenne 20/s, rafale 40. Sur 120 requêtes en rafale, 43 passent et 77 reçoivent un 429 ;
- **Segmentation** : app3 sur le réseau `tp5-app3` (`internal: true`). app1 ne peut pas résoudre `nginx-app3`, alors qu'elle joint app2 sur le réseau partagé `frontend`.

## 5. Cartographie exploitable pour la sécurité

Reprise du tableau de l'énoncé avec l'état constaté dans ce laboratoire. P1 = à traiter avant toute exposition hors du laboratoire ; P2 = durcissement et exploitation.

| Composant ou flux | Protection attendue | État dans le laboratoire | Preuve | Responsable proposé | Priorité |
| --- | --- | --- | --- | --- | --- |
| Clients → Traefik (80/443) | HTTPS valide, exposition limitée, authentification des applications privées | Fait : HTTPS vérifié, redirection 301, TLS ≥ 1.2, app3 authentifiée. Ports 80/443 publiés sur toutes les interfaces (requis par l'énoncé) | phases7-8 §1-5 | DevOps / Réseau | P1 |
| Administrateurs → dashboard et API | Accès local en TP ; réseau privé ou VPN + authentification en production | Fait pour le laboratoire : 127.0.0.1 seulement, refus distant vérifié. `api.insecure` reste à retirer en production (exercice 4) | phases7-8 §7 | DevOps | P1 |
| Traefik → API Docker | Accès filtré minimal, aucun accès depuis les applications | Partiel : socket monté uniquement dans Traefik (0 montage dans les Nginx), mais sans proxy de filtrage | phases7-8 §9 | Administrateur système | P1 |
| Traefik → app1 et app1b | Aucun port publié, contrôles de santé | Fait : `PortBindings={}`, healthcheck actif, panne testée | phase8-sante-debit | DevOps / équipe App1 | P1 |
| Traefik → app2, puis app3 | Labels explicites, séparation réseau selon la confiance | Fait : `exposedByDefault: false`, app3 isolée (`tp5-app3`, internal). app1 et app2 partagent encore `frontend` | phases7-8 §6 | DevOps / équipes applicatives | P1 |
| Configurations et labels | Droits restreints, revue, versionnement sans secret | Partiel : dépôt Git sans secret (`.gitignore`), revue de code à organiser | `.gitignore` | DevOps | P1 |
| Certificats et secrets | Stockage protégé, accès minimal, renouvellement | Partiel : droits `700`/`600`, montés en lecture seule. Certificats de 30 jours, renouvellement manuel | `ls -la certs secrets` | DevOps / Sécurité | P1 |
| Images et conteneurs | Versions identifiées, privilèges réduits, analyse | Partiel : Nginx non-root, lecture seule, `cap_drop: ALL`. Versions par tag (`stable`, `v3.7.19`) mais pas par digest. Analyse d'images non faite ici (Trivy, comme au TP4) | phases7-8 §8 | DevOps | P1 |
| Journaux et supervision | Accès restreint, rotation, alertes | À faire : `accessLog` activé (sortie standard), niveau INFO. Ni rotation ni alerte | - | Exploitation / Sécurité | P2 |
| Hôte Docker et instance Traefik | Sauvegarde, restauration, redondance | À faire : une seule instance Traefik et un seul hôte, donc point unique de défaillance | - | Infrastructure | P2 |

## 6. Questions de compréhension

1. **Reverse proxy ?** Un serveur placé devant les applications. Il reçoit les requêtes des clients et les transmet au bon backend, en masquant l'organisation interne.
2. **Reverse proxy vs load balancer ?** Le reverse proxy choisit *quelle application* reçoit la requête (routage, TLS, en-têtes). Le load balancer répartit les requêtes entre *plusieurs instances* d'une même application. Traefik fait les deux.
3. **Rôle de Traefik dans une architecture Docker ?** Point d'entrée unique qui découvre les conteneurs autorisés via le provider Docker, construit les routes à partir de leurs labels, termine le TLS, applique des middlewares et répartit la charge.
4. **Configuration statique vs dynamique ?** La statique est lue au démarrage (entrypoints, providers, API, journaux) et sa modification exige un redémarrage. La dynamique (routers, services, middlewares, TLS) est rechargée à chaud depuis les providers.
5. **À quoi sert un provider ?** À fournir la configuration dynamique : le provider Docker lit les labels des conteneurs, le provider file lit des fichiers YAML (certificats, middlewares partagés).
6. **Rôle d'un entrypoint ?** Définir sur quel port et protocole Traefik écoute (`web` :80, `websecure` :443).
7. **Router vs service ?** Le router décide où va une requête (règle + entrypoint + middlewares). Le service est la destination : le groupe de serveurs backend et sa répartition.
8. **Pourquoi des labels Docker ?** Pour déclarer la configuration de routage à côté du conteneur concerné, sans fichier central à modifier. Traefik la découvre automatiquement au démarrage du conteneur.
9. **Intérêt de `exposedByDefault: false` ?** Aucun conteneur n'est publié sans `traefik.enable=true` explicite (testé avec `nginx-interne`). Cela évite d'exposer par accident une base ou un outil interne.
10. **Comment Traefik découvre-t-il un nouveau conteneur ?** Il écoute les événements de l'API Docker. Au démarrage d'un conteneur, il lit ses labels et crée ou met à jour les routes sans redémarrage, comme pour `app1b`, pris en compte en quelques secondes.
11. **Routage vs load balancing ?** Le routage sélectionne l'application (règle `Host`). Le load balancing sélectionne l'instance au sein de cette application.
12. **Pourquoi surveiller la santé des backends ?** Pour retirer une instance qui ne répond plus avant que les clients reçoivent des erreurs. Constaté ici : une instance figée était toujours « présente » pour Docker, et seul le healthcheck l'a sortie de la rotation.
13. **Pourquoi protéger le dashboard ?** Il expose toute la topologie : domaines, IP internes, services, middlewares présents ou absents. C'est une aide précieuse pour un attaquant.
14. **Pourquoi un router TLS ne garantit-il pas un certificat valide ?** `tls=true` active le chiffrement. Sans certificat adapté, Traefik sert un certificat auto-signé par défaut, que les clients ne peuvent pas vérifier.
15. **Ajouter une instance sans changer le point d'entrée client ?** Démarrer un conteneur avec les mêmes noms de router et de service (ou augmenter le nombre de réplicas). Traefik l'ajoute au service ; l'URL reste la même.
16. **Pourquoi `Host(...)` n'est-il pas une authentification ?** L'en-tête `Host` est choisi librement par le client (`curl -H "Host: …"`). La règle sélectionne une application, elle ne vérifie pas qui la demande.
17. **Pourquoi `docker.sock:ro` n'est-il pas une API en lecture seule ?** `:ro` interdit d'écrire dans le *fichier* socket, mais les requêtes HTTP qui passent par ce socket, y compris créer ou démarrer des conteneurs, restent possibles.
18. **Pourquoi protéger l'API autant que le dashboard ?** Le dashboard n'est qu'une interface au-dessus de la même API (`/api/http/routers`…). Protéger l'un sans l'autre laisse les mêmes informations accessibles.
19. **Réseau partagé vs segmentation ?** Sur un réseau partagé, toutes les applications se joignent entre elles (app1 → app2 vérifié). La segmentation place les applications de confiance différente sur des réseaux distincts, que seul Traefik rejoint (app1 → app3 impossible).
20. **Pourquoi deux instances sur le même hôte ne suffisent-elles pas à la haute disponibilité ?** Elles partagent l'hôte, le moteur Docker et l'instance Traefik : une panne de la machine ou de Traefik coupe tout. La haute disponibilité demande plusieurs hôtes et plusieurs proxys.
21. **Quelles preuves vérifient qu'un contrôle fonctionne ?** Un test qui doit échouer quand le contrôle est en place : 401 sans identifiants, refus sans l'AC, 404 pour un conteneur non autorisé, connexion refusée depuis l'extérieur, 429 au-delà du débit, instance `DOWN` exclue. Un simple 200 ne prouve rien sur la sécurité.
