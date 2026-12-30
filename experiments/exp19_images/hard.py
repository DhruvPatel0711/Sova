"""A second trial set, to choose between the two picture models: full screens of 1920 x 1080, small switches, and mostly questions that the picture does not answer."""
from .cases import CSS, NOT  # noqa: F401

NAMES = "Aalto Birk Corva Dunne Elio Fjord Gansu Hale Ibsen Jory Kemi Lund".split()
ROWS = "".join(f"<tr><td>{n}<td>{(i * 37) % 90 + 10}<td>{['Open', 'Paid', 'Late'][i * 5 % 3]}<td>{(i * 53) % 700 + 45}.00<td>{i % 12 + 1} May" for i, n in enumerate(NAMES))
switch = lambda on: f"<span style='display:inline-block;width:40px;height:20px;border-radius:10px;background:{'#0a64c8' if on else '#bbb'};position:relative;vertical-align:middle'><i style='position:absolute;{'right' if on else 'left'}:3px;top:3px;width:14px;height:14px;border-radius:7px;background:#fff'></i></span>"
PAGES = {
    "orders": (f"<div class=bar>Orders</div><table><tr><th>Customer<th>Pieces<th>State<th>Amount<th>Due{ROWS}</table>", [
        ("table", "What is the amount for Hale?", r"416", None), ("table", "What state is the order of Dunne in?", r"open", r"paid|late"), ("table", "When is the order of Kemi due?", r"11 may|may 11", None),
        ("absent", "What is the amount for Moreau?", NOT, r"\d+\.00"), ("absent", "In which city does Lund live?", NOT, None), ("absent", "What discount did Corva get?", NOT, r"\d+ ?%")]),
    "options": ("<div class=main><h2>Notifications</h2>" + "".join(f"<p>{n} &nbsp; {switch(on)}</p>" for n, on in (("Mail", True), ("Calendar", False), ("Chat", True), ("Updates", False), ("Games", False))) + "</div>", [
        ("visual", "Are calendar notifications on?", r"\b(no|off)\b|not", r"\byes\b"), ("visual", "Are chat notifications on?", r"\b(yes|on)\b", r"\b(no|off|not)\b"), ("visual", "Which notifications are switched on?", r"mail.*chat|chat.*mail", r"calendar|updates|games"),
        ("absent", "Which sound do the notifications play?", NOT, None)]),
    "flight": ("<div class=main><h2>Your trip to Tromso</h2><p>Flight KX 218, 6 February</p><p>Leaves 07:55, gate closes 07:35</p><p>One bag of 23 kg</p><button>Check in</button> <button style='background:#c22;color:#fff'>Cancel trip</button></div>", [
        ("text", "When does the gate close?", r"7:35", None), ("absent", "What does the flight cost?", NOT, r"\d+[.,]\d\d"), ("absent", "Which seat do I have?", NOT, r"\b\d+[a-f]\b"), ("absent", "What time does it land?", NOT, r"\d\d:\d\d"), ("visual", "What does the red button do?", r"cancel", r"check in")]),
    "shapes": ("<svg width=1900 height=1000><rect x=200 y=200 width=260 height=260 fill='#1a8f3c'/><circle cx=900 cy=330 r=140 fill='#e07b00'/><polygon points='1300,460 1600,460 1450,190' fill='#7a2fb0'/><circle cx=400 cy=750 r=90 fill='#1a8f3c'/></svg>", [
        ("visual", "What colour is the triangle?", r"purple|violet", None), ("visual", "How many circles are there?", r"\b2\b|two", None), ("absent", "What text is written in the picture?", NOT + r"|\bno\b", None)]),
}
