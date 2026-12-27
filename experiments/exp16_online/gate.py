"""The gate is part of SOVA now, see sova/online.py. Experiments share its counter, keep the answers to made-up requests, and wait for a free minute."""
from pathlib import Path

from sova.online import COUNTS, MODELS, Stop, send  # noqa: F401
from sova.online import Gate as _Gate


def Gate(answers, send=send):
    return _Gate(COUNTS, send, answers=Path(answers))
