# TP2 - Détection et correction d'une injection SQL avec SonarQube

NOVA SERVICES · Application étudiée : TIWAP (laboratoire volontairement vulnérable, jamais exposé) · Analyse réalisée le 15/11/2026 avec SonarQube Community Build 26.10.

SonarQube a relevé 31 problèmes de sécurité dans TIWAP, mais aucune injection SQL. L'injection de `sqli_low` a été trouvée par examen manuel du code, prouvée par des tests (5 comptes extraits avec `' OR '1'='1' --`), puis corrigée par une requête paramétrée. Les 6 tests de non-régression passent après correction.

## 1. Architecture déployée

```
Navigateur ── http://localhost:9000 ──► sonarqube (port publié sur 127.0.0.1 uniquement)
                                            │  JDBC  db:5432
                                            ▼
                                           db (PostgreSQL 16, aucun port publié)

scanner (sonar-scanner-cli, lancé à la demande) ── http://sonarqube:9000 ──► sonarqube
   └─ monte ./TIWAP en lecture dans /usr/src
Tous les conteneurs sont sur le réseau privé sonarnet ; données dans 4 volumes nommés.
```

| Fichier | Contenu |
| --- | --- |
| [compose.yaml](../compose.yaml) | Services `db`, `sonarqube`, `scanner` (profil `scan`), réseau `sonarnet`, volumes. Aucun secret : le mot de passe vient de `.env` |
| `.env` | `POSTGRES_PASSWORD` du laboratoire, exclu par `.gitignore`, non fourni dans le rendu |
| [TIWAP/sonar-project.properties](../TIWAP/sonar-project.properties) | Clé `tiwap`, sources, encodage, exclusions (`.git`, `uploads`, images, caches) |

Le jeton d'analyse a été passé uniquement par la variable `SONAR_TOKEN` au moment du scan. Il n'apparaît dans aucun fichier.

**Question 1 - Pourquoi PostgreSQL plutôt que stocker les données dans le conteneur SonarQube ?** Un conteneur est jetable : à sa recréation (mise à jour d'image), tout ce qui est écrit dans son système de fichiers est perdu. Une base PostgreSQL dédiée, sur un volume, conserve l'historique des analyses, les règles et les utilisateurs. Elle est aussi sauvegardable et supporte la charge, contrairement à la base H2 embarquée que SonarQube réserve aux essais.

**Question 2 - Pourquoi `http://sonarqube:9000` entre conteneurs et `http://localhost:9000` dans le navigateur ?** Dans un conteneur, `localhost` désigne le conteneur lui-même, pas la machine. Le scanner joint donc SonarQube par son nom de service, résolu par le DNS interne de Docker sur `sonarnet`. Le navigateur, lui, tourne sur l'hôte et passe par le port publié `127.0.0.1:9000`.

## 2. État initial des résultats

Mesures : 2 367 lignes de code, 31 vulnérabilités, 0 Security Hotspot, 5 bugs, 16 code smells, note de sécurité E (5.0). Export complet : [preuves/sonar-avant.txt](preuves/sonar-avant.txt) et [preuves/sonar-avant.json](preuves/sonar-avant.json).

Tableau des anomalies les plus pertinentes :

| Identifiant | Fichier et ligne | Règle | Type / gravité | Impact potentiel | Confiance après examen du code | Action |
| --- | --- | --- | --- | --- | --- | --- |
| 0e66bafd | app.py:29 | python:S6779 | Vulnérabilité, Blocker | Clé secrète Flask en dur : n'importe qui peut forger des cookies de session et usurper un compte | Confirmé | Corriger : clé dans l'environnement, puis rotation |
| f1610b33 | certificate/server.key:1 | secrets:S6706 | Vulnérabilité, Blocker | Clé privée TLS dans le dépôt : usurpation du serveur, déchiffrement | Confirmé | Révoquer, régénérer, retirer de l'historique |
| bb1e2aa5 | app.py:913 | python:S8392 | Vulnérabilité, Blocker | Application liée à `0.0.0.0` : joignable depuis tout le réseau | Confirmé | Lier à 127.0.0.1 ou derrière un reverse proxy |
| 2a22f758 | helper/auth.py:39 | python:S5659 | Vulnérabilité, High | JWT accepté sans vérification de signature : jeton forgé = accès | Confirmé (vulnérabilité volontaire du lab) | Corriger : vérifier la signature et l'algorithme |
| 1091f9b2 | app.py:28 | python:S4502 | Vulnérabilité, High | Protection CSRF désactivée | Confirmé | Réactiver la protection CSRF |
| 9c773c7b, 3aaf3111, a7b69a09 | app.py:723-731 | python:S4830 | Vulnérabilité, High | Certificats TLS non vérifiés : interception (MITM) | Confirmé | Activer la vérification |
| b35a0122, 26c2532b, e73d71aa | helper/db_manager.py:47-55, SQLi.py:151 | python:S4790 | Vulnérabilité, High | Mots de passe hachés en MD5, cassables rapidement | Confirmé | bcrypt ou Argon2 |
| 7e4663c6 | app.py:40 | python:S5247 | Vulnérabilité, Medium | Échappement automatique Jinja désactivé : XSS | Confirmé | Réactiver l'auto-escape |
| d3c51e58, 40939ae9 | helper/mongodb_manager.py:68-69 | python:S2068 | Vulnérabilité, Medium | Mots de passe en dur | À examiner (données de démonstration) | Documenter ou externaliser |
| 60bd3a67 | app.py:913 | python:S4507 | Vulnérabilité, Low | Mode debug Flask : console de débogage = exécution de code | Confirmé | Désactiver hors développement |
| - | vulnerabilities/SQLi.py:22-25 | (aucune) | Non signalé | Injection SQL sur le formulaire de connexion | Confirmé manuellement | Corrigé (section 4) |

### Absence de détection de l'injection SQL

Les injections SQL de TIWAP ne sont pas signalées par SonarQube. Deux vérifications expliquent pourquoi :

1. **Pas de taint analysis** : la règle d'injection qui suit le parcours de la donnée utilisateur (`pythonsecurity:S3649`) n'existe pas sur ce serveur. L'API `rules/repositories` ne liste pour Python que `python` et des imports externes (bandit, pylint…), et l'édition détectée est `community`.
2. **La règle `python:S2077` ne couvre pas `sqlite3`** : « SQL queries should not be dynamically formatted » est pourtant active dans le profil par défaut *Sonar way core*. Un fichier sonde ([preuves/sonde-s2077.py](preuves/sonde-s2077.py)), scanné dans un projet séparé, contient 3 cas : f-string directement dans `cursor.execute()`, chaîne formatée avec `%` puis passée à `execute()`, et curseur obtenu via une classe intermédiaire comme dans TIWAP. Aucun des 3 n'est signalé. Dans cette version, la règle ne reconnaît pas les appels du module `sqlite3` de la bibliothèque standard.

L'absence d'alerte ne prouve donc rien. Conformément au TP, l'anomalie a été recherchée et confirmée par examen manuel.

## 3. Examen manuel et mécanisme de la vulnérabilité

Recherche des pistes ([preuves/grep-sql.txt](preuves/grep-sql.txt)) :

```bash
grep -RInE "execute\(|SELECT|request\.args|request\.form" TIWAP --include="*.py"
```

`helper/db_manager.py` utilise partout des requêtes paramétrées (`?`) : ces requêtes ne sont pas vulnérables. En revanche, `vulnerabilities/SQLi.py` construit 6 requêtes par formatage de chaîne (`%`).

**Chemin de la donnée** pour l'anomalie étudiée :

1. `app.py:145-147` - route `POST /sql-injection`, niveau 0 : `username = request.form.get('username')` et `password = request.form.get('password')`, sans validation.
2. Appel `sqli.sqli_low(username=username, password=password)`.
3. `SQLi.py:22-25` - les deux valeurs sont insérées dans le texte SQL :

```python
stmt = "SELECT userid, username FROM users WHERE username='%s' AND password='%s'" \
       % (str(username), str(password))
result = cur.execute(stmt)
```

Avec `username = ' OR '1'='1' --`, la requête devient :

```sql
SELECT userid, username FROM users WHERE username='' OR '1'='1' --' AND password='x'
```

L'apostrophe ferme la chaîne, `OR '1'='1'` rend la condition toujours vraie, et `--` met en commentaire la vérification du mot de passe. La requête renvoie tous les utilisateurs. Une apostrophe isolée (`o'connor`) casse la requête, et l'exception SQLite est renvoyée telle quelle à l'utilisateur (`near "connor": syntax error`), ce qui fuite des informations sur la structure SQL.

**Preuve avant correction** ([preuves/tests-avant-correction.txt](preuves/tests-avant-correction.txt)) : 4 tests sur 6 échouent, dont :

```
AssertionError: Injection réussie, lignes renvoyées : [(1, 'admin'), (2, 'johndoe'), (3, 'chavaAlice'), (4, 'JenAlex'), (5, 'pconnor')]
```

## 4. Correction

Travail sur la branche `fix/sql-injection-lab` du dépôt TIWAP ; seule la fonction `sqli_low` est modifiée ([preuves/correction.diff](preuves/correction.diff)).

Code vulnérable :

```python
    try:
        stmt = "SELECT userid, username FROM users WHERE username='%s' AND password='%s'" \
               % (str(username), str(password))

        result = cur.execute(stmt)

    except sqlite3.OperationalError as e:
        return e
```

Code corrigé :

```python
    try:
        stmt = "SELECT userid, username FROM users WHERE username = ? AND password = ?"

        result = cur.execute(stmt, (str(username), str(password)))

    except sqlite3.Error:
        return "Erreur lors de la requête"
```

**Explication technique** :

- La structure SQL est désormais fixe. Les marqueurs `?` (syntaxe du pilote `sqlite3`) indiquent où vont les valeurs.
- Le pilote transmet `username` et `password` séparément, comme des valeurs. Une apostrophe ou `OR 1=1` reste un simple texte comparé à la colonne et ne peut plus changer la logique de la requête.
- Les erreurs SQL ne sont plus renvoyées à l'utilisateur : un message générique remplace l'exception détaillée.
- Le comportement fonctionnel est conservé : un utilisateur existant renvoie toujours « User Exists », un couple inconnu renvoie une liste vide.

Aucune validation par suppression de caractères n'a été ajoutée : elle ne remplace pas le paramétrage (voir `secure_login`, section 6).

## 5. Tests de non-régression

Fichier [TIWAP/tests/test_sqli_regression.py](../TIWAP/tests/test_sqli_regression.py). Chaque test travaille sur une copie temporaire de `TIWAP.db`.

| Test | Vérifie |
| --- | --- |
| `test_utilisateur_inconnu_ne_renvoie_rien` | Comportement normal conservé |
| `test_utilisateur_existant_comportement_conserve` | « User Exists » toujours renvoyé |
| `test_injection_ne_contourne_pas_l_authentification` (×3) | `' OR '1'='1' --` dans l'identifiant, dans le mot de passe, et `UNION SELECT` ne renvoient aucune ligne |
| `test_apostrophe_dans_le_nom_ne_provoque_pas_d_erreur_sql` | Pas d'erreur SQL ni de fuite d'information |

Résultat : 4 échecs / 6 avant correction, 6 / 6 réussis après ([preuves/tests-apres-correction.txt](preuves/tests-apres-correction.txt)).

```bash
python3 -m venv .venv && .venv/bin/pip install pytest
.venv/bin/pytest -v TIWAP/tests
```

## 6. Comparaison avant / après

| Critère | Avant correction | Après correction |
| --- | --- | --- |
| Anomalie étudiée | Injection SQL dans `sqli_low` (connexion niveau Low) | Corrigée |
| Règle concernée | Aucune règle SonarQube déclenchée (pas de taint analysis en Community, `python:S2077` ne couvre pas `sqlite3`) ; détection manuelle | Aucune règle : SonarQube ne voyait pas le problème, il ne peut pas voir sa disparition |
| Emplacement | `vulnerabilities/SQLi.py:22-25`, appelée par `app.py:147` | Même fonction, requête paramétrée |
| Code vulnérable présent ? | Oui (formatage `%` d'entrées utilisateur) | Non dans `sqli_low` ; oui dans les 5 autres fonctions du module |
| Tests de régression | 4 / 6 échouent ; 5 comptes extraits | 6 / 6 réussis |
| Résultats SonarQube | 31 vulnérabilités, note E | 31 vulnérabilités, note E (seul un problème MD5 change de ligne : 151 → 154) ([preuves/sonar-apres.txt](preuves/sonar-apres.txt)) |
| Risque résiduel | Élevé | Faible pour `sqli_low` ; élevé pour `sqli_medium`, `sqli_hard` et les 3 variantes « blind », volontairement laissées vulnérables pour le lab |

**Conclusion** : la correction est démontrée par le code et les tests, pas par le scanner, dont le résultat est inchangé parce qu'il ne détectait pas l'anomalie.

**Constat complémentaire** : `secure_login` (`SQLi.py:145`) supprime les guillemets puis utilise une f-string. Ce n'est probablement pas exploitable en l'état, mais c'est fragile, et SonarQube ne le signale pas non plus. C'est l'exemple type d'une validation par suppression de caractères qui ne remplace pas une requête paramétrée. À corriger de la même façon.

## 7. Fiche de traitement de l'anomalie - contexte NOVA SERVICES

| Champ | Valeur |
| --- | --- |
| Référence | NOVA-VULN-2026-014 · injection SQL `sqli_low` (détection manuelle, SonarQube muet) |
| Application | TIWAP, cible de laboratoire |
| Actif métier analogue | Application de gestion des clients (activité A) : formulaire de connexion branché sur PostgreSQL, exposé via l'Ingress Kubernetes |
| Données exposées | Comptes utilisateurs, et par extension données clients et contrats |
| Exposition | Internet (formulaire de connexion public), sans authentification préalable |
| Exploitabilité | Triviale : une charge connue, aucun prérequis |
| Impact | Confidentialité : extraction de la table des comptes. Intégrité : modification possible selon les droits du compte SQL. Disponibilité : requêtes coûteuses |
| Mesures compensatoires existantes | Aucune connue (pas de WAF confirmé) - à vérifier auprès de la DSI |
| Priorité | Critique : application exposée + données clients + exploitation triviale |
| Responsable de correction | Équipe de développement de l'application (propriétaire à désigner) ; validation : équipe sécurité |
| Échéance | 7 jours pour le correctif ; mesure de contournement (règle WAF) sous 48 h |
| Action | Requêtes paramétrées dans toutes les fonctions d'accès aux données, compte SQL au moindre privilège, messages d'erreur génériques |
| Preuve de correction | Merge request avec diff, tests de non-régression au vert en CI, revue de code par un second développeur, nouveau scan (SAST + DAST au TP3) |
| Statut | Corrigé pour `sqli_low` ; ouvert pour les 5 autres fonctions |
| Risque résiduel | Faible après correction complète ; à réévaluer si un nom de table ou de colonne devient dynamique (liste blanche nécessaire) |

## 8. Mini-tableau de bord - indicateurs

| Indicateur | Définition et calcul | Source | Fréquence | Responsable | Décision permise |
| --- | --- | --- | --- | --- | --- |
| Vulnérabilités ouvertes par priorité | Nombre de vulnérabilités qualifiées non corrigées, par priorité métier (critique, élevée, moyenne, faible) | SonarQube + registre des vulnérabilités | Hebdomadaire | RSSI | Affecter les ressources de correction aux priorités critiques |
| Vulnérabilités critiques ou élevées hors délai | Nombre dépassant l'échéance (7 j critique, 30 j élevée) | Registre (date de détection, échéance, statut) | Hebdomadaire | RSSI | Escalader vers la direction, accepter formellement le risque ou bloquer une mise en production |
| Délai médian de correction | Médiane (date de vérification − date de détection) des vulnérabilités clôturées sur la période | Registre + historique SonarQube | Mensuelle | Responsable du développement | Mesurer l'efficacité du processus ; ajuster l'organisation |
| Taux de corrections vérifiées | Corrections validées par un test + une nouvelle analyse / corrections déclarées | Registre + CI | Mensuelle | Équipe sécurité | Refuser la clôture d'une correction non prouvée |
| Couverture de l'analyse | Projets applicatifs analysés au moins une fois par mois / projets du périmètre | SonarQube (liste des projets) | Mensuelle | Responsable DevOps | Étendre l'analyse aux applications non couvertes, en priorité les critiques |
| Taux de réouverture | Vulnérabilités réapparues après correction / vulnérabilités corrigées | Historique SonarQube et tickets | Trimestrielle | Responsable du développement | Renforcer les tests de non-régression et la revue de code |

Valeurs pour TIWAP à date : 31 vulnérabilités signalées par l'outil, 1 injection SQL confirmée manuellement et corrigée (taux de vérification 100 % sur cette correction), 5 fonctions SQL encore vulnérables.

## 9. Limites de l'analyse statique

- **Couverture des règles** : l'édition Community ne suit pas le parcours des données utilisateur, et sa règle sur les requêtes formatées ignore `sqlite3`. Elle n'a vu aucune des 7 requêtes SQL construites par formatage de chaîne dans TIWAP, alors que c'est le défaut le plus grave de l'application. Avoir la règle « active » dans le profil ne garantit pas qu'elle couvre la bibliothèque utilisée.
- **Faux positifs et contexte** : certaines alertes (mots de passe de démonstration, MD5) demandent un examen humain pour être confirmées et priorisées.
- **Pas de vision de l'exécution** : configuration réelle, en-têtes HTTP, comportement en production, authentification, dépendances vulnérables : rien de cela n'est couvert. D'où le DAST (TP3), l'audit des dépendances (TP1) et les tests.
- **Le nombre d'alertes ne mesure pas la sécurité** : après correction, SonarQube affiche toujours 31 vulnérabilités, alors que le risque principal a baissé.

L'analyse statique est une source d'information utile et peu coûteuse. Ce n'est pas une preuve d'absence de vulnérabilité.

## 10. Questions de compréhension

1. **Rôle de PostgreSQL ?** Stocker durablement la configuration, les règles, les utilisateurs et l'historique des analyses de SonarQube, en dehors du conteneur applicatif.
2. **Pourquoi pas `localhost:9000` depuis le scanner ?** Dans le conteneur, `localhost` est le conteneur du scanner lui-même. Il faut le nom de service `sonarqube`, résolu sur le réseau `sonarnet`.
3. **Analyse statique vs test d'intrusion dynamique ?** La première lit le code sans l'exécuter, tôt, sur tout le code, mais sans contexte d'exécution. Le second attaque l'application en fonctionnement : il confirme l'exploitabilité, mais ne voit que les chemins atteints.
4. **Pourquoi la concaténation crée-t-elle un risque ?** La donnée utilisateur devient une partie du texte SQL : des caractères comme `'` ou `--` peuvent changer la structure et la logique de la requête.
5. **En quoi la requête paramétrée réduit-elle le risque ?** La requête et les valeurs sont transmises séparément au pilote. La valeur ne peut jamais être interprétée comme du SQL.
6. **Pourquoi la validation ne remplace-t-elle pas le paramétrage ?** Une liste noire de caractères est toujours contournable (encodages, autres syntaxes, autre contexte de guillemets) et casse des données légitimes (`O'Connor`). La validation vérifie le besoin métier ; le paramétrage garantit la séparation code / données.
7. **Pourquoi vérifier un résultat SonarQube ?** L'outil raisonne sur des motifs : faux positifs possibles, gravité technique sans contexte métier. Seul l'examen du code confirme et permet de prioriser.
8. **Que faire si aucune vulnérabilité SQL n'est signalée ?** Le dire explicitement, examiner manuellement les accès SQL (grep, revue), écrire des tests, compléter avec un DAST ou un outil de taint analysis. Ne jamais conclure à l'absence de faille.
9. **Comment prioriser une vulnérabilité sur une application critique ?** En combinant criticité des données, exposition, exploitabilité, impact CID et mesures compensatoires, plutôt que la seule gravité donnée par l'outil.
10. **Pourquoi le nombre total d'anomalies ne suffit-il pas ?** Il mélange gravités et faux positifs, dépend des règles activées, et ne bouge pas quand on corrige un défaut que l'outil ne voyait pas (cas de ce TP).
11. **Protéger le scanner et son jeton en CI/CD ?** Jeton limité au projet, stocké en variable CI protégée et masquée, jamais dans le dépôt ni les logs, renouvelé régulièrement et révoqué après usage. Runner de confiance, SonarQube non exposé publiquement.
12. **Prouver qu'une correction est effective et durable ?** Diff relu, test de non-régression qui échouait avant et passe après, exécution en CI à chaque commit, nouvelle analyse SAST et DAST, et suivi d'une éventuelle réouverture.
