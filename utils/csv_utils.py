import os
import uuid
from pathlib import Path

import pandas as pd

from utils.converter_utils import date_to_datetime_converter, parse_amounts, parse_dates

PROJECT_DIR = Path(__file__).resolve().parents[1]

# The original data. The app only ever reads this file.
TRANSACTIONS_FILE = PROJECT_DIR / "data" / "raw" / "transactions.csv"
# Everything added in the app goes here. Git ignores this file.
ADDED_FILE = PROJECT_DIR / "data" / "manual" / "added_expenses.csv"

REQUIRED_COLUMNS = ["Date", "Type", "Amount"]
OPTIONAL_COLUMNS = ["Payment Mode", "Description", "Tags"]
ADDED_COLUMNS = ["Id"] + REQUIRED_COLUMNS + OPTIONAL_COLUMNS


def get_data():
    """All transactions, oldest first: the original CSV plus whatever was added in the app."""
    if TRANSACTIONS_FILE.exists():
        original = pd.read_csv(TRANSACTIONS_FILE)
    else:
        original = pd.DataFrame({"Date": [], "Type": [], "Amount": []}).astype({"Date": str, "Type": str})
    original["Id"] = ""
    original = date_to_datetime_converter(original)

    added = _read_added()
    added["Date"] = parse_dates(added["Date"])
    added["Amount"] = parse_amounts(added["Amount"])

    data = pd.concat([original, added], ignore_index=True) if len(added) else original
    for column in OPTIONAL_COLUMNS:
        if column not in data:
            data[column] = ""
        data[column] = data[column].fillna("")
    data["Type"] = data["Type"].astype(str).str.strip()
    data = data.dropna(subset=["Date", "Amount"])
    return data[ADDED_COLUMNS].sort_values("Date", kind="stable").reset_index(drop=True)


def add_expenses(rows):
    """Save new rows (Date, Type, Amount and any optional columns) and return how many were added."""
    new = pd.DataFrame(rows).copy()
    new["Date"] = pd.to_datetime(new["Date"]).dt.strftime("%Y-%m-%d")
    new["Id"] = [uuid.uuid4().hex[:12] for _ in range(len(new))]
    new = new.reindex(columns=ADDED_COLUMNS).astype(object).fillna("")
    old = _read_added()
    _write_added(pd.concat([old, new], ignore_index=True) if len(old) else new)
    return len(new)


def delete_expenses(ids):
    """Delete rows that were added in the app. Rows in the original CSV have no Id, so they are safe."""
    added = _read_added()
    keep = added[~added["Id"].isin([i for i in ids if i])]
    _write_added(keep)
    return len(added) - len(keep)


def read_upload(file):
    """Read an uploaded CSV. Returns the usable rows and a list of problems in plain words."""
    try:
        raw = _read_any_encoding(file)
    except (pd.errors.ParserError, pd.errors.EmptyDataError, UnicodeDecodeError):
        return pd.DataFrame(columns=ADDED_COLUMNS[1:]), ["This file could not be read as a CSV."]

    known = {name.lower(): name for name in REQUIRED_COLUMNS + OPTIONAL_COLUMNS}
    raw = raw.rename(columns=lambda name: known.get(str(name).strip().lower(), name))
    raw = raw.loc[:, ~raw.columns.duplicated()]
    missing = [name for name in REQUIRED_COLUMNS if name not in raw]
    if missing:
        return pd.DataFrame(columns=ADDED_COLUMNS[1:]), [f"The file has no column called {' or '.join(missing)}."]

    rows = raw.reindex(columns=REQUIRED_COLUMNS + OPTIONAL_COLUMNS)
    rows["Date"] = parse_dates(rows["Date"])
    rows["Amount"] = parse_amounts(rows["Amount"])
    text_columns = ["Type"] + OPTIONAL_COLUMNS
    rows[text_columns] = rows[text_columns].astype(object).fillna("").astype(str).apply(lambda column: column.str.strip())

    checks = {
        "has a date that can't be read": rows["Date"].isna(),
        "has an amount that isn't above zero": ~(rows["Amount"] > 0),
        "has no type": rows["Type"] == "",
    }
    problems = []
    bad = pd.Series(False, index=rows.index)
    for problem, failed in checks.items():
        # Line 1 of the file is the header, so the first row of data is line 2.
        problems += [f"Line {index + 2} {problem}." for index in rows.index[failed & ~bad]]
        bad |= failed
    return rows[~bad].reset_index(drop=True), problems


def already_saved(rows, data):
    """Mark the rows whose date, type and amount are already in the data.

    Two equal payments on one day are real, so the second one only counts as
    already saved when the data also has it twice.
    """
    def keys(frame):
        key = frame["Date"].dt.strftime("%Y-%m-%d") + "|" + frame["Type"].str.lower()
        key += "|" + frame["Amount"].astype(float).round(2).astype(str)
        return key + "|" + key.groupby(key).cumcount().astype(str)

    if rows.empty or data.empty:
        return pd.Series(False, index=rows.index)
    return keys(rows).isin(set(keys(data)))


def _read_any_encoding(file):
    try:
        return pd.read_csv(file, dtype=str, encoding="utf-8-sig")
    except UnicodeDecodeError:
        file.seek(0)
        return pd.read_csv(file, dtype=str, encoding="cp1252")


def _read_added():
    if not ADDED_FILE.exists():
        return pd.DataFrame(columns=ADDED_COLUMNS, dtype=str)
    return pd.read_csv(ADDED_FILE, dtype=str, keep_default_na=False)


def _write_added(rows):
    # Write to a second file first, so a crash half way can't damage the saved one.
    ADDED_FILE.parent.mkdir(parents=True, exist_ok=True)
    temporary = ADDED_FILE.with_suffix(".tmp")
    rows.to_csv(temporary, index=False, encoding="utf-8")
    os.replace(temporary, ADDED_FILE)


if __name__ == "__main__":
    print(get_data())
