"""Fill and submit a local form with installed browsers. No browser is downloaded."""
import json, sys, tempfile, time
from pathlib import Path
from playwright.sync_api import sync_playwright

HTML = """<!doctype html><title>Fixture</title><form id=f><label>Vendor <input name=v></label>
<label>Amount <input name=a type=number></label><button>Save</button></form><p role=status></p>
<script>f.onsubmit=e=>{e.preventDefault();document.querySelector('[role=status]').textContent=
`Saved ${f.v.value} ${f.a.value}`}</script>"""
out = {}
with tempfile.TemporaryDirectory() as d, sync_playwright() as p:
    page_file = Path(d, "form.html"); page_file.write_text(HTML, encoding="utf-8")
    for channel in ("msedge", "chrome", None):
        t = time.perf_counter()
        try:
            b = p.chromium.launch(channel=channel, headless=True)
            page = b.new_page(); page.goto(page_file.as_uri())
            page.get_by_label("Vendor").fill("Acme"); page.get_by_label("Amount").fill("42")
            page.get_by_role("button", name="Save").click()
            text = page.get_by_role("status").inner_text()
            out[channel or "bundled"] = dict(ok=text == "Saved Acme 42", version=b.version,
                                             seconds=round(time.perf_counter() - t, 2))
            b.close()
        except Exception as e:
            out[channel or "bundled"] = dict(ok=False, error=str(e).splitlines()[0][:160])
print(json.dumps(out, indent=1))
sys.exit(not out["msedge"]["ok"])
