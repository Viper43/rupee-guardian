"""Shows calculation results as readable text without any AI."""

NOTHING_FOUND = (
    "I can answer questions about your own spending, budgets, goals, savings and purchases. "
    'Try "Where did I spend the most in October?" or "Can I buy a ₹40,000 watch?"'
)


def label(key):
    return key.replace("_", " ").capitalize()


def _cell(value):
    if isinstance(value, bool):
        return "Yes" if value else "No"
    return str(value).replace("|", "\\|")


def _table(rows):
    columns = list(rows[0])
    lines = ["| " + " | ".join(label(column) for column in columns) + " |", "|" + "---|" * len(columns)]
    lines += ["| " + " | ".join(_cell(row[column]) for column in columns) + " |" for row in rows]
    return "\n".join(lines)


def _blocks(rows):
    """Rows with a conclusion of their own are too wide for a table, so each gets its name, conclusion and a list."""
    texts = []
    for row in rows:
        name, *others = row
        texts.append(f"**{_cell(row[name])}**\n\n" + result_to_text({key: row[key] for key in others}))
    return "\n\n".join(texts)


def result_to_text(result):
    """One result as Markdown: single values as a list, and rows as a table."""
    if "error" in result:
        return result["error"]
    parts, bullets = [], []
    for key, value in result.items():
        if key == "in_short":
            continue
        if isinstance(value, dict):
            parts.append(f"**{label(key)}**\n\n" + result_to_text(value))
        elif isinstance(value, list) and value and isinstance(value[0], dict):
            parts.append(_blocks(value) if "in_short" in value[0] else f"**{label(key)}**\n\n" + _table(value))
        elif isinstance(value, list):
            parts.append(f"**{label(key)}**\n\n" + "\n".join(f"- {_cell(item)}" for item in value))
        else:
            bullets.append(f"- {label(key)}: **{_cell(value)}**")
    opening = [result["in_short"]] if "in_short" in result else []
    return "\n\n".join(opening + (["\n".join(bullets)] if bullets else []) + parts)


def plain_answer(results):
    return "\n\n".join(result_to_text(item["result"]) for item in results) if results else NOTHING_FOUND
