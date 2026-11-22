# Indicateurs de suivi

Trois indicateurs principaux mesurent si les contrôles sont déployés, s'ils fonctionnent et si les problèmes trouvés sont corrigés. Trois indicateurs complémentaires sont proposés en dessous.

## Indicateurs principaux

| Indicateur | Définition et calcul | Source | Propriétaire | Fréquence | Seuil d'alerte | Action déclenchée |
| --- | --- | --- | --- | --- | --- | --- |
| Taux de dépôts configurés | Dépôts du périmètre ayant un `.pre-commit-config.yaml` versionné et un job CI pre-commit / nombre total de dépôts du périmètre | API GitLab (recherche du fichier dans chaque projet) | RSSI | Mensuelle | < 90 % | Relance des équipes concernées, ajout au plan d'action du comité sécurité |
| Taux de pipelines de sécurité réussis | Pipelines `main` et merge requests où tous les jobs de sécurité passent / pipelines exécutés | API GitLab Pipelines | Responsable DevOps | Hebdomadaire | < 80 % sur 4 semaines | Analyse des échecs récurrents : formation, faux positifs à traiter, contrôle mal réglé |
| Délai médian de correction | Médiane du temps entre la détection (job CI en échec, ticket ouvert) et la vérification de la correction (pipeline vert) | Tickets GitLab + historique des pipelines | Référent technique de chaque dépôt | Mensuelle | > 7 jours pour une vulnérabilité élevée, > 30 jours pour une moyenne | Escalade au RSSI, revue de priorisation |

## Indicateurs complémentaires

| Indicateur | Source | Seuil d'alerte | Lecture |
| --- | --- | --- | --- |
| Nombre de vulnérabilités de dépendances ouvertes, par gravité | Artefacts `pip-audit-report.json` | Toute vulnérabilité critique ouverte | Une hausse peut venir d'une meilleure couverture, pas d'une dégradation |
| Nombre de secrets détectés à qualifier | Jobs detect-secrets, tickets | Tout secret réel confirmé | Ne pas confondre détections et vrais secrets : chaque vrai secret = révocation obligatoire |
| Nombre d'exceptions actives et expirées | Registre des exceptions (label `exception-securite`) | Au moins une exception expirée non réexaminée | Mesure la discipline du processus d'exception |

Un nombre élevé de détections n'indique pas forcément une baisse du niveau de sécurité : il faut toujours lire ces chiffres avec la couverture des contrôles.
