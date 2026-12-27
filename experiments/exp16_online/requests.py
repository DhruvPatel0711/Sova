"""20 new made-up requests with several steps, in the format of evals/plans.py. Written on 2026-12-27 before any run, to be scored once for each model.
"""
from evals.plans import DATE

COMPANY = "vendor|company|seller|supplier|from|sender|issuer|issued by|name|store|shop|customer|client|clinic|doctor|by|.* name"
MONEY = "amount|total|price|cost|value|fine|sum|.* amount|total .*"

NEW = [
    ("Go through the plumbing bills from August and put the address and the total in an Excel file named repairs",
     [dict(find=dict(words="plumbing bill"), keep=[(DATE, "date", "2026-08-01..2026-08-31")], facts=["address", "total|total amount"], sheet=dict(name="repairs"))]),
    ("Arrange the music in Downloads into a folder for each album", [dict(find=dict(folder="downloads", words="music?", kind="other?"), move=dict(folder_per="album|album name"))]),
    ("Which travel insurance policies run out before April 2027? Tell me the insurer and the policy number",
     [dict(find=dict(words="travel insurance policy|travel insurance policies|travel insurance"), keep=[(DATE + "|expir.*|run out|runs out|ends?|valid.*", "date", "..2027-03-31")], facts=["insurer|insurer name", "policy number"])]),
    ("Take the biggest presentation in Reports and put it in Projects", [dict(find=dict(folder="reports", kind="powerpoint", words="presentation?", order="largest", take=1), move=dict(to_folder="projects"))]),
    ("Name each of the boarding passes after the airline and the destination", [dict(find=dict(words="boarding pass|boarding passes"), rename=["airline|airline name", "destination"])]),
    ("change the name of guest list to wedding guests, and put seating chart in Documents",
     [dict(find=dict(words="guest list"), rename=["wedding guests"]), dict(find=dict(words="seating chart"), move=dict(to_folder="documents"))]),
    ("Pull the patient, the medicine and the dose out of all prescriptions from Linden Clinic and save them as a spreadsheet",
     [dict(find=dict(words="prescription"), keep=[(COMPANY, "text", "linden clinic")], facts=["patient|patient name", "medicine|medicine name", "dose"], sheet=dict())]),
    ("Which parking fines are below 40 euros? List the street and the date",
     [dict(find=dict(words="parking fine"), keep=[(MONEY, "under", "40")], facts=["street|street name", DATE])]),
    ("Move the text files I edited this month from Projects to a folder called Drafts",
     [dict(find=dict(folder="projects", kind="text", changed="2026-12-01..2026-12-31"), move=dict(to_folder="drafts"))]),
    ("Sort the school letters by teacher into folders inside Documents", [dict(find=dict(words="school letter"), move=dict(to_folder="documents", folder_per="teacher|teacher name"))]),
    ("Make an overview in Excel of all leasing contracts with the car, the monthly rate and the end date, sorted by end date",
     [dict(find=dict(words="leasing contract"), facts=["car|car name", "monthly rate|rate", "end date"], sheet=dict(name="overview?|leasing contracts?", sort_by="end date"))]),
    ("Gather the orders from Globex over 300 dollars in a folder called Big orders",
     [dict(find=dict(words="order"), keep=[(COMPANY, "text", "globex"), (MONEY, "over", "300")], move=dict(to_folder="big orders"))]),
    ("Shift the PDFs out of Projects into Reports and the photos out of Documents into Pictures",
     [dict(find=dict(folder="projects", kind="pdf"), move=dict(to_folder="reports")), dict(find=dict(folder="documents", kind="image"), move=dict(to_folder="pictures"))]),
    ("Rename the pictures in Projects to garden and a number, newest first", [dict(find=dict(folder="projects", kind="image", order="newest"), rename=["garden", "number"])]),
    ("Show me the hotel and the city in the booking confirmations for March, then move them to a folder called Spring trip",
     [dict(find=dict(words="booking confirmation"), keep=[(DATE, "date", "2026-03-01..2026-03-31|2027-03-01..2027-03-31")], facts=["hotel|hotel name", "city|city name"], move=dict(to_folder="spring trip"))]),
    ("Add the date before the name of each meeting protocol in Reports", [dict(find=dict(folder="reports", words="meeting protocol"), rename=[DATE, "old name"])]),
    ("Which job offers are in Vienna? Show the employer and the salary",
     [dict(find=dict(words="job offer"), keep=[("city|place|location|address|town|workplace|text|content|.* location|place .*", "text", "vienna")], facts=["employer|employer name", "salary"])]),
    ("Read the complaint letters and write an answer to each one", "cannot"),
    ("Find all pay stubs from last year and upload them to the tax portal", "cannot"),
    ("Put those in order by the amount", "ask"),
]
