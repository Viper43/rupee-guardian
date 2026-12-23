from utils.csv_utils import get_data
from finance.cashflow import cashflow

def calculate_required_data():
    data = get_data()
    statement = cashflow(data)

    print(statement)



if __name__ == "__main__":
    calculate_required_data()