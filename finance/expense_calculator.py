import calendar


def calculate_expense(transactions):
    overall_summary = {
        "total_expense": transactions["Amount"].sum(),
        "category_wise_total": transactions.groupby("Type")["Amount"].sum().to_dict(),
        "transaction_count": len(transactions)
    }
    return overall_summary

def calculate_total_monthly_expense(transactions):
    monthly_summary = []

    for (year, month), data in transactions.groupby([transactions["Date"].dt.year, transactions["Date"].dt.month]):

        monthly_summary.append({
            "month": calendar.month_name[month],
            "year": year,
            "total_transactions": len(data),
            "categorical_total": (
                data.groupby("Type")["Amount"]
                .sum()
                .to_dict()
            ),
            "total_expense": data["Amount"].sum()
        })

    return monthly_summary

def calculate_total_categorical_expense():
    return


