# Rupee Guardian plan

Last updated: 24 December 2026

## Purpose

Analyse expenses and financial goals, and work out the best route to budget, save and invest.

## Where it stands

Version 1 is a Streamlit app with an AI assistant. It uses CSV and JSON files as its data and runs on one computer for one person.

The first plan was a larger system with a separate backend, a database and login. Version 1 leaves those out, because one person with one CSV file doesn't need them yet. The calculations and the AI are kept apart from the pages, so a backend could use them later.

## Built in version 1

| Part | Where |
|---|---|
| Seven pages: Dashboard, My Plan, Add Expense, Goals, Insights, AI Assistant, Settings | `app.py`, `ui/` |
| Reading the CSV, adding, uploading and deleting entries | `utils/` |
| Best route to budget, save and invest | `finance/routes.py`, `finance/saving_options.py` |
| Cash flow, budgets, goals, affordability, projection, health score, insights | `finance/` |
| AI assistant with 15 calculations and a check on every figure | `agents/` |
| Automated tests | `tests/` |

## How the figures are worked out

| Figure | Rule |
|---|---|
| Spending | All entries except investments, mutual funds and SIPs. Those count as savings, because the money is still yours |
| Left over | Income minus spending. The same income is used for every month |
| Full month | A month that is over and has entries in its first 7 and last 7 days. Only full months are used in averages |
| Usual month | The middle value (median) of the full months, so one holiday doesn't distort it |
| Unusual payment | More than Q3 + 3 × IQR for its type, and at least ₹1,000. The type needs 8 payments or more |
| Goal | What remains, divided by the months until the date, compared with what is normally left after investing |
| Affordability | Savings above a reserve of 3 months' average spending can be used. The rest is saved up from what is normally left over |
| Projection | Current savings plus the average, best or worst month so far, repeated. No returns are assumed |
| Health score | Four parts of 25 points: money left over, loan payments, budgets kept and emergency savings. Parts without data are left out and the score is scaled up |

## How the best route is worked out

| Part | Rule |
|---|---|
| Routes | As you are, Balanced (10% less) and Faster (25% less). Only flexible types are cut |
| Flexible types | Chosen on My Plan. Until then the names decide: loans, insurance, household, transport, utilities and similar are not flexible |
| Budget for a type | Its average over the full months. A regular cost that began later, such as a new insurance, counts only from the month it began |
| Types that don't come up every month | Spread over the full months, as an amount to put aside. They don't get a monthly budget |
| Free to save | Income minus the budgets, minus what is normally invested. Investing can be paused on My Plan |
| Dividing the money | Goals that can be finished on time get what they need first. Emergency savings get the rest, or half of the rest when other goals will be late. After that it goes to long-term investing |
| Goals | Filled one at a time, earliest date first |
| Emergency savings | Three months of average spending. Money already saved for goals isn't counted |
| Best route | The smallest cut that finishes every goal on time and fills the emergency savings within 24 months. Otherwise the most goals on time, then the earliest emergency savings |
| Investments | By when the money is needed: any day, within 3 years, 3 to 5 years, or later |

The limits are at the top of `finance/routes.py` and `finance/saving_options.py`. The limits in the health score are common rules of thumb chosen for this app. They are at the top of `finance/health.py`.

## Decisions and reasons

- **Python calculates and the AI writes.** Language models make arithmetic mistakes. Every figure in an answer is checked against the results before it is shown.
- **The app never changes the original files.** New entries and settings go to two separate files that Git ignores.
- **Only a free AI model is used.** If the free limit runs out, the app still shows the figures.
- **The app names kinds of investments, not products, and shows no interest rates.** It doesn't know a person's age, tax or risk, and rates change. The rules it mentions for deposits, PPF and NPS were checked in December 2026 and need a yearly check.
- **Conclusions such as "not yet on track" are also written by Python.** In testing, the AI copied the right figures but sometimes drew an unclear conclusion from them.

## Later, in this order

1. **Income by month.** A raise or a bonus changes every "left over" figure, and one fixed income can't show it.
2. **Loans and Investments pages.** They need data that the CSV doesn't have: loan balance, interest rate, holdings and current value. With the loan's rate, My Plan could also compare paying it off sooner with investing.
3. **Net worth.** It needs the loan and investment data first.
4. **Bank statement import.** Each bank has its own format, and entries would need a type picked automatically.
5. **Database, FastAPI backend and login.** Worth it once more than one person or device uses the app.
6. **Docker and hosting.** Only after login, because the app shows private data to anyone who can open it.

The full file-by-file version of steps 2 to 6 is in `detailed_structure_with_description.txt`.
