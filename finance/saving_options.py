"""Kinds of places to keep or invest money, by when it is needed.

This is general information, so it names kinds of products and never a bank, fund or company.
It has no interest rates, because they change. The rules were checked in December 2026.
"""
from finance.expense_calculator import is_loan

SHORT_YEARS, MEDIUM_YEARS = 3, 5

TIME_FRAMES = {
    "any day": {
        "title": "Money you may need any day",
        "why": "Safety and quick access matter more than returns.",
        "options": [
            {"option": "Savings account, or a fixed deposit linked to it", "risk": "Low",
             "good": "Ready at once, and bank deposits are insured up to ₹5 lakh per bank", "watch": "Low interest"},
            {"option": "Liquid mutual fund", "risk": "Low",
             "good": "Can be sold on any working day", "watch": "Not insured, and the return isn't fixed"},
        ],
    },
    "short": {
        "title": f"Needed within {SHORT_YEARS} years",
        "why": "There isn't enough time to recover from a fall in the markets.",
        "options": [
            {"option": "Recurring deposit", "risk": "Low",
             "good": "A fixed rate, and made for saving the same amount every month",
             "watch": "Less interest if you close it early"},
            {"option": "Fixed deposit", "risk": "Low",
             "good": "A fixed rate, useful for a larger amount you already have",
             "watch": "Less interest if you close it early"},
            {"option": "Short-term debt mutual fund", "risk": "Low to medium",
             "good": "Can be sold on any working day", "watch": "Not insured, and the return isn't fixed"},
        ],
    },
    "medium": {
        "title": f"Needed in {SHORT_YEARS} to {MEDIUM_YEARS} years",
        "why": "Keep most of it safe. Take some risk only with a part that could wait.",
        "options": [
            {"option": "Fixed or recurring deposit that ends near the date", "risk": "Low",
             "good": "You know the final amount from the start", "watch": "May grow little more than prices do"},
            {"option": "Debt mutual fund", "risk": "Low to medium",
             "good": "Can be sold on any working day", "watch": "The value can fall when interest rates rise"},
            {"option": "Hybrid mutual fund, which mixes shares and bonds", "risk": "Medium",
             "good": "May grow more than deposits", "watch": "Can be down just when you need the money"},
        ],
    },
    "long": {
        "title": f"Not needed for more than {MEDIUM_YEARS} years",
        "why": "There is time to sit out bad years, so growth matters more.",
        "options": [
            {"option": "Index or other diversified equity fund, with a monthly SIP", "risk": "High",
             "good": "May grow the most over many years", "watch": "Can lose a lot of its value in a bad year"},
            {"option": "Public Provident Fund (PPF)", "risk": "Low",
             "good": "Backed by the government", "watch": "Runs for 15 years, with up to ₹1.5 lakh a year"},
            {"option": "National Pension System (NPS)", "risk": "Medium to high",
             "good": "Made for retirement, and you choose how much goes into shares",
             "watch": "Locked for 15 years or until you are 60, and part of it must buy a pension"},
        ],
    },
}
EXTRA_LOAN_PAYMENT = {
    "option": "Extra payments into your loan", "risk": "Low",
    "good": "Saves interest at your loan's own rate, whatever the markets do",
    "watch": "You can't easily take the money back. With a fixed rate, check for a charge first",
}
EXAMPLE_RETURNS = (4, 7, 10)  # % a year, to show the difference. They are not forecasts


def time_frame(months):
    """Which time frame suits money that is needed in this many months."""
    if months < SHORT_YEARS * 12:
        return "short"
    return "medium" if months <= MEDIUM_YEARS * 12 else "long"


def options_for(data, frame):
    """The title, reason and options of one time frame. A loan in the data adds paying it off sooner."""
    found = TIME_FRAMES[frame]
    options = list(found["options"])
    if frame == "long" and is_loan(data.transactions["Type"].astype(str)).any():
        options.append(EXTRA_LOAN_PAYMENT)
    return {**found, "options": options}


def grow(each_month, years, yearly_return):
    """What monthly savings add up to when the return is the same every year."""
    monthly_return = (1 + yearly_return / 100) ** (1 / 12) - 1
    months = round(years * 12)
    if monthly_return == 0:
        return round(each_month * months, 2)
    return round(each_month * ((1 + monthly_return) ** months - 1) / monthly_return, 2)
