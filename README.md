# rupee-guardian
An AI to Empower Your Financial Well-Being

Rupee Guardian analyses your expenses and financial goals, and works out the best route to budget, save and invest. It runs on your own computer, reads your expenses from a CSV file, and answers questions such as "Can I buy a ₹40,000 watch?" from your real figures.

## What it does

| Page | What you can do there |
|---|---|
| Dashboard | See income, spending, money left over and budgets for any month |
| My Plan | Compare three routes, see which one is best for you and what to do first, and turn it into budgets |
| Add Expense | Add one entry or upload a CSV, then search the list and delete entries you added |
| Goals | Set a target and a date, and see what to save each month and whether that is realistic |
| Insights | See what changed, unusual payments, a savings projection and a health score |
| AI Assistant | Ask questions in plain words and see the figures behind each answer |
| Settings | Set your name, income, current savings and a budget for each type |

## How the best route is chosen

My Plan compares three routes: keep spending as you are, or spend 10% or 25% less on the types you could cut back on. For each one it works out:

1. **Budget:** an amount for each type of expense.
2. **Save:** how to divide the money that is left between emergency savings and your goals, and when each one is ready.
3. **Invest:** the kinds of places that suit each part, such as deposits, debt funds, index funds, PPF or NPS, with their risks.

The best route has the smallest cut that finishes every goal on time and fills three months of emergency savings within two years. If no route does both, the app shows the one that gets closest and what would help.

## Run it

You need Python 3.13, the version it was built and tested with. In PowerShell, from the project folder:

```powershell
python -m venv venv
venv\Scripts\python -m pip install -r requirements.txt
Copy-Item .env.example .env
venv\Scripts\python -m streamlit run app.py
```

If you already have a `.env` file, skip the `Copy-Item` line, because it would replace your file.

The app opens at http://localhost:8501. To turn the AI on, put a free [Groq key](https://console.groq.com/keys) in `.env` as `rupee_Token` and restart the app. Without a key everything else works, and the assistant shows the matching calculation instead of a written answer.

## Your data

| File | What it holds | Changed by the app? | In Git? |
|---|---|---|---|
| `data/raw/transactions.csv` | The original expenses | Never | Yes |
| `data/manual/salary_profile.json` | Monthly income | Never | Yes |
| `data/manual/added_expenses.csv` | Entries you add or upload | Yes | No, ignored |
| `data/manual/my_settings.json` | Settings, budgets and goals | Yes | No, ignored |

To use your own expenses, replace `transactions.csv`. It needs the columns `Date`, `Type` and `Amount`. Dates are read with the day first, such as `29-07-2026`. Anything you commit to a public repository can be read by everyone, so keep private data out of the two files that are in Git.

## How the AI works

```
question -> AI picks a calculation -> Python calculates -> AI writes the answer -> Python checks every figure
```

- **The AI is told never to do the arithmetic.** It picks from 15 calculations written in Python.
- If the answer has a figure that isn't in the results or in your question, the AI gets one more try. If that fails too, you see the plain results instead.
- Each question uses 2 or 3 requests. In December 2026 the free limit was 100 requests a day, so about 30 to 50 questions.
- If the free limit runs out or Groq can't be reached, keywords pick the calculation and you still get the figures.
- The CSV itself is not sent to Groq. It does get your question, the last few messages, your income, your expense types, the months you have data for, and the results of the calculation. Those results can include single payments, budgets and goals.
- The check catches made-up and miscalculated figures. It can't catch a real figure used in the wrong place, so open "Figures behind this answer" before a big decision.

This is general information, not financial or investment advice.

## Limits

- The same income is used for every month.
- The CSV has no bank balance, so "left over" means income minus spending. Your savings count only if you enter them in Settings.
- The health score is this app's own simple formula, not an official or credit score.
- The plan assumes that every month is like your average one, and it counts no interest or returns.
- My Plan names kinds of investments, never a bank, fund or company. It doesn't know your age, tax or how much risk suits you.
- There is no login, so the app only opens on the computer it runs on (set in `.streamlit/config.toml`).

## Run the tests

```powershell
venv\Scripts\python -m pip install -r requirements-dev.txt
venv\Scripts\python -m pytest -q
```

The tests use temporary copies of the data and never call the AI service.

## More

- [docs/PLAN.md](docs/PLAN.md): what is built, how the figures are worked out, and what comes later
- [docs/rupee_guardian_simple_structure.txt](docs/rupee_guardian_simple_structure.txt): what each file does
