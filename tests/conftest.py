import json
import shutil
from datetime import date

import pytest

from finance.money_data import load_money_data
from utils import csv_utils, settings_store

TODAY = date(2026, 12, 24)


@pytest.fixture(autouse=True)
def own_files(tmp_path, monkeypatch):
    """Every test works on copies, so tests never touch your data or settings, and never call the AI."""
    transactions = tmp_path / "transactions.csv"
    profile = tmp_path / "salary_profile.json"
    shutil.copy(csv_utils.TRANSACTIONS_FILE, transactions)
    profile.write_text(json.dumps({"monthly_salary": 90000, "other_monthly_income": 0}), encoding="utf-8")
    monkeypatch.setattr(csv_utils, "TRANSACTIONS_FILE", transactions)
    monkeypatch.setattr(csv_utils, "ADDED_FILE", tmp_path / "added_expenses.csv")
    monkeypatch.setattr(settings_store, "PROFILE_FILE", profile)
    monkeypatch.setattr(settings_store, "SETTINGS_FILE", tmp_path / "my_settings.json")
    monkeypatch.setenv("rupee_Token", "")
    return tmp_path


@pytest.fixture
def load():
    return lambda today=TODAY: load_money_data(today)


@pytest.fixture
def data(load):
    return load()
