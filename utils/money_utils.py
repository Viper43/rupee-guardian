def rupees(amount, paise=True):
    """Format an amount the Indian way: 101257.89 -> ₹1,01,257.89"""
    amount = round(float(amount), 2 if paise else 0)
    whole, _, decimals = f"{abs(amount):.2f}".partition(".")
    head, tail = whole[:-3], whole[-3:]
    groups = []
    while head:
        groups.insert(0, head[-2:])
        head = head[:-2]
    text = ",".join(groups + [tail])
    if paise and decimals != "00":
        text += f".{decimals}"
    return f"-₹{text}" if amount < 0 else f"₹{text}"


def percent(value):
    return f"{round(float(value), 1):g}%"
