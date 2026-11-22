# Analyse des problèmes détectés et de leur correction

Le code initial du TP contenait deux défauts de sécurité, détectés tous les deux par les hooks, et une troisième situation a été provoquée pour tester l'audit des dépendances. Les sorties brutes sont dans [preuves/scenarios.txt](preuves/scenarios.txt).

## Code initial étudié (partie 3 du TP)

```python
import os

def get_message():
    password = "demo-secret-123"  # pragma: allowlist secret (valeur fictive du sujet, citée pour l'analyse)
    user_input = input("Entrez une expression : ")
    result = eval(user_input)
    return f"Résultat : {result}"
```

### Problèmes de qualité

| Problème | Explication |
| --- | --- |
| `import os` inutilisé | Code mort, signalé par les linters |
| Variable `password` jamais utilisée | Code mort, et en plus un secret exposé |
| Entrée lue avec `input()` dans la logique métier | Fonction impossible à tester sans simuler le clavier ; mélange interface et calcul |
| Aucune validation ni gestion d'erreur | Une saisie invalide fait planter la fonction avec une exception non maîtrisée |
| Fonction au rôle flou | `get_message` calcule, lit le clavier et formate : trois responsabilités |

### Risques de sécurité

| Risque | Gravité |
| --- | --- |
| `eval()` sur une entrée utilisateur : exécution de code arbitraire | Critique |
| Mot de passe en clair dans le code source et donc dans l'historique Git | Élevée |

## Problème 1 - `eval()` sur une entrée non fiable

**Détection** : Bandit, règle `B307` (blacklist), sévérité Medium, confiance High, `bad.py:6`.

**Pourquoi c'est dangereux** : `eval()` exécute n'importe quelle expression Python avec les droits du processus. L'utilisateur ne fournit plus une donnée mais du code. Par exemple, `__import__('os').system('rm -rf ~')` supprime des fichiers, et `open('/etc/passwd').read()` lit un fichier système. Sur une API exposée, cela donne une exécution de code à distance (RCE), ce qui compromet totalement le serveur.

**Correction** : l'entrée ne peut plus contenir de code. On définit explicitement les opérations autorisées (liste blanche) et on refuse le reste :

```python
def calculate(a: float, b: float, operation: str) -> float:
    if operation == "add":
        return a + b
    ...
    raise ValueError("Opération non autorisée")
```

`ast.literal_eval()`, proposé par Bandit, n'est pas retenu : il n'évalue que des littéraux et ne ferait pas de calcul. La liste blanche est plus simple et testable.

**Preuve de correction** :
- Bandit ne signale plus rien sur `app.py` (`pre-commit run --all-files` : Passed).
- Le test `test_expression_injection_is_rejected` vérifie qu'une expression malveillante est refusée.
- Les tests `test_unknown_operation` et `test_division_by_zero` couvrent les cas d'erreur.

## Problème 2 - Mot de passe stocké dans le code

**Détection** : detect-secrets, type `Secret Keyword`, `bad.py:4`.

**Pourquoi c'est dangereux** : tout ce qui est commité reste dans l'historique Git, même après suppression. Toute personne ayant accès au dépôt (développeurs, prestataires, runner CI, fuite du dépôt, copie publique sur GitHub) récupère le secret. Le même secret se retrouve aussi dans toutes les copies et sauvegardes. On ne peut plus le changer sans modifier le code et redéployer.

**Correction** :
1. Le secret est lu depuis l'environnement (`os.getenv("APP_PASSWORD")`), chargé localement par `python-dotenv` depuis `.env`.
2. `.env` est dans `.gitignore`, et `.env.example` documente la variable sans valeur.
3. L'application échoue explicitement si la variable manque (`RuntimeError`) au lieu d'utiliser une valeur par défaut.
4. Le secret n'est jamais affiché ni journalisé.

Si un vrai secret avait été commité, il faudrait en plus le révoquer et le renouveler, puis nettoyer l'historique (`git filter-repo`) : le retirer du code ne suffit pas.

**Preuve de correction** : detect-secrets passe sur tout le dépôt, `.secrets.baseline` ne contient aucun résultat (`"results": {}`), et deux tests couvrent `get_password()`.

## Problème 3 - Dépendance vulnérable (scénario provoqué)

Pour vérifier le hook `pip-audit`, `requests==2.19.0` a été ajouté temporairement à `requirements.txt`. Le commit a été bloqué avec 37 vulnérabilités connues dans 3 paquets (requests et ses dépendances idna et urllib3).

| Paquet | Version | Identifiant (exemples) | Version corrigée | Impact potentiel | Action |
| --- | --- | --- | --- | --- | --- |
| requests | 2.19.0 | PYSEC-2018-28 (CVE-2018-18074) | 2.20.0 | En-tête `Authorization` transmis lors d'une redirection HTTPS → HTTP : fuite d'identifiants | Monter à la dernière version (≥ 2.33.0 couvre tous les identifiants listés) |
| requests | 2.19.0 | PYSEC-2023-74 (CVE-2023-32681) | 2.31.0 | Fuite de l'en-tête `Proxy-Authorization` vers la destination | Idem |
| urllib3 | 1.23 (transitive) | PYSEC-2019-132, PYSEC-2023-192… | 1.26.18 / 2.x | Fuites d'en-têtes et injections CRLF | Corrigé automatiquement par la montée de requests |
| idna | 2.7 (transitive) | PYSEC-2024-60 | 3.7 | Déni de service sur des noms de domaine forgés | Idem |

Le scénario a ensuite été annulé : l'application n'utilise pas `requests`, et `requirements.txt` ne contient que `python-dotenv==1.2.4`, sans vulnérabilité connue.

## Cas réel de faux positif rencontré

En ajoutant ce document, detect-secrets a bloqué le commit sur `docs/ANALYSE.md:11` : la valeur fictive `demo-secret-123` citée ci-dessus. Après vérification (valeur inventée du sujet, aucun système ne l'utilise), l'exclusion a été faite sur cette seule ligne avec `# pragma: allowlist secret` et une justification, conformément à la [politique](POLITIQUE_SECURISATION.md#4-traitement-des-faux-positifs). Le baseline n'a pas été modifié.

## Limites constatées

- Bandit ne voit que des motifs de code : il n'aurait pas vu une injection SQL construite de façon indirecte.
- detect-secrets a détecté `demo-secret-123` grâce au mot-clé `password`. Le même secret dans une variable nommée `x` n'aurait pas été vu.
- Le contournement `git -c core.hooksPath=/dev/null commit` a fonctionné (scénario 7) : seule la CI avec une branche protégée garantit le contrôle.
