import json
import os

from utils.csv_utils import PROJECT_DIR

# The original profile. The app only ever reads this file.
PROFILE_FILE = PROJECT_DIR / "data" / "manual" / "salary_profile.json"
# Settings, budgets and goals from the app. Git ignores this file.
SETTINGS_FILE = PROJECT_DIR / "data" / "manual" / "my_settings.json"


def load_settings():
    """Income comes from salary_profile.json until it is changed on the Settings page."""
    profile = json.loads(PROFILE_FILE.read_text(encoding="utf-8")) if PROFILE_FILE.exists() else {}
    settings = {
        "name": "",
        "monthly_income": float(profile.get("monthly_salary", 0)) + float(profile.get("other_monthly_income", 0)),
        "current_savings": None,  # None means "not entered", which is not the same as zero
        "budgets": {},
        "goals": [],
        "flexible_types": None,  # types you could cut back on. None means "not chosen", so names decide
        "keep_investing": True,
    }
    if SETTINGS_FILE.exists():
        settings.update(json.loads(SETTINGS_FILE.read_text(encoding="utf-8")))

    # Amounts are always decimals, also when the file was edited by hand.
    settings["monthly_income"] = float(settings["monthly_income"])
    if settings["current_savings"] is not None:
        settings["current_savings"] = float(settings["current_savings"])
    settings["budgets"] = {name: float(limit) for name, limit in settings["budgets"].items()}
    settings["goals"] = [
        {**goal, "target": float(goal["target"]), "saved": float(goal["saved"])} for goal in settings["goals"]
    ]
    return settings


def save_settings(**changes):
    """Save only what changed, so that later edits to salary_profile.json still count."""
    saved = json.loads(SETTINGS_FILE.read_text(encoding="utf-8")) if SETTINGS_FILE.exists() else {}
    saved.update(changes)
    SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
    temporary = SETTINGS_FILE.with_suffix(".tmp")
    temporary.write_text(json.dumps(saved, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(temporary, SETTINGS_FILE)
