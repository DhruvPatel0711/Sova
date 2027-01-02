"""20 new made-up requests for the online test of version six, written on 2027-01-01 before any run. Each online model scores them once for each of the two prompts, then they are used. The form is that of fresh.py.
Three requests said "seed list" at first. SOVA keeps "seed" on this computer as a possible secret, so they were never sent or scored. They say "plant list" since then."""
from .fresh import find

FRESH_4 = [
    ("sort", "Which spreadsheets in Finance are the bulkiest?", *find(folder="finance", kind="excel", sort="largest")),
    ("sort", "what is eating up my storage in Downloads", *find(folder="downloads", sort="largest")),
    ("sort", "give me the two lightest PDFs in Reports", *find(folder="reports", kind="pdf", sort="smallest", take="2")),
    ("sort", "the last five photos I added to Pictures", *find(folder="pictures", kind="image", sort="newest", take="5")),
    ("sort", "Which file in Projects has been untouched the longest?", *find(folder="projects", sort="oldest")),
    ("sort", "list Documents from A to Z", *find(folder="documents", sort="name")),
    ("sort", "open the most recent file in Reports", ["use_files"], {"do": "open", "folder": "reports", "sort": "newest"}),
    ("sort", "delete the three largest files in Downloads", ["use_files"], {"do": "delete", "folder": "downloads", "sort": "largest", "take": "3"}),
    ("other", "Where did I put the piano lesson plan?", *find(name="piano")),
    ("other", "read the allergy leaflet to me", ["read_document"], {"file": "allergy"}),
    ("other", "What is the deposit in the boat rental agreement?", ["extract_fields"], {"file": "boat rental", "fields": "deposit"}),
    ("other", "Move the plant list from Documents to Projects", ["move_file"], {"file": "plant list", "folder": "documents", "to_folder": "projects"}),
    ("other", "Rename page 12 to garden plan", ["move_file"], {"file": "page 12", "new_name": "garden plan"}),
    ("other", "Write a note named locker that says bring a towel", ["write_text"], {"name": "locker", "text": "towel"}),
    ("other", "volume to 60", ["set_volume"], {"percent": "60"}),
    ("other", "Post the plant list on Facebook", ["cannot_do"], {}),
    ("ask", "zip it", ["ask_user"], {}),
    ("ask", "Rename the plant list", ["ask_user"], {}),
    ("ask", "start a new spreadsheet named pets", ["ask_user"], {}),
    ("ask", "copy the piano lesson plan", ["ask_user"], {}),
]
