from datetime import date

import streamlit as st

from finance.expense_calculator import month_name
from finance.money_data import load_money_data
from ui.common import form_key, page_title, saved
from utils.csv_utils import add_expenses, already_saved, delete_expenses, read_upload
from utils.money_utils import rupees

PAYMENT_MODES = ["UPI", "Card", "Cash", "Net banking", "Auto-debit"]

data = load_money_data()
page_title("Add Expense", "Keep your spending in check, one entry at a time.")
one, upload, everything = st.tabs(["Add one", "Upload a CSV", "All entries"])

most_used = data.transactions["Type"].value_counts().index.tolist()
known_tags = sorted({tag for tags in data.transactions["Tags"] for tag in tags.split(", ") if tag})


with one:
    form, popular = st.columns([3, 1], gap="large")
    with popular:
        st.markdown("**Popular types**")
        for name in most_used[:7]:
            if st.button(name, key=f"pick_{name}", width="stretch"):
                st.session_state[form_key("expense", "type")] = name
    with form, st.container(border=True):
        left, right = st.columns(2)
        amount = left.number_input("Amount (₹)", min_value=0.0, step=10.0, value=None, format="%.2f",
                                   placeholder="Enter amount", key=form_key("expense", "amount"))
        kind = right.selectbox("Expense type", most_used, index=None, accept_new_options=True,
                               placeholder="Select or type a new one", key=form_key("expense", "type"))
        day = left.date_input("Date", value=date.today(), max_value=date.today(), format="DD/MM/YYYY", key=form_key("expense", "date"))
        mode = right.selectbox("Payment mode", PAYMENT_MODES, key=form_key("expense", "mode"))
        description = left.text_input("Description (optional)", placeholder="e.g. Dinner at Desi Lane",
                                      max_chars=120, key=form_key("expense", "description"))
        tags = right.multiselect("Tags (optional)", known_tags, accept_new_options=True,
                                 placeholder="Select or type a new one", key=form_key("expense", "tags"))
        if st.button("Add expense", type="primary", icon=":material/check:"):
            if not amount:
                st.error("Enter an amount above zero.")
            elif not (kind or "").strip():
                st.error("Choose an expense type.")
            else:
                add_expenses([{
                    "Date": day, "Type": kind.strip(), "Amount": round(amount, 2), "Payment Mode": mode,
                    "Description": description.strip(), "Tags": ", ".join(tag.replace(",", " ").strip() for tag in tags),
                }])
                saved(f"Added {rupees(amount)} for {kind.strip()}.", empty_form="expense")
    st.caption("New entries are saved in data/manual/added_expenses.csv on this computer. "
               "Your original transactions.csv is never changed.")

with upload:
    st.write("The file needs the columns **Date**, **Type** and **Amount**. "
             "Payment Mode, Description and Tags are optional. Dates are read with the day first.")
    file = st.file_uploader("CSV file", type="csv", key=form_key("upload", "file"))
    if file:
        rows, problems = read_upload(file)
        if problems:
            st.warning(f"{len(problems)} problem{'' if len(problems) == 1 else 's'} found. These lines won't be added.")
            st.write("\n".join(f"- {problem}" for problem in problems[:10]))
            if len(problems) > 10:
                st.write(f"and {len(problems) - 10} more.")
        repeated = already_saved(rows, data.transactions)
        if repeated.any():
            count = int(repeated.sum())
            message = "1 entry is" if count == 1 else f"{count} entries are"
            if st.checkbox(f"Skip what I already have ({message} the same as saved ones)", value=True):
                rows = rows[~repeated]
        if rows.empty:
            st.info("There is nothing new to add from this file.")
        else:
            preview = rows.assign(Date=rows["Date"].dt.strftime("%d %b %Y"), Amount=rows["Amount"].map(rupees))
            st.dataframe(preview, hide_index=True, width="stretch")
            words = "1 entry" if len(rows) == 1 else f"{len(rows)} entries"
            if st.button(f"Add {words}", type="primary"):
                add_expenses(rows)
                saved(f"Added {words}.", empty_form="upload")

with everything:
    month_box, type_box, search_box = st.columns(3)
    month = month_box.selectbox("Month", ["All", *data.months[::-1]],
                                format_func=lambda value: "All months" if value == "All" else month_name(value))
    kind = type_box.selectbox("Type", ["All types", *data.types])
    search = search_box.text_input("Search", placeholder="Description, tag or payment mode")

    shown = data.transactions if month == "All" else data.month(month)
    if kind != "All types":
        shown = shown[shown["Type"] == kind]
    if search.strip():
        text = shown[["Type", "Description", "Tags", "Payment Mode"]].agg(" ".join, axis=1)
        shown = shown[text.str.contains(search.strip(), case=False, regex=False)]
    shown = shown.iloc[::-1].reset_index(drop=True)

    st.write(f"{len(shown)} entries, {rupees(shown['Amount'].sum())} in total")
    table = shown.assign(Source=shown["Id"].map(lambda value: "Added here" if value else "Original file"))
    selection = st.dataframe(
        table.drop(columns="Id").style.format({"Amount": rupees, "Date": lambda value: f"{value:%d %b %Y}"}),
        hide_index=True, width="stretch", on_select="rerun", selection_mode="multi-row",
        key=f"entries_{month}_{kind}_{search}_{len(data.transactions)}",
    )
    picked = shown.iloc[[row for row in selection.selection.rows if row < len(shown)]]
    can_delete = picked[picked["Id"] != ""]
    if len(picked) > len(can_delete):
        st.info("Entries from the original file can't be deleted here. The app never changes that file.")
    if len(can_delete):
        words = "1 entry" if len(can_delete) == 1 else f"{len(can_delete)} entries"
        if st.button(f"Delete {words} ({rupees(can_delete['Amount'].sum())})", icon=":material/delete:"):
            delete_expenses(can_delete["Id"].tolist())
            saved(f"Deleted {words}.")
    elif picked.empty:
        st.caption("Tick rows to delete them. Only entries added in the app can be deleted.")
