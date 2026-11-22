# Exercice complémentaire et questions de compréhension

## 10. Adapter les contrôles à NOVA SERVICES

Contexte : une API Python, un outil d'administration et des scripts d'automatisation.

| Question | Réponse |
| --- | --- |
| Contrôles communs à tous les dépôts | Espaces et fin de fichier, `check-yaml`, `check-added-large-files`, `check-merge-conflict`, `detect-private-key`, detect-secrets. Ils ne dépendent pas du langage. |
| Contrôles spécifiques à Python | Bandit, pytest, pip-audit, et un formateur / linter (ruff ou black) pour homogénéiser le code. |
| Contrôles bloquants avant le commit | Ceux qui sont rapides et sans faux positifs fréquents : secrets, Bandit, YAML, tests unitaires rapides. Un secret commité est très coûteux à rattraper (révocation, historique), donc il faut l'arrêter au plus tôt. |
| Contrôles uniquement en CI | Tests d'intégration et suites longues, pip-audit bloquant (dépend d'un service en ligne), SonarQube, scan des images Docker (Trivy), DAST. |
| Éviter qu'une exception detect-secrets masque un vrai secret | Exclusion ligne par ligne (`pragma: allowlist secret`), jamais par fichier ; audit du baseline (`detect-secrets audit .secrets.baseline`) ; modification du baseline soumise à CODEOWNERS sécurité ; revue annuelle des exceptions. |
| Responsable de la mise à jour des hooks | Le référent technique de chaque dépôt, une fois par mois via `pre-commit autoupdate` en merge request, avec un contrôle de l'équipe DevOps. |
| Prouver qu'une vulnérabilité est corrigée | Un ticket lié à une merge request contenant : le correctif, un test de non-régression, un pipeline vert où l'outil qui avait détecté le problème ne le signale plus (artefact conservé). |
| Dépendance vulnérable sans correctif | Évaluer l'exploitabilité réelle, chercher une alternative ou une mesure compensatoire, sinon exception validée par le RSSI avec `--ignore-vuln <ID>`, une durée limitée et un suivi jusqu'à la sortie du correctif. |

## 13. Questions de compréhension

1. **Qu'est-ce qu'un hook pre-commit ?** Un script exécuté automatiquement par Git juste avant la création d'un commit. S'il échoue, le commit est refusé. Le framework pre-commit gère ces scripts à partir d'un fichier de configuration partagé.

2. **Différence entre contrôle local et contrôle CI ?** Le contrôle local s'exécute sur le poste du développeur : il est rapide mais facultatif et contournable. Le contrôle CI s'exécute sur un serveur, dans un environnement maîtrisé, sur tout le code poussé : c'est lui qui fait foi.

3. **Pourquoi versionner `.pre-commit-config.yaml` ?** Pour que toute l'équipe et la CI appliquent exactement les mêmes règles et les mêmes versions d'outils, et pour que chaque changement de règle soit tracé et relu.

4. **Pourquoi detect-secrets produit-il des faux positifs ?** Il cherche des motifs (mots-clés comme `password`, chaînes à forte entropie) sans comprendre le contexte. Un identifiant de test, un hash ou un UUID peuvent ressembler à un secret.

5. **Pourquoi le baseline ne doit-il pas servir à ignorer des secrets réels ?** Un secret dans le baseline reste dans le code et dans l'historique : il est toujours exploitable. Le baseline sert à inventorier les faux positifs, pas à cacher un problème. Un vrai secret doit être retiré et révoqué.

6. **Risque de `eval()` sur une entrée non fiable ?** Exécution de code arbitraire avec les droits de l'application : lecture de fichiers, lancement de commandes, prise de contrôle du serveur.

7. **Pourquoi exclure `.env` du dépôt ?** Il contient les secrets réels de l'environnement local. Une fois commité, le secret est dans l'historique et accessible à toute personne qui a accès au dépôt.

8. **Pourquoi une variable d'environnement ne suffit-elle pas ?** Elle peut fuiter (logs, `/proc`, messages d'erreur, dumps), n'est ni chiffrée, ni tracée, ni renouvelée automatiquement. En production, il faut un gestionnaire de secrets (Vault, AWS Secrets Manager) avec contrôle d'accès, audit et rotation.

9. **Différence entre analyse de code et audit des dépendances ?** L'analyse de code (Bandit) examine le code écrit par l'équipe. L'audit des dépendances (pip-audit) compare les bibliothèques tierces utilisées et leurs versions à une base de vulnérabilités connues.

10. **Pourquoi exécuter les tests en CI malgré le hook local ?** Le hook peut ne pas être installé ou être contourné, et l'environnement local peut différer. La CI garantit que le code fusionné passe les tests dans un environnement reproductible.

11. **Comment empêcher réellement les pushes directs sur `main` ?** Côté serveur : branche protégée dans GitLab (aucun rôle autorisé à pousser), merge request obligatoire, pipeline réussi obligatoire et approbation de revue. Un hook local ne peut pas l'imposer.

12. **Indicateurs d'efficacité ?** Taux de dépôts configurés, taux de pipelines de sécurité réussis, délai médian de correction, nombre de vulnérabilités ouvertes, nombre d'exceptions actives (voir [INDICATEURS.md](INDICATEURS.md)).
