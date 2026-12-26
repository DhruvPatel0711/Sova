r"""Milestone 5: a made-up history and what someone would type to find one thing in it again. evals/run_memory.py scores it.
QUERIES with ENTRIES were written and hashed before the search existed and are scored once (see docs/ROADMAP.md). DEV_QUERIES with DEV_ENTRIES are for tuning.

One entry a line: tag | day | time | what the user said | how it ended | names of files, apps or sites, with ; between them
Only entries that a query looks for have a tag. What was typed in apps and forms is never kept, so those lines have no words.
"""
from datetime import date

TODAY = date(2026, 12, 25)  # a Friday
MONTHS = "January February March April May June July August September October November".split()

_ENTRIES = r"""
lease | 2026-11-03 | 10:12 | move the lease agreement to the flat folder | Now at Documents\Flat\Lease agreement 2026.pdf | Documents\Lease agreement 2026.pdf → Documents\Flat\Lease agreement 2026.pdf
 | 2026-11-03 | 10:15 | read the lease agreement | Lease agreement 2026.pdf | Documents\Flat\Lease agreement 2026.pdf
leaseend | 2026-11-04 | 09:02 | when does the lease end | From Lease agreement 2026.pdf | Documents\Flat\Lease agreement 2026.pdf
 | 2025-11-20 | 18:40 | read the old lease | Lease agreement 2024.pdf | Documents\Archive\Lease agreement 2024.pdf
 | 2026-11-05 | 11:00 | move the flat inventory list to the flat folder | Now at Documents\Flat\Inventory.xlsx | Documents\Inventory.xlsx → Documents\Flat\Inventory.xlsx
 | 2026-11-05 | 11:03 | find photos of the flat | Found 14 files | Pictures
vet | 2026-10-14 | 17:21 | rename the scan to Miso vet bill October | Now at Documents\Cat\Miso vet bill October.jpg | Documents\Cat\scan0031.jpg → Documents\Cat\Miso vet bill October.jpg
 | 2026-10-14 | 17:25 | how much was the vet bill | From Miso vet bill October.jpg | Documents\Cat\Miso vet bill October.jpg
 | 2026-05-02 | 08:30 | move the vaccination card to the cat folder | Now at Documents\Cat\Vaccination card.pdf | Downloads\Vaccination card.pdf → Documents\Cat\Vaccination card.pdf
 | 2026-05-02 | 08:41 | search the web for cat food for sensitive stomachs | The results are in SOVA's browser | 
wedding | 2026-08-19 | 20:05 | make a spreadsheet called wedding guests with columns name, table and meal | Saved Documents\Wedding\wedding guests.xlsx | Documents\Wedding\wedding guests.xlsx
 | 2026-08-20 | 20:10 | open the wedding guests | Wedding guests.xlsx | Documents\Wedding\wedding guests.xlsx
 | 2026-08-21 | 19:00 | find the wedding speech | Found 2 files | Documents
 | 2026-09-14 | 12:00 | move all wedding photos to the Wedding 2026 folder | Done: 212 changes made and checked | Pictures\IMG_4001.jpg → Pictures\Wedding 2026\IMG_4001.jpg; Pictures\IMG_4002.jpg → Pictures\Wedding 2026\IMG_4002.jpg; and 210 more
caterer | 2026-08-25 | 13:12 | what does the caterer charge per person | From Quote Saffron Kitchen.pdf | Documents\Wedding\Quote Saffron Kitchen.pdf
 | 2026-08-25 | 13:20 | what does the band charge | From Quote The Night Owls.pdf | Documents\Wedding\Quote The Night Owls.pdf
 | 2026-08-26 | 13:20 | what does the florist charge for the arch | From Quote Petal and Stem.docx | Documents\Wedding\Quote Petal and Stem.docx
cv | 2026-09-28 | 21:44 | rename my cv to CV Backend Developer | Now at Documents\Jobs\CV Backend Developer.docx | Documents\Jobs\cv_final_v3.docx → Documents\Jobs\CV Backend Developer.docx
 | 2026-09-28 | 21:50 | read the cover letter for Northwind | Cover letter Northwind.docx | Documents\Jobs\Cover letter Northwind.docx
 | 2026-10-01 | 21:50 | read the cover letter for Contoso | Cover letter Contoso.docx | Documents\Jobs\Cover letter Contoso.docx
offer | 2026-11-17 | 18:02 | what salary is in the offer from Contoso | From Offer letter Contoso.pdf | Downloads\Offer letter Contoso.pdf
 | 2026-11-17 | 18:09 | move the Contoso offer to Jobs | Now at Documents\Jobs\Offer letter Contoso.pdf | Downloads\Offer letter Contoso.pdf → Documents\Jobs\Offer letter Contoso.pdf
interview | 2026-10-20 | 08:15 | search the web for python interview questions about generators | The results are in SOVA's browser | 
 | 2026-10-20 | 08:35 | search the web for python list sorting speed | The results are in SOVA's browser | 
 | 2026-10-22 | 08:15 | search the web for system design interview tips | The results are in SOVA's browser | 
taxreport | 2026-07-02 | 15:30 | find all receipts from June, sort them by shop and list the totals in Excel | Done: 18 changes made and checked | Documents\Receipts\r01.pdf → Documents\Receipts\Ikea\r01.pdf; Documents\Receipts\r02.pdf → Documents\Receipts\Lidl\r02.pdf; Documents\Receipts\Receipts June 2026.xlsx
 | 2026-07-02 | 15:52 | undo | 17 files put back | Documents\Receipts\Ikea\r01.pdf → Documents\Receipts\r01.pdf; Documents\Receipts\Lidl\r02.pdf → Documents\Receipts\r02.pdf
 | 2026-08-02 | 15:30 | find all receipts from July, sort them by shop and list the totals in Excel | Done: 23 changes made and checked | Documents\Receipts\r40.pdf → Documents\Receipts\Ikea\r40.pdf; Documents\Receipts\Receipts July 2026.xlsx
 | 2026-06-08 | 10:00 | find the tax return | Found 3 files | Documents
taxmove | 2026-06-08 | 10:04 | move the tax return 2025 to the accountant folder | Now at Documents\Accountant\Tax return 2025.pdf | Documents\Tax return 2025.pdf → Documents\Accountant\Tax return 2025.pdf
 | 2025-06-11 | 10:04 | move the tax return 2024 to the accountant folder | Now at Documents\Accountant\Tax return 2024.pdf | Documents\Tax return 2024.pdf → Documents\Accountant\Tax return 2024.pdf
carinsurance | 2026-03-12 | 09:40 | when does the car insurance run out | From Car insurance policy.pdf | Documents\Car\Car insurance policy.pdf
 | 2026-03-12 | 09:45 | when does the home insurance run out | From Home insurance policy.pdf | Documents\Flat\Home insurance policy.pdf
 | 2026-04-22 | 16:45 | read the travel insurance terms | Travel insurance terms.pdf | Documents\Trips\Travel insurance terms.pdf
garage | 2026-09-07 | 12:31 | move the garage invoice to Car | Now at Documents\Car\Invoice brake pads.pdf | Downloads\Invoice brake pads.pdf → Documents\Car\Invoice brake pads.pdf
 | 2026-09-07 | 12:40 | search the web for winter tyres 205 55 R16 | The results are in SOVA's browser | 
lisbon | 2026-06-29 | 22:10 | put the Lisbon pictures in a folder called Lisbon 2026 | Done: 86 changes made and checked | Pictures\DSC_0101.jpg → Pictures\Lisbon 2026\DSC_0101.jpg; Pictures\DSC_0102.jpg → Pictures\Lisbon 2026\DSC_0102.jpg; and 84 more
 | 2026-02-15 | 22:10 | put the Oslo pictures in a folder called Oslo 2026 | Done: 41 changes made and checked | Pictures\DSC_0001.jpg → Pictures\Oslo 2026\DSC_0001.jpg; and 40 more
 | 2026-06-10 | 07:55 | search the web for flights to Lisbon in June | The results are in SOVA's browser | 
boarding | 2026-06-20 | 05:12 | find my boarding pass | Found 1 file | Downloads
 | 2026-06-19 | 21:00 | what time is the hotel check in | From Hotel Alfama booking.pdf | Documents\Trips\Hotel Alfama booking.pdf
spotify | 2026-12-11 | 19:30 | open Spotify | Opened Spotify | Spotify
 | 2026-12-12 | 09:30 | open Word | Opened Word | Word
 | 2026-12-13 | 09:30 | open Paint | Opened Paint | Paint
 | 2026-12-14 | 09:30 | open Photos | Opened Photos | Photos
calc | 2026-12-02 | 14:00 |  | Done in Calculator: 8 things | Calculator
 | 2026-12-03 | 14:00 |  | Done in Clock: 2 things | Clock
 | 2026-12-16 | 18:20 |  | Done in Notepad: 1 thing | Notepad
library | 2026-12-05 | 11:11 | what are the opening hours on citylibrary.example | From citylibrary.example | citylibrary.example
 | 2026-12-05 | 11:20 | open swimmingpool.example | swimmingpool.example is open | swimmingpool.example
booking | 2026-12-08 | 17:45 |  | Filled in 3 boxes. SOVA has not sent it | bistro-lumiere.example
 | 2026-12-09 | 17:45 |  | Pressed Send report. repairs.example answered | repairs.example
recipe | 2026-04-04 | 18:00 | find the lentil soup recipe | Found 1 file | Documents\Recipes
 | 2026-04-11 | 18:00 | find the pumpkin soup recipe | Found 1 file | Documents\Recipes
 | 2026-04-18 | 17:10 | read the sourdough bread recipe | Sourdough bread.docx | Documents\Recipes\Sourdough bread.docx
garden | 2026-03-29 | 10:20 | rename the garden plan to Vegetable beds 2026 | Now at Documents\Garden\Vegetable beds 2026.pptx | Documents\Garden\plan.pptx → Documents\Garden\Vegetable beds 2026.pptx
 | 2026-03-30 | 10:20 | search the web for when to sow tomatoes | The results are in SOVA's browser | 
school | 2026-09-01 | 07:30 | what day does the autumn holiday start | From Term dates 2026-27.pdf | Documents\School\Term dates 2026-27.pdf
 | 2026-09-02 | 07:30 | move the school trip letter to School | Now at Documents\School\Trip letter.pdf | Downloads\Trip letter.pdf → Documents\School\Trip letter.pdf
homework | 2026-11-24 | 16:05 | read the maths homework | Maths homework week 48.docx | Documents\School\Maths homework week 48.docx
 | 2026-11-24 | 16:25 | read the history homework | History homework week 48.docx | Documents\School\History homework week 48.docx
blood | 2026-10-29 | 13:37 | what is the cholesterol value in the blood test | From Blood test results.pdf | Documents\Health\Blood test results.pdf
 | 2026-10-30 | 13:37 | move the dentist estimate to Health | Now at Documents\Health\Dentist estimate.pdf | Downloads\Dentist estimate.pdf → Documents\Health\Dentist estimate.pdf
 | 2026-10-31 | 13:37 | find the prescription for my glasses | Found 1 file | Documents\Health
largest | 2026-11-29 | 20:20 | show the largest files in Downloads | Found 340 files | Downloads
 | 2026-11-29 | 20:30 | show the newest files in Downloads | Found 340 files | Downloads
email | 2026-12-15 | 10:10 | email the budget to Priya | SOVA cannot do that yet | 
budget | 2026-01-06 | 19:19 | make a spreadsheet called household budget with rent, food, power and transport | Saved Documents\Money\household budget.xlsx | Documents\Money\household budget.xlsx
 | 2026-01-07 | 19:19 | what is the total in the household budget | From household budget.xlsx | Documents\Money\household budget.xlsx
yesterday | 2026-12-24 | 11:30 | rename the gift list to Presents 2026 | Now at Documents\Presents 2026.docx | Documents\list.docx → Documents\Presents 2026.docx
yesterday2 | 2026-12-24 | 16:10 | find the biscuit recipe | Found 2 files | Documents\Recipes
 | 2026-12-23 | 09:00 | read the parcel notice | Parcel notice.pdf | Downloads\Parcel notice.pdf
 | 2026-12-22 | 09:00 | find the choir programme | Found 1 file | Documents
monday | 2026-12-21 | 14:15 | move the heating contract to the flat folder | Now at Documents\Flat\Heating contract.pdf | Downloads\Heating contract.pdf → Documents\Flat\Heating contract.pdf
 | 2026-12-25 | 09:01 | open Notepad | Opened Notepad | Notepad
 | 2026-12-25 | 09:20 | read the warranty for the coffee machine | Coffee machine warranty.pdf | Documents\Flat\Coffee machine warranty.pdf
thesis | 2026-02-03 | 23:10 | rename chapter two to Chapter 2 Methods | Now at Documents\Thesis\Chapter 2 Methods.docx | Documents\Thesis\ch2_draft.docx → Documents\Thesis\Chapter 2 Methods.docx
 | 2026-02-04 | 23:10 | rename chapter three to Chapter 3 Results | Now at Documents\Thesis\Chapter 3 Results.docx | Documents\Thesis\ch3_draft.docx → Documents\Thesis\Chapter 3 Results.docx
 | 2026-02-05 | 23:10 | find my supervisor's comments | Found 4 files | Documents\Thesis
"""

# Things that come back every month look almost the same. The search must tell them apart.
_EVERY_MONTH = r"""
{electricity} | 2026-{m:02}-05 | 18:0{k} | rename the electricity bill to Electricity {month} | Now at Documents\Bills\Electricity {month} 2026.pdf | Downloads\bill_{n}.pdf → Documents\Bills\Electricity {month} 2026.pdf
{phone} | 2026-{m:02}-09 | 08:1{k} | how much is the phone bill for {month} | From Phone {month} 2026.pdf | Documents\Bills\Phone {month} 2026.pdf
{payslip} | 2026-{m:02}-28 | 12:3{k} | move the payslip to Salary | Now at Documents\Salary\Payslip {month} 2026.pdf | Downloads\Payslip {month} 2026.pdf → Documents\Salary\Payslip {month} 2026.pdf
{invoices} | 2026-{m:02}-27 | 17:0{k} | find all invoices from {month}, sort them by vendor and make a spreadsheet | Done: {n} changes made and checked | Documents\Invoices\inv{n}.pdf → Documents\Invoices\Contoso\inv{n}.pdf; Documents\Invoices\Invoices {month} 2026.xlsx
 | 2026-{m:02}-15 | 07:4{k} | open Outlook | Opened Outlook | Outlook
 | 2026-{m:02}-18 | 21:2{k} | find the newest pictures | Found {n} files | Pictures
 | 2026-{m:02}-21 | 21:2{k} | read the meeting notes from {month} | Meeting notes {month}.docx | Documents\Work\Meeting notes {month}.docx
"""


def _read(text):
    return [tuple(part.strip() for part in line.split(" | ", 5)) for line in text.replace("| \n", "|  \n").strip("\n").splitlines()]


def _monthly(text, months=MONTHS):
    out = []
    for m, month in enumerate(months, 1):
        tags = {t: f"{t} {month}" for t in "electricity phone payslip invoices".split()}
        out += _read(text.format(m=m, k=m % 10, n=11 + 7 * m, month=month, **tags))
    return out


ENTRIES = _read(_ENTRIES) + _monthly(_EVERY_MONTH)

QUERIES = [  # (what is typed, tag of the entry it is about, kind)
    ("lease agreement flat folder", "lease", "same words"),
    ("wedding guests spreadsheet", "wedding", "same words"),
    ("tax return 2025", "taxmove", "same words"),
    ("electricity bill April", "electricity April", "same words"),
    ("payslip August", "payslip August", "same words"),
    ("python generators", "interview", "same words"),
    ("Invoice brake pads.pdf", "garage", "file name"),
    ("ch2_draft", "thesis", "file name"),
    ("cv_final_v3.docx", "cv", "file name"),
    ("scan0031", "vet", "file name"),
    ("When did I open Spotify?", "spotify", "question"),
    ("what did the caterer cost", "caterer", "question"),
    ("where did I put the Lisbon photos", "lisbon", "question"),
    ("when did I rename the garden plan", "garden", "question"),
    ("which file had the holiday dates for autumn", "school", "question"),
    ("renaming vegetable bed plans", "garden", "other form"),
    ("sorted receipts for June by shops", "taxreport", "other form"),
    ("insurances for cars", "carinsurance", "other form"),
    ("lentils soup", "recipe", "other form"),
    ("Contoso job offer pay", "offer", "other words"),
    ("biggest downloads", "largest", "other words"),
    ("restaurant booking form", "booking", "other words"),
    ("blood results cholesterol", "blood", "other words"),
    ("elecricity bill for Febuary", "electricity February", "misspelt"),
    ("bording pass", "boarding", "misspelt"),
    ("colesterol", "blood", "misspelt"),
    ("what did I rename yesterday", "yesterday", "time"),
    ("the contract I moved on Monday", "monday", "time"),
    ("homework in November", "homework", "time"),
    ("calculator this month", "calc", "time"),
]

_DEV = r"""
boat | 2026-05-17 | 10:00 | move the boat registration to Harbour | Now at Documents\Harbour\Boat registration.pdf | Downloads\Boat registration.pdf → Documents\Harbour\Boat registration.pdf
 | 2026-05-17 | 10:10 | read the harbour rules | Harbour rules.pdf | Documents\Harbour\Harbour rules.pdf
mooring | 2026-05-18 | 09:00 | how much is the mooring fee | From Harbour contract.pdf | Documents\Harbour\Harbour contract.pdf
choir | 2026-10-04 | 19:00 | make a spreadsheet called choir members with name and voice | Saved Documents\Choir\choir members.xlsx | Documents\Choir\choir members.xlsx
 | 2026-10-05 | 19:00 | find the sheet music for Ave Verum | Found 2 files | Documents\Choir
concert | 2026-10-06 | 19:00 | rename the poster to Winter concert poster | Now at Documents\Choir\Winter concert poster.pptx | Documents\Choir\poster_v7.pptx → Documents\Choir\Winter concert poster.pptx
kitchen | 2026-03-08 | 14:00 | what does the kitchen fitter want for the worktop | From Quote Holm Joinery.pdf | Documents\Kitchen\Quote Holm Joinery.pdf
 | 2026-03-08 | 14:20 | what does the plumber want for the sink | From Quote Aqua Plumbing.pdf | Documents\Kitchen\Quote Aqua Plumbing.pdf
 | 2026-03-09 | 14:20 | what does the electrician want for the oven | From Quote Bright Electric.pdf | Documents\Kitchen\Quote Bright Electric.pdf
tiles | 2026-03-15 | 11:00 | search the web for green wall tiles | The results are in SOVA's browser | 
camping | 2026-07-21 | 20:00 | put the camping pictures in a folder called Alps 2026 | Done: 64 changes made and checked | Pictures\P100.jpg → Pictures\Alps 2026\P100.jpg; and 63 more
 | 2026-07-01 | 20:00 | search the web for light tents for two people | The results are in SOVA's browser | 
packing | 2026-07-02 | 20:00 | read the packing list | Packing list.docx | Documents\Trips\Packing list.docx
guitar | 2026-04-09 | 21:00 | open GuitarPro | Opened GuitarPro | GuitarPro
 | 2026-04-10 | 21:00 | open Excel | Opened Excel | Excel
 | 2026-04-11 | 21:00 | open Teams | Opened Teams | Teams
solar | 2026-06-01 | 08:00 | when is the solar panel warranty over | From Solar warranty.pdf | Documents\House\Solar warranty.pdf
 | 2026-06-01 | 08:05 | when is the boiler warranty over | From Boiler warranty.pdf | Documents\House\Boiler warranty.pdf
novel | 2026-08-08 | 23:00 | rename the novel draft to The Quiet Tide | Now at Documents\Writing\The Quiet Tide.docx | Documents\Writing\novel_draft9.docx → Documents\Writing\The Quiet Tide.docx
 | 2026-08-09 | 23:00 | find short stories | Found 12 files | Documents\Writing
football | 2026-09-12 | 09:00 | what time is the football training | From Training plan.xlsx | Documents\Club\Training plan.xlsx
 | 2026-09-12 | 09:05 | what time is the swimming lesson | From Swimming lessons.pdf | Documents\Club\Swimming lessons.pdf
passport | 2026-11-11 | 12:00 | find the birth certificate | Found 1 file | Documents
loan | 2026-01-20 | 12:00 | move the loan papers to Bank | Now at Documents\Bank\Loan papers.pdf | Downloads\Loan papers.pdf → Documents\Bank\Loan papers.pdf
 | 2026-01-20 | 12:10 | what is the interest rate in the loan papers | From Loan papers.pdf | Documents\Bank\Loan papers.pdf
notepad | 2026-12-17 | 08:00 |  | Done in Notepad: 1 thing | Notepad
hotel | 2026-12-18 | 08:00 |  | Filled in 4 boxes. SOVA has not sent it | hotel-seeblick.example
trains | 2026-12-19 | 08:00 | search the web for night trains to Vienna | The results are in SOVA's browser | 
gym | 2026-12-24 | 07:00 | read the gym contract | Gym contract.pdf | Documents\Club\Gym contract.pdf
 | 2026-12-23 | 07:00 | read the bike manual | Bike manual.pdf | Documents\Bike manual.pdf
tuesday | 2026-12-22 | 07:00 | rename the slides to Quarterly review | Now at Documents\Work\Quarterly review.pptx | Documents\Work\slides.pptx → Documents\Work\Quarterly review.pptx
 | 2026-12-21 | 07:00 | rename the notes to Quarterly notes | Now at Documents\Work\Quarterly notes.docx | Documents\Work\notes.docx → Documents\Work\Quarterly notes.docx
print | 2026-12-10 | 07:00 | print the tickets for the museum | SOVA cannot do that yet | 
honey | 2026-02-14 | 07:00 | find the honey cake recipe | Found 1 file | Documents\Baking
 | 2026-02-15 | 07:00 | find the carrot cake recipe | Found 1 file | Documents\Baking
"""
_DEV_EVERY_MONTH = r"""
{electricity} | 2026-{m:02}-06 | 18:0{k} | rename the water bill to Water {month} | Now at Documents\House\Water {month} 2026.pdf | Downloads\w_{n}.pdf → Documents\House\Water {month} 2026.pdf
{phone} | 2026-{m:02}-10 | 08:1{k} | how much is the internet bill for {month} | From Internet {month} 2026.pdf | Documents\House\Internet {month} 2026.pdf
{invoices} | 2026-{m:02}-26 | 17:0{k} | find all expense reports from {month} and sort them by person | Done: {n} changes made and checked | Documents\Expenses\e{n}.pdf → Documents\Expenses\Ada\e{n}.pdf
 | 2026-{m:02}-16 | 07:4{k} | open Firefox | Opened Firefox | Firefox
{payslip} | 2026-{m:02}-20 | 21:2{k} | read the newsletter from {month} | Newsletter {month}.pdf | Documents\Club\Newsletter {month}.pdf
"""
DEV_ENTRIES = _read(_DEV) + _monthly(_DEV_EVERY_MONTH)
DEV_QUERIES = [
    ("boat registration", "boat", "same words"), ("choir members", "choir", "same words"), ("water bill May", "electricity May", "same words"), ("green tiles", "tiles", "same words"), ("newsletter from March", "payslip March", "same words"),
    ("novel_draft9", "novel", "file name"), ("poster_v7.pptx", "concert", "file name"), ("Solar warranty.pdf", "solar", "file name"),
    ("when did I open GuitarPro?", "guitar", "question"), ("how much did the kitchen fitter want", "kitchen", "question"), ("where are the camping photos", "camping", "question"), ("what was the mooring fee", "mooring", "question"), ("where did I move the papers for the loan", "loan", "question"),
    ("registering boats", "boat", "other form"), ("sorting expenses report for October by persons", "invoices October", "other form"), ("list for packing", "packing", "other form"), ("honey cakes", "honey", "other form"),
    ("price of the new worktop", "kitchen", "other words"), ("soccer training time", "football", "other words"), ("hotel reservation", "hotel", "other words"), ("museum tickets printing", "print", "other words"),
    ("intrnet bill for Septmber", "phone September", "misspelt"), ("birth certifcate", "passport", "misspelt"), ("vienna trians", "trains", "misspelt"), ("quarterly reveiw", "tuesday", "misspelt"),
    ("what did I read yesterday", "gym", "time"), ("the slides I renamed on Tuesday", "tuesday", "time"), ("harbour in May fee", "mooring", "time"), ("notepad last week", "notepad", "time"), ("water bill in July", "electricity July", "time"),
]

for _e, _q in ((ENTRIES, QUERIES), (DEV_ENTRIES, DEV_QUERIES)):
    _tags = [t for t, *_ in _e if t]
    assert len(_q) == 30 and len(set(_tags)) == len(_tags) and all(t in _tags for _, t, _ in _q) and all(len(e) == 6 for e in _e)
