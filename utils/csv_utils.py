import pandas as pd

def get_data():
    transaction_df = pd.read_csv("data/raw/transactions.csv")
    return transaction_df

if __name__ == "__main__":
    print(get_data())
