import pandas as pd

# Day comes first, as in the transactions CSV. The last format is what the app and most exports use.
DATE_FORMATS = ["%d-%m-%Y", "%d/%m/%Y", "%d-%m-%y", "%d/%m/%y", "%d %b %Y", "%d-%b-%Y", "%Y-%m-%d"]


def parse_dates(values):
    """Turn text dates into real dates. Anything unreadable becomes empty (NaT)."""
    text = values.astype(str).str.strip()
    dates = pd.Series(pd.NaT, index=values.index, dtype="datetime64[ns]")
    for date_format in DATE_FORMATS:
        dates = dates.fillna(pd.to_datetime(text, format=date_format, errors="coerce"))
    return dates


def parse_amounts(values):
    """Turn amounts such as "₹1,250.50" into numbers. Anything unreadable becomes empty (NaN)."""
    text = values.astype(str).str.replace(r"₹|,|\s|^(?:Rs\.?|INR)", "", regex=True, case=False)
    return pd.to_numeric(text, errors="coerce")


def date_to_datetime_converter(df):
    df = df.copy()
    df["Date"] = parse_dates(df["Date"])
    return df
