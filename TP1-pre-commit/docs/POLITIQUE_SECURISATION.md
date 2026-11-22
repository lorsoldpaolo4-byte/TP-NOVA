# Politique de sécurisation du code - NOVA SERVICES

Version 1.0 · Périmètre : dépôts Python de NOVA SERVICES (API, outils d'administration, scripts d'automatisation) · Propriétaire : responsable sécurité (RSSI).

Tout dépôt du périmètre doit exécuter les contrôles ci-dessous avant le commit et en CI. Aucun code n'arrive sur `main` sans pipeline réussi.

## 1. Contrôles obligatoires

| Contrôle | Outil | Local (pre-commit) | CI | Bloquant |
| --- | --- | --- | --- | --- |
| Espaces, fin de fichier | pre-commit-hooks | Oui | Oui | Oui (corrigé automatiquement) |
| Fichiers volumineux (> 500 Ko) | check-added-large-files | Oui | Oui | Oui |
| Syntaxe YAML | check-yaml | Oui | Oui | Oui |
| Secrets dans le code | detect-secrets | Oui | Oui | Oui |
| Pratiques Python dangereuses | Bandit (`-ll` : sévérité moyenne et plus) | Oui | Oui | Oui |
| Tests unitaires rapides | pytest | Oui | Oui | Oui |
| Vulnérabilités des dépendances | pip-audit | Oui | Oui | Oui en CI ; en local, toléré si le service de vulnérabilités est injoignable |
| Suites de tests longues, scan d'image, SonarQube | - | Non | Oui | Oui en CI |

## 2. Contrôles locaux et en CI

- **Local** : `pre-commit install` est obligatoire après chaque clonage. Les hooks donnent un retour rapide au développeur ; ils ne sont pas une garantie, car ils peuvent être contournés.
- **CI** : `.gitlab-ci.yml` rejoue `pre-commit run --all-files`, Bandit, pip-audit et pytest. C'est la CI qui fait foi.
- **Serveur Git** : `main` est protégée : pas de push direct, merge request obligatoire, pipeline réussi obligatoire, une approbation de revue au minimum.

## 3. Conditions de blocage

Un commit (local) ou une merge request (CI) est bloqué si :

- un secret potentiel non qualifié est détecté ;
- Bandit signale un problème de sévérité moyenne ou élevée ;
- un test échoue ;
- une dépendance présente une vulnérabilité connue avec un correctif disponible ;
- un fichier YAML est invalide ou un fichier volumineux est ajouté.

## 4. Traitement des faux positifs

1. Le développeur vérifie le résultat : s'agit-il vraiment d'une valeur fictive ou d'un faux positif ?
2. Si c'est un vrai secret : il est retiré du code, révoqué et renouvelé immédiatement, et l'incident est signalé au RSSI. Le baseline n'est jamais utilisé pour le masquer.
3. Si c'est un faux positif : on l'exclut de façon ciblée, au plus près de la ligne (`# pragma: allowlist secret` pour detect-secrets, `# nosec B<id>` pour Bandit) avec un commentaire qui justifie l'exclusion. On ne désactive jamais une règle sur tout le dépôt.
4. Toute modification de `.secrets.baseline` ou tout ajout de `nosec` / `pragma` passe en revue de code obligatoire (CODEOWNERS : équipe sécurité).

## 5. Validation des exceptions

| Type d'exception | Qui valide | Durée maximale |
| --- | --- | --- |
| Faux positif detect-secrets ou Bandit | Relecteur de la merge request + équipe sécurité (CODEOWNERS) | Permanente, réexaminée à la revue annuelle |
| Vulnérabilité de dépendance sans correctif | RSSI, après évaluation du risque | 90 jours, puis réexamen |
| Désactivation temporaire d'un contrôle | RSSI | 30 jours |

Chaque exception est tracée dans un registre (ticket GitLab avec le label `exception-securite`) : justification, valideur, date d'expiration, mesure compensatoire.

## 6. Mise à jour des outils

- **Responsable** : le référent technique de chaque dépôt, avec l'appui de l'équipe DevOps.
- **Fréquence** : une fois par mois, et immédiatement en cas de faille dans un outil.
- **Procédure** :
  1. `pre-commit autoupdate` sur une branche dédiée ;
  2. mise à jour des versions épinglées de `requirements-dev.txt` ;
  3. `pre-commit run --all-files` et pipeline CI ;
  4. merge request relue, en notant les nouvelles règles qui produisent des alertes.
- Les versions sont toujours épinglées (`rev:` dans `.pre-commit-config.yaml`, `==` dans les requirements) pour que tout le monde ait les mêmes résultats.

## 7. Dépendances vulnérables sans correctif

1. Évaluer si le code vulnérable est réellement utilisé et exposé.
2. Chercher une alternative (autre bibliothèque, version antérieure saine) ou une mesure compensatoire (désactiver la fonctionnalité, filtrage en amont).
3. Si le risque est accepté : exception validée par le RSSI, exclusion ciblée (`pip-audit --ignore-vuln <ID>`) documentée, date de réexamen.
4. Surveiller la publication du correctif et lever l'exception dès qu'il existe.
