"""Small helpers for the scoring scripts."""
import re
import subprocess


def words(t):
    t = t.lower().replace("first of december", "1st of december").replace(" one ", " 1 ")
    return re.sub(r"[^a-z0-9 ]", "", re.sub(r"[.\-](?=\w)", " ", t)).split()


def errors(a, b):  # word edit distance
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        last, row[0] = row[0], i
        for j, y in enumerate(b, 1):
            last, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, last + (x != y))
    return row[-1]


def loaded():
    out = subprocess.run(["ollama", "ps"], capture_output=True, text=True).stdout
    return [x.split()[0] for x in out.splitlines()[1:] if x.strip()]
