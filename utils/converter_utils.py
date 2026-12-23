import pandas as pd

def date_to_datetime_converter(df):
    df["Date"] = pd.to_datetime(df["Date"])

    return df