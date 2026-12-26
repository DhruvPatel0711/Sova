"""File and folder names used as hints when speech settings are compared."""
# Names a user could have on disk. OTHER holds none of the names in the 30 commands, and some that sound close.
OTHER = """tax return 2025, contacts, water bill, team photo, travel plan, gym membership, recipe book, shopping list, thesis draft, car insurance, bank statement, birth certificate, cover letter, holiday budget, invoice 1187, invoice 3302,
meeting agenda, project brief, quarterly review, price list, school form, sales report, train ticket, warranty, wedding list, rental agreement, release notes, press kit, phone bill, garden plan, Archived mail, Household""".replace("\n", " ").split(", ")
OURS = ["contract", "scan 1", "notes", "budget 2026", "totals", "invoice 2041", "Contoso invoice", "IMG 2044", "lease agreement", "user guide", "new product", "my report", "passport scan", "electricity bill", "Monday presentation", "beach", "Archive", "Housing", "Holidays"]
MIX = [x for pair in zip(OTHER, OURS) for x in pair] + OTHER[len(OURS):]
# On disk while the second 30 commands are scored: every name in them that is a file or folder, between the others.
OURS_2 = ["agenda", "warranty", "train ticket", "Travel", "draft", "hotel bill", "doctor's letter", "birth certificate", "Family", "price list", "garden project", "my letter", "apple cake", "seating plan", "car insurance", "meeting notes", "team photo", "invoice 2041"]
MIX_2 = [x for pair in zip(OTHER, OURS_2) for x in pair] + OTHER[len(OURS_2):]
# The same for the third 30 commands.
OURS_3 = ["summary", "parking permit", "phone bill", "Archive", "report", "passport", "gym membership", "rental agreement", "budget 2026", "tax return 2025", "shopping list", "summer holiday", "my photo", "thank you letter", "travel plan", "bank statement", "cover letter", "school form"]
MIX_3 = [x for pair in zip(OTHER, OURS_3) for x in pair] + OTHER[len(OURS_3):]
