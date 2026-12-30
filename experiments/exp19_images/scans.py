"""Scanned invoices saved as images: reading for fields against looking. Made-up papers in a temporary folder. python -m experiments.exp19_images.scans (needs the local models)."""
import tempfile
from pathlib import Path
from sova import documents as D, planner as P
from sova.documents import FieldSpec
from sova.tasks import load_preset
from tests.samples import make
from evals.pictures import PAGES, CSS
from evals.run_pictures import draw
SPECS = load_preset("invoices")["fields"]
p = P.Planner([]); tmp = Path(tempfile.mkdtemp())
ASK = {"vendor": "who is the invoice {} from", "number": "what is the invoice number on {}", "date": "what is the invoice date on {}", "total": "what is the total on {}"}
docs = [(f, w) for f, w in make(tmp).items() if f.suffix in (".png", ".jpg")][:4]
norm = lambda s: "".join(c for c in str(s).casefold() if c.isalnum())
r = {"read": 0, "look": 0}; n = 0
draw({k: v for k, v in PAGES.items() if v[0] == "file"}, CSS, tmp)
F = lambda n, t, *l: [FieldSpec(name=n, type=t, labels=[n, *l])]
for name, f, want in (("budget", F("still open for the hostel", "money", "amount", "remaining", "open"), "1410"), ("budget", F("museum", "money", "paid", "amount"), "185"), ("rainfall", F("day", "date", "driest"), "Wed"), ("ticket", F("email address", "text"), "none")):
    print("PICTURE by reading", name, "want", want, "| got", [(x.value, x.review) for x in D.extract(D.read(tmp / f"{name}.png"), f)], flush=True)

for f, want in docs:
    found = D.extract(D.read(f), SPECS); seen = D.look(f)
    for spec, got, value in zip(SPECS, found, want):
        reply = p.look(ASK[spec.name].format(f.name), seen.picture, seen.text); n += 1
        a = got.value == value
        if spec.name == "date": b = value in [d.isoformat() for w in [reply] for d in sum((D.parse_date(x.strip(" .,")) for x in __import__("re").findall(r"\d{4}-\d\d-\d\d|\d{1,2}[./]\d{1,2}[./]\d{4}|\d{1,2}\w* \w+,? \d{4}|\w+ \d{1,2}\w*,? \d{4}", reply)), [])]
        elif spec.name == "total": b = norm(value).lstrip("0") in norm(reply)
        else: b = norm(value) in norm(reply)
        r["read"] += a; r["look"] += b
        print(f.name, spec.name, "want", value, "| read", a, got.value, got.review, "| look", b, reply, flush=True)
print("SCANS", r, "of", n, flush=True)
