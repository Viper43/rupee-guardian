import json
from datetime import date

import numpy as np
import pandas as pd


def _convert(value):
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, (date, pd.Timestamp)):
        return value.strftime("%Y-%m-%d")
    raise TypeError(f"Can't turn {type(value).__name__} into JSON")


def to_json(value):
    """Turn a context or a tool result into JSON text for the AI."""
    return json.dumps(value, default=_convert, ensure_ascii=False)
