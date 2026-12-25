import io

import pandas as pd
import pytest

from utils import csv_utils
from utils.converter_utils import parse_amounts, parse_dates
from utils.csv_utils import add_expenses, already_saved, delete_expenses, get_data, read_upload
from utils.money_utils import percent, rupees
from utils.settings_store import load_settings, save_settings


@pytest.mark.parametrize("amount, text", [
    (0, "₹0"), (74, "₹74"), (799.14, "₹799.14"), (1000, "₹1,000"), (101257.89, "₹1,01,257.89"),
    (12345678.5, "₹1,23,45,678.50"), (-1506.38, "-₹1,506.38"), (-0.001, "₹0"), (99999.999, "₹1,00,000"),
])
def test_rupees_uses_indian_commas(amount, text):
    assert rupees(amount) == text


def test_rupees_without_paise_and_percent():
    assert rupees(101257.89, paise=False) == "₹1,01,258"
    assert percent(20.0) == "20%"
    assert percent(-12.51) == "-12.5%"


def test_dates_are_read_with_the_day_first():
    dates = parse_dates(pd.Series(["01-08-2026", "2/9/2026", "2026-10-03", "4 Nov 2026", "31-02-2026", "soon"]))
    assert dates.dt.strftime("%Y-%m-%d").tolist()[:4] == ["2026-08-01", "2026-09-02", "2026-10-03", "2026-11-04"]
    assert dates.isna().tolist()[4:] == [True, True]


def test_amounts_with_symbols():
    amounts = parse_amounts(pd.Series(["₹1,250.50", "Rs. 300", "INR 45", " 60 ", "free"]))
    assert amounts.tolist()[:4] == [1250.5, 300, 45, 60]
    assert pd.isna(amounts[4])


def test_original_file_loads_completely():
    data = get_data()
    assert len(data) == 224
    assert data["Date"].is_monotonic_increasing
    assert round(data["Amount"].sum(), 2) == 346660.58


def test_adding_and_deleting_leaves_the_original_file_alone():
    before = csv_utils.TRANSACTIONS_FILE.read_bytes()
    add_expenses([
        {"Date": "2026-12-03", "Type": "Lifestyle", "Amount": 250.5, "Description": 'Tea, "special"', "Tags": "a, b"},
        {"Date": "2026-12-04", "Type": "Transport", "Amount": 60},
    ])
    data = get_data()
    added = data[data["Id"] != ""]
    assert len(data) == 226
    assert added["Description"].tolist() == ['Tea, "special"', ""]
    assert added["Date"].dt.day.tolist() == [3, 4]

    assert delete_expenses([added["Id"].iloc[0], ""]) == 1
    assert len(get_data()) == 225
    assert csv_utils.TRANSACTIONS_FILE.read_bytes() == before


def test_missing_transactions_file_gives_no_rows():
    csv_utils.TRANSACTIONS_FILE.unlink()
    assert get_data().empty
    add_expenses([{"Date": "2026-12-03", "Type": "Lifestyle", "Amount": 10}])
    assert len(get_data()) == 1


def test_upload_reports_bad_lines():
    file = io.BytesIO("date,TYPE,Amount\n01-12-2026,Food,\"1,200\"\nnot a date,Food,5\n02-12-2026,Food,-3\n"
                      "02-12-2026,,7\n".encode("utf-8-sig"))
    rows, problems = read_upload(file)
    assert rows["Amount"].tolist() == [1200]
    assert problems == [
        "Line 3 has a date that can't be read.",
        "Line 4 has an amount that isn't above zero.",
        "Line 5 has no type.",
    ]


@pytest.mark.parametrize("content, problem", [
    (b"", "could not be read"), (b"Date,Amount\n01-12-2026,5\n", "no column called Type"),
])
def test_upload_of_a_wrong_file(content, problem):
    rows, problems = read_upload(io.BytesIO(content))
    assert rows.empty
    assert problem in problems[0]


def test_upload_from_excel_encoding():
    rows, problems = read_upload(io.BytesIO("Date,Type,Amount\n01-12-2026,Café,5\n".encode("cp1252")))
    assert rows["Type"].tolist() == ["Café"] and not problems


def test_same_file_twice_is_recognised():
    with csv_utils.TRANSACTIONS_FILE.open("rb") as file:
        rows, problems = read_upload(file)
    assert not problems
    assert already_saved(rows, get_data()).all()


def test_second_equal_payment_counts_as_new():
    data = pd.DataFrame({"Date": pd.to_datetime(["2026-12-01"]), "Type": ["Transport"], "Amount": [30.0]})
    rows = pd.concat([data, data], ignore_index=True)
    assert already_saved(rows, data).tolist() == [True, False]


def test_settings_start_from_the_salary_file_and_are_kept():
    assert load_settings()["monthly_income"] == 90000
    assert load_settings()["current_savings"] is None
    save_settings(name="Asha", budgets={"Lifestyle": 15000})
    save_settings(monthly_income=95000)
    settings = load_settings()
    assert isinstance(settings["budgets"]["Lifestyle"], float)
    assert (settings["name"], settings["monthly_income"], settings["budgets"]) == ("Asha", 95000, {"Lifestyle": 15000})
