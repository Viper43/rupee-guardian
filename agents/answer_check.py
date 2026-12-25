"""Checks that every figure in an AI answer comes from the calculations or from the question.

It catches made-up and miscalculated figures. It can't catch a real figure used in the wrong place.
"""
import re
from dataclasses import dataclass

UNITS = {"k": 1_000, "thousand": 1_000, "lakh": 100_000, "lac": 100_000, "crore": 10_000_000, "cr": 10_000_000}
NUMBER = re.compile(
    r"(?<![\w.])(?P<currency>₹\s*|rs\.?\s*|inr\s*)?"
    r"(?P<number>\d+(?:,\d+)*(?:\.\d+)?)"
    r"\s*(?:(?P<unit>k|thousand|lakhs?|lacs?|crores?|cr)\b)?"
    r"\s*-?\s*(?P<after>%|percent\b|rupees\b|months?\b)?",
    re.IGNORECASE,
)
SMALL_COUNT = 10  # counts and list numbers such as "2 things" are not worth checking


@dataclass(frozen=True)
class Figure:
    text: str
    value: float
    tolerance: float  # half of the last digit shown, so ₹8,692 matches ₹8,692.14
    kind: str         # money, percent, months or plain


def tidy(answer):
    """Replace the special spaces and hyphens that the model sometimes uses in and around numbers."""
    answer = re.sub(r"(?<=\d)[\u202f\u2009\u00a0](?=\d{2,3}\b)", ",", answer)
    answer = re.sub(r"(?<=\d)[\u202f\u2009\u00a0](?=%)", "", answer)
    return re.sub(r"[\u202f\u2009\u00a0]", " ", answer).replace("\u2011", "-").strip()


def read_figures(text):
    """Every number in a text, with its size and kind."""
    figures = []
    for match in NUMBER.finditer(text):
        number = match["number"].replace(",", "")
        unit = UNITS.get((match["unit"] or "").lower().rstrip("s"), 1)
        after = (match["after"] or "").lower()
        if match["currency"] or match["unit"] or after == "rupees":
            kind = "money"
        elif after in ("%", "percent"):
            kind = "percent"
        elif after.startswith("month"):
            kind = "months"
        else:
            kind = "plain"
        decimals = len(number.partition(".")[2])
        figures.append(Figure(match[0].strip(), float(number) * unit, 0.5 * 10 ** -decimals * unit, kind))
    return figures


def find_unsupported(answer, results_text, question):
    """The figures in the answer that are not in the results or the question."""
    from_results = read_figures(results_text)
    from_question = read_figures(question)

    def is_supported(figure):
        if figure.kind == "plain" and (figure.value <= SMALL_COUNT or figure.value == 100):
            return True
        same_kind = [known for known in from_results if figure.kind in ("plain", known.kind)]
        return any(abs(figure.value - known.value) <= figure.tolerance + 1e-6 for known in same_kind + from_question)

    return [figure.text for figure in read_figures(answer) if not is_supported(figure)]
