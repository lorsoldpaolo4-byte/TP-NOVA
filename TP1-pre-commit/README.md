# TP1 - Sécuriser un dépôt Python avec les hooks pre-commit

Projet fil rouge NOVA SERVICES · module Pilotage & amélioration continue de la sécurité.

Ce dépôt exécute automatiquement des contrôles de qualité et de sécurité avant chaque commit (pre-commit), puis les rejoue dans la CI GitLab.

## Contenu

| Fichier | Rôle |
| --- | --- |
| `app.py` | Code corrigé : secret lu depuis l'environnement, `eval()` remplacé par une liste blanche d'opérations |
| `test_app.py` | Tests unitaires (9 tests) |
| `.pre-commit-config.yaml` | Hooks : espaces, fin de fichier, gros fichiers, YAML, Bandit, detect-secrets, pytest, pip-audit |
| `.secrets.baseline` | Baseline detect-secrets (vide : aucun secret accepté) |
| `.gitlab-ci.yml` | Pipeline CI qui reprend les contrôles |
| `requirements.txt` / `requirements-dev.txt` | Dépendances applicatives / outils, versions épinglées |
| `.env.example` | Modèle de configuration sans valeur secrète |
| `docs/` | Politique, indicateurs, analyse des problèmes, réponses aux questions, preuves d'exécution |

## Installation (développeur)

Versions de référence : Python 3.12, pre-commit 4.7.0.

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows : .\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
pre-commit install                 # obligatoire : active les hooks dans .git/hooks
cp .env.example .env               # puis renseigner APP_PASSWORD localement
```

## Utilisation

```bash
pre-commit run --all-files         # tous les contrôles sur tout le dépôt
pytest -q                          # tests
pip-audit -r requirements.txt      # vulnérabilités connues des dépendances
pre-commit autoupdate              # mise à jour des hooks (voir la politique)
```

Un commit est refusé si un hook échoue. Si un hook corrige un fichier (espaces, fin de ligne), relancer `git add` puis `git commit`.

## Documentation

- [Politique de sécurisation du code](docs/POLITIQUE_SECURISATION.md)
- [Indicateurs de suivi](docs/INDICATEURS.md)
- [Analyse des problèmes détectés et corrections](docs/ANALYSE.md)
- [Exercice complémentaire et questions de compréhension](docs/REPONSES.md)
- [Preuves d'exécution](docs/preuves/)
