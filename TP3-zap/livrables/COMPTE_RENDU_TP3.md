# TP3 - DAST avec OWASP ZAP sur TIWAP

NOVA SERVICES · Cible : TIWAP, laboratoire local volontairement vulnérable, jamais exposé · Scan réalisé le 15/11/2026 avec l'image `ghcr.io/zaproxy/zaproxy:stable` (Baseline Scan, passif).

le Baseline Scan a exploré 19 URL et levé 15 types d'alertes (0 FAIL, 15 WARN, 53 règles passées). L'alerte la plus grave n'est pas classée en tête par ZAP : `POST /login` renvoie une page d'erreur du débogueur Werkzeug avec le code source, une requête SQL et une console interactive (`EVALEX = true`). Une vérification manuelle le confirme. Aucune injection SQL n'a été détectée : c'est attendu, car un scan passif n'envoie pas de charge d'attaque.

## 1. Déploiement et écarts par rapport à l'énoncé

| Élément | Énoncé | Réalisé | Raison |
| --- | --- | --- | --- |
| Port web | `127.0.0.1:5000:5000` | `127.0.0.1:5001:5000` | Le port 5000 de macOS est occupé par AirPlay (ControlCenter). Exposition toujours limitée à la machine locale |
| Port MongoDB | Retirer `27017:27017` | Retiré | MongoDB joignable seulement par `db` sur le réseau Compose |
| Cible ZAP | `http://app:5000` | `https://app:5000` | TIWAP démarre en HTTPS (`ssl_context`, `app.py:913`) avec son certificat auto-signé |
| Rapports | `-r /zap/wrk/zap-report.html` | `-r zap-report.html -J zap-report.json` | La version actuelle de ZAP préfixe déjà `/zap/wrk/` ; le chemin de l'énoncé échoue (`NoSuchFileException /zap/wrk/zap/wrk/zap-report.html`) |
| `version: "2"` | Présent | Supprimé | Attribut obsolète signalé par Docker Compose v2 |

Fichier Compose modifié : [TIWAP/docker-compose.yml](../TIWAP/docker-compose.yml) (copie dans [preuves/docker-compose.yml.copie](preuves/docker-compose.yml.copie)).

**Preuve que TIWAP fonctionne** ([preuves/tiwap-fonctionne.txt](preuves/tiwap-fonctionne.txt)) : les 3 services `app`, `db` et `zap` sont démarrés, `https://localhost:5001/` répond HTTP 200 avec le titre `TIWAP`.

**Question 1 - Pourquoi vérifier l'application avant de lancer ZAP ?** ZAP n'analyse que ce qu'il reçoit. Si l'application ne répond pas ou renvoie des erreurs de démarrage, le scan se termine « sans alerte », ce qui donnerait une fausse impression de sécurité. Il faut aussi s'assurer qu'on scanne bien la bonne cible, celle qu'on est autorisé à tester.

**Question 2 - Pourquoi ne pas exposer MongoDB à l'hôte ?** Le port 27017 publié sur toutes les interfaces rendrait la base joignable depuis le réseau local, avec les identifiants faibles du laboratoire (`username` / `password` dans le Compose). Seule l'application a besoin d'y accéder, et elle passe par le réseau Docker interne.

**Réseau** : depuis le conteneur ZAP, `localhost` désigne ZAP lui-même. La cible est donc le nom de service `app`, résolu par le DNS de Compose. Le navigateur, lui, passe par le port publié de l'hôte.

## 2. Commande de scan

```bash
docker compose exec zap zap-baseline.py -t https://app:5000 -m 2 -r zap-report.html -J zap-report.json
```

Sortie : 19 URL, `FAIL-NEW: 0  WARN-NEW: 15  PASS: 53`, code de sortie 2 (des avertissements ont été trouvés). Rapports : [preuves/zap-report.html](preuves/zap-report.html), [preuves/zap-report.json](preuves/zap-report.json), console : [preuves/zap-console.txt](preuves/zap-console.txt).

## 3. Alertes observées

Toutes les alertes ci-dessous figurent dans le rapport ; aucune n'est inventée. Risque et confiance sont ceux indiqués par ZAP.

| ID règle | Alerte | Risque (confiance) | URL principale | Preuve fournie par ZAP |
| --- | --- | --- | --- | --- |
| 10202 | Absence of Anti-CSRF Tokens | Medium (Low) | `GET /` | `<form method="post" action="/login">` |
| 10038 | Content Security Policy Header Not Set | Medium (High) | `GET /` et 4 autres | En-tête absent |
| 10020 | Missing Anti-clickjacking Header | Medium (Medium) | `GET /` | `X-Frame-Options` absent |
| 10099 | Source Code Disclosure - SQL | Medium (Medium) | `POST /login` | `SELECT username, password FROM users WHERE username …` |
| 90022 | Application Error Disclosure | Low (Medium) | `POST /login` | `HTTP/1.0 500 INTERNAL SERVER ERROR` |
| 10036 | Server Leaks Version Information | Low (High) | toutes les pages | `Werkzeug/2.0.3 Python/3.6.15` |
| 10035 | Strict-Transport-Security Header Not Set | Low (High) | toutes les pages | En-tête absent |
| 10021 | X-Content-Type-Options Header Missing | Low (Medium) | `GET /`, `index.css` | En-tête absent |
| 10063 | Permissions Policy Header Not Set | Low (Medium) | `GET /` | En-tête absent |
| 90004 | Cross-Origin-Embedder / Opener / Resource-Policy | Low (Medium) | `GET /` | En-têtes absents |
| 10027 | Information Disclosure - Suspicious Comments | Informational (Medium) | `POST /login` | `if dbm.check_login(username=username, password=` |
| 10111 | Authentication Request Identified | Informational (High) | `POST /login` | Formulaire `username` / `password` |
| 10109 | Modern Web Application | Informational (Medium) | `GET /` | Scripts JavaScript |
| 10049 | Storable and Cacheable Content | Informational (Medium) | `index.css`, `robots.txt` | `max-age=43200` |
| 10015 | Re-examine Cache-control Directives | Informational (Low) | `GET /` | Directive absente |

## 4. Vérifications manuelles

Chaque alerte importante a été rejouée par une simple requête HTTP, sans attaque ([preuves/verifications-manuelles.txt](preuves/verifications-manuelles.txt)).

1. **En-têtes** (`curl -skI https://localhost:5001/`) : la réponse ne contient que `Content-Type`, `Content-Length`, `Server: Werkzeug/2.0.3 Python/3.6.15` et `Date`. Aucun en-tête de sécurité n'est présent : les alertes 10038, 10020, 10035, 10021, 10063, 90004 et 10036 sont confirmées.
2. **Erreur sur `/login`** : un `POST` avec un compte inexistant renvoie HTTP 500 et la page du débogueur Werkzeug. Elle montre `TypeError: 'NoneType' object is not subscriptable`, les chemins `/app/app.py` ligne 67 et `/app/helper/db_manager.py` ligne 45, des extraits de code source et la requête SQL. Alertes 90022, 10099 et 10027 confirmées.
3. **Débogueur interactif** : la page d'erreur contient `EVALEX = true` et sert ses ressources (`?__debugger__=yes&cmd=resource&f=debugger.js` → 200). La console Python exécutable est donc activée et n'est protégée que par un code PIN, affiché dans les journaux du conteneur. ZAP l'a effleuré (URL `login?btn=Confirm+Pin&pin=ZAP`) sans le qualifier comme alerte grave. Le secret de session du débogueur a été masqué dans les preuves.
4. **`/app/app.py`** découverte par ZAP renvoie 404 : il n'y a pas de fuite directe du fichier source par cette URL (faux indice écarté).
5. **Certificat TLS** : auto-signé, `O=Hacked!`, `CN=TIWAP`, expiré depuis le 1er septembre 2022. `curl` sans `-k` le refuse (`self signed certificate`). ZAP ne le signale pas dans le Baseline Scan.

**Pourquoi une alerte doit être vérifiée - exemple de l'alerte 10099 « Source Code Disclosure - SQL »** : ZAP voit une requête SQL dans une réponse HTTP et lève une alerte de risque moyen. L'examen montre deux réalités différentes :

- la fuite d'information est réelle, et plus grave que ne l'indique ZAP : c'est un symptôme du débogueur exposé, qui permet d'exécuter du code ;
- la requête affichée (`... WHERE username = ?", (username,)`) est paramétrée : elle ne constitue pas une injection SQL. Conclure « injection SQL sur /login » à partir de cette alerte serait faux.

Une alerte est une observation. Seule la vérification du contexte permet d'en tirer une vulnérabilité, un niveau de gravité et la bonne correction. Le cas inverse existe aussi : le débogueur exécutable, le constat le plus grave, n'a pas d'alerte dédiée dans le rapport.

## 5. Tableau de qualification

| Alerte constatée | Risque indiqué | Vérification réalisée | Conclusion | Action envisagée |
| --- | --- | --- | --- | --- |
| 90022 Application Error Disclosure + 10099 Source Code Disclosure - SQL (`POST /login`) | Low / Medium | Rejoué : HTTP 500, débogueur Werkzeug, code source, `EVALEX = true` | Vulnérabilité confirmée, critique : mode debug en service, divulgation de code, console exécutable | Désactiver `debug=True`, gérer l'erreur `NoneType` dans `check_login`, page d'erreur générique |
| 10038 CSP absente, 10020 anti-clickjacking absent | Medium / Medium | `curl -I` : en-têtes absents sur toutes les pages | Confirmé. Risque réel élevé sur TIWAP, qui contient des XSS volontaires : la CSP en limiterait l'exploitation | Ajouter `Content-Security-Policy` et `frame-ancestors 'none'` (application ou reverse proxy) |
| 10202 Absence de jeton anti-CSRF | Medium (confiance Low) | Formulaire `/login` sans jeton ; SonarQube signalait déjà la désactivation de la protection CSRF (`app.py:28`) | Confirmé par croisement SAST / DAST | Réactiver la protection CSRF (Flask-WTF) |
| 10036 Version du serveur divulguée | Low | `Server: Werkzeug/2.0.3 Python/3.6.15` | Confirmé : Python 3.6 est en fin de vie depuis 2021, ce qui facilite la recherche de failles connues | Masquer l'en-tête via le reverse proxy ; surtout, migrer vers une version supportée |
| 10035 HSTS absent | Low | En-tête absent, et certificat auto-signé expiré | Confirmé, mais secondaire : HSTS n'a de sens qu'avec un certificat valide | Certificat valide d'abord, puis HSTS |

## 6. Croisement avec l'injection SQL étudiée au TP2

| | SonarQube (SAST, TP2) | ZAP Baseline (DAST, TP3) | Examen manuel et tests |
| --- | --- | --- | --- |
| Injection SQL `sqli_low` | Non détectée (pas de taint analysis en Community) | Non détectée (scan passif, et la page n'est pas atteinte sans session) | Confirmée : 5 comptes extraits |
| Protection CSRF | Détectée (`python:S4502`) | Détectée (10202) | Confirmée |
| Mode debug Flask | Détecté (`python:S4507`, gravité Low) | Effets observés (erreur 500, débogueur) | Confirmé, critique en exposition réelle |
| En-têtes HTTP, certificat | Non couverts | En-têtes détectés, certificat non signalé | Confirmés |

Aucun outil seul ne donne une vision complète. Le SAST voit le code mais pas la configuration en service. Le DAST voit le comportement mais seulement sur les pages atteintes, et sans attaque en mode passif. Les pages SQLi de TIWAP exigent une session (décorateur `@is_logged`) : un scan non authentifié ne les explore pas. Pour confirmer une injection SQL en DAST, il faudrait un scan actif authentifié, dans un environnement autorisé. La confirmation solide reste l'examen du code et les tests contrôlés.

## 7. Fiches de traitement - contexte NOVA SERVICES

| Champ | Fiche 1 | Fiche 2 | Fiche 3 |
| --- | --- | --- | --- |
| Référence | ZAP 90022 + 10099 (`POST /login`) | ZAP 10038 + 10020 | ZAP 10202 |
| Application | TIWAP (cible de laboratoire) | TIWAP | TIWAP |
| Actif métier analogue | Application de gestion des clients exposée via l'Ingress Kubernetes | Toutes les applications web exposées (gestion clients, portail) | Formulaires de l'application de gestion des clients |
| Impact | Exécution de code sur le serveur, lecture des secrets (Vault, base PostgreSQL), rebond dans le cluster | Exploitation facilitée des XSS (vol de session), clickjacking | Action effectuée à l'insu d'un utilisateur connecté (modification de données client) |
| Priorité | Critique : exposé à Internet, sans authentification, exécution de code | Élevée : exposé, données clients, mais exploitation conditionnée à une XSS | Moyenne : nécessite une victime connectée et une action ciblée |
| Responsable | Équipe de développement ; vérification par l'exploitation (config de déploiement) | Équipe DevOps (en-têtes au niveau Ingress / reverse proxy) | Équipe de développement |
| Échéance | 48 h, mesure immédiate : retirer `debug=True` et redéployer | 15 jours | 30 jours |
| Action | Désactiver le debug, gestion d'erreur propre, contrôle en CI interdisant `debug=True` (règle SonarQube S4507 bloquante) | Politique d'en-têtes de sécurité centralisée sur l'Ingress, CSP adaptée par application | Protection CSRF sur tous les formulaires d'état |
| Vérification | Nouveau scan ZAP : plus d'alerte 90022 ; `POST /login` renvoie une erreur générique ; revue de code | Nouveau scan ZAP sans alertes 10038 / 10020 ; `curl -I` | Nouveau scan sans 10202 + test manuel d'une requête sans jeton refusée |
| Statut | Ouvert | Ouvert | Ouvert |

## 8. Intégration GitLab CI

Fichier [TIWAP/.gitlab-ci.yml](../TIWAP/.gitlab-ci.yml), job `dast_zap` :

- démarre `app`, `db` et `zap` en Docker-in-Docker, sur le réseau du runner uniquement ;
- attend que TIWAP réponde (2 minutes maximum) avant de scanner ;
- lance le Baseline Scan et conserve `reports/` (HTML, JSON, journaux de l'application) comme artefacts pendant 30 jours ;
- ne bloque pas sur les WARN (alertes à qualifier), mais bloque sur les FAIL et les erreurs techniques (codes 1 et 3) ;
- arrête et supprime l'environnement dans `after_script`.

`reports/` est ajouté au `.gitignore` : les rapports vivent dans les artefacts, pas dans le dépôt.

**Limites** : le job n'a pas été exécuté sur GitLab (partie optionnelle du TP, pas de runner Docker-in-Docker disponible). Les commandes du job sont les mêmes que celles exécutées localement. Les rapports ZAP en artefact ne s'affichent pas dans le tableau de bord de vulnérabilités GitLab : il faudrait le format de rapport DAST attendu par GitLab, disponible selon l'édition.

## 9. Mini-tableau de bord - indicateurs DAST

| Indicateur | Définition et calcul | Source | Fréquence | Responsable | Décision permise |
| --- | --- | --- | --- | --- | --- |
| Vulnérabilités DAST confirmées ouvertes, par priorité | Alertes qualifiées « confirmées » non corrigées, par priorité métier | Rapports ZAP JSON + registre de qualification | Hebdomadaire | RSSI | Concentrer l'effort sur les priorités critiques |
| Vulnérabilités prioritaires hors délai | Confirmées critiques ou élevées dont l'échéance est dépassée | Registre (échéance, statut) | Hebdomadaire | RSSI | Escalader, bloquer une mise en production, ou accepter formellement le risque |
| Taux de corrections vérifiées par un nouveau scan | Corrections dont l'alerte a disparu au scan suivant / corrections déclarées | Comparaison de deux rapports JSON successifs | À chaque scan | Équipe sécurité | Refuser la clôture d'une correction non vérifiée |
| Couverture DAST des applications critiques | Applications critiques scannées dans le mois / applications critiques du registre des actifs | Pipelines GitLab + registre des actifs (TD1) | Mensuelle | Responsable DevOps | Ajouter le job DAST aux applications non couvertes |
| Taux d'échec technique des scans | Scans terminés en erreur (code 3, cible injoignable) / scans lancés | Artefacts et statut des jobs | Mensuelle | Responsable DevOps | Fiabiliser le pipeline : un scan en erreur ne doit pas passer pour un scan propre |

Le nombre d'alertes n'est pas un indicateur suffisant. Sur TIWAP, la majorité des 15 alertes concernent des en-têtes ; le constat le plus grave (débogueur exécutable) n'a pas d'alerte dédiée. Une hausse peut aussi refléter une meilleure couverture plutôt qu'une dégradation.

## 10. Conclusion - limites du DAST et complémentarité avec le SAST

Le Baseline Scan a été rapide (moins d'une minute) et utile : il a révélé des défauts de configuration en service que l'analyse du code ne voyait pas ou sous-estimait (absence de tous les en-têtes de sécurité, débogueur accessible en ligne, version de serveur obsolète). En revanche :

- il n'a pas détecté l'injection SQL connue de TIWAP : un scan passif n'envoie pas de charge, et les pages vulnérables exigent une session ;
- il ne voit que les URL découvertes (19 ici, sans authentification) ;
- sa gravité ne reflète pas toujours le risque réel (débogueur exécutable classé Low via l'erreur 500) ;
- certaines alertes demandent un examen pour ne pas conclure à tort (la requête SQL divulguée est paramétrée).

Le SAST (TP2) et le DAST (TP3) sont donc complémentaires : le SAST trouve tôt des défauts dans le code, le DAST confirme le comportement réel en service. Aucun des deux ne remplace l'examen humain, les tests et le croisement des résultats.

## 11. Questions de compréhension

1. **SAST vs DAST ?** Le SAST analyse le code source sans l'exécuter, tôt dans le cycle. Le DAST interagit avec l'application en fonctionnement, comme un client HTTP, et observe ses réponses.
2. **Pourquoi ZAP a-t-il besoin d'une application en fonctionnement ?** Il n'a pas accès au code : il découvre les pages, les formulaires et les en-têtes en envoyant des requêtes et en analysant les réponses.
3. **Pourquoi `https://app:5000` depuis le conteneur ?** Dans le conteneur ZAP, `localhost` est ZAP lui-même. `app` est le nom du service TIWAP sur le réseau Compose (ici en HTTPS, car TIWAP démarre avec TLS).
4. **Scan passif vs actif ?** Le passif observe les échanges sans modifier les requêtes : il est sans danger pour la cible. L'actif envoie des charges d'attaque (injection, XSS) : il peut modifier des données ou perturber l'application, donc il se réserve à un périmètre autorisé et préparé.
5. **Pourquoi le Baseline Scan ne garantit-il pas la détection d'une injection SQL ?** Il n'injecte rien. Il ne peut voir une injection que si une erreur SQL apparaît spontanément, et seulement sur les pages explorées (ici sans authentification).
6. **Alerte vs vulnérabilité confirmée ?** Une alerte est une observation automatique, à qualifier. Une vulnérabilité confirmée a été vérifiée dans son contexte (exploitabilité, impact). Exemple : l'alerte 10099 ne prouve pas une injection SQL, mais révèle un débogueur exposé.
7. **Prioriser une alerte sur une application métier critique ?** Combiner la criticité de l'application et des données, l'exposition, la facilité d'exploitation, l'impact CID et les mesures compensatoires, sans reprendre telle quelle la gravité ZAP.
8. **Pourquoi conserver les rapports dans GitLab CI ?** Pour garder une trace datée et liée au commit, comparer les scans dans le temps, prouver qu'une correction a été vérifiée, et ne pas versionner de rapports dans le dépôt.
9. **Éviter de publier une application vulnérable ?** Ports liés à `127.0.0.1` ou pas de port publié en CI, réseau Docker isolé, environnement détruit après le job, jamais de déploiement de la cible hors du laboratoire, pas de données réelles.
10. **Indicateurs de l'efficacité du processus de correction ?** Délai médian de correction, taux de corrections vérifiées par un nouveau scan, nombre de vulnérabilités prioritaires hors délai, taux de réouverture.
