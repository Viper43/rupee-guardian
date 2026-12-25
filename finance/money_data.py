from dataclasses import dataclass
from datetime import date

import pandas as pd

from finance.cashflow import cashflow, monthly_cashflow
from finance.expense_calculator import in_month, spending
from utils.csv_utils import get_data
from utils.settings_store import load_settings


@dataclass
class MoneyData:
    """Everything the calculations need: the transactions, the settings and today's date."""

    transactions: pd.DataFrame
    settings: dict
    today: date

    def __post_init__(self):
        self.income = float(self.settings["monthly_income"])
        self.savings = self.settings["current_savings"]
        self.budgets = self.settings["budgets"]
        self.goals = self.settings["goals"]
        self.monthly = monthly_cashflow(self.transactions, self.income, self.today)
        self.full_months = self.monthly[self.monthly["full"].astype(bool)]
        self.months = self.monthly["month"].tolist()
        self.types = sorted(self.transactions["Type"].unique())

    @property
    def latest_month(self):
        """The newest month with entries that has begun, so a payment dated in the future doesn't count."""
        this_month = self.today.strftime("%Y-%m")
        with_entries = sorted(self.transactions["Date"].dt.strftime("%Y-%m").unique())
        started = [month for month in with_entries if month <= this_month]
        return (started or with_entries or [this_month])[-1]

    def month(self, month):
        return in_month(self.transactions, month)

    def month_cashflow(self, month):
        return cashflow(self.month(month), self.income)

    def average(self, column):
        """Average of a monthly figure over the full months, or None when there are none yet."""
        return round(float(self.full_months[column].mean()), 2) if len(self.full_months) else None

    def usual_by_type(self, leave_out=None):
        """What each type costs in a usual month: the middle value over the full months.

        The middle value is used because one holiday would pull an average up for every month.
        """
        months = [month for month in self.full_months["month"] if month != leave_out]
        if not months:
            return {}
        rows = spending(self.transactions)
        table = rows.pivot_table(index=rows["Date"].dt.strftime("%Y-%m"), columns="Type", values="Amount", aggfunc="sum")
        return table.reindex(months).fillna(0).median().round(2).to_dict()


def load_money_data(today=None):
    return MoneyData(get_data(), load_settings(), today or date.today())
