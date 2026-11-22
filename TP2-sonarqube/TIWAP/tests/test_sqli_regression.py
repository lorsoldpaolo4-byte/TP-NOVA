"""Tests de non-régression pour l'injection SQL de sqli_low (TP2 NOVA SERVICES).

Chaque test travaille sur une copie de TIWAP.db dans un dossier temporaire :
la base du laboratoire n'est jamais modifiée.
"""
import importlib
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# Charges utiles classiques de contournement d'authentification
PAYLOADS = [
    ("' OR '1'='1' --", "x"),
    ("inconnu", "' OR '1'='1"),
    ("' UNION SELECT userid, password FROM users --", "x"),
]


@pytest.fixture
def sqli(tmp_path, monkeypatch):
    shutil.copy(ROOT / "TIWAP.db", tmp_path / "TIWAP.db")
    monkeypatch.chdir(tmp_path)  # DBManager ouvre 'TIWAP.db' dans le dossier courant
    import vulnerabilities.SQLi as module
    return importlib.reload(module)


def test_utilisateur_inconnu_ne_renvoie_rien(sqli):
    assert sqli.sqli_low(username="personne", password="mauvais") == []


def test_utilisateur_existant_comportement_conserve(sqli):
    assert sqli.sqli_low(username="admin", password="peu-importe") == "User Exists"


@pytest.mark.parametrize("username,password", PAYLOADS)
def test_injection_ne_contourne_pas_l_authentification(sqli, username, password):
    result = sqli.sqli_low(username=username, password=password)
    assert result == [], f"Injection réussie, lignes renvoyées : {result}"


def test_apostrophe_dans_le_nom_ne_provoque_pas_d_erreur_sql(sqli):
    # Avant correction, une apostrophe cassait la requête et l'erreur SQLite
    # était renvoyée à l'utilisateur (fuite d'informations techniques).
    result = sqli.sqli_low(username="o'connor", password="x")
    assert result == []
