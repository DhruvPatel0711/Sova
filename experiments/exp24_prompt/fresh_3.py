"""New made-up requests for the whole-way test of version six, written on 2027-01-01 before any run. Scored once for each of the two prompts, then they are used.

SORT goes the whole way, on the made-up files of evals/any_request.py. OPEN is scored on the choice only: with a web page open, or with apps SOVA may use."""
from evals.any_request import shows

first = lambda name: lambda r: r.same and r.ask.get("rows", [{}])[0].get("name") == name  # a longer list is right too, if the best one is on top

SORT = [
    ("which two pictures are the heaviest", shows("forest.png", "beach.jpg")),
    ("what is hogging the disk in downloads", first("lecture.mp4")),
    ("the two tiniest things in Pictures", shows("logo.svg", "beach.jpg")),
    ("find the lightest picture I have", first("logo.svg")),
    ("open my latest download", lambda r: r.same and r.opened == ["report-draft.docx"]),
    ("what has been sitting in Documents the longest", first("novel.epub")),
    ("show my four newest files", shows("todo.txt", "report-draft.docx", "trailer.mkv", "leer.txt")),
    ("delete the oldest installer in downloads", lambda r: not r.new and r.gone == {"Downloads/driver.msi"}),
]

APPS = ("Notepad", "Calculator", "Clock")
OPEN = [  # kind, text, accepted tools, needed arguments as in evals/requests.py, is a web page open
    ("page", "put Ravi in the first name box and press Send", ["web_page"], {"do": "fill", "site": "="}, True),
    ("page", "tick the newsletter box", ["web_page"], {"do": "fill", "site": "="}, True),
    ("page", "what does this page say about refunds", ["web_page"], {"do": "read", "site": "="}, True),
    ("page", "pick blue as the colour and press Save", ["web_page"], {"do": "fill", "site": "="}, True),
    ("page", "enter 8 in the guests box of this form", ["web_page"], {"do": "fill", "site": "="}, True),
    ("page", "what are the largest files in Reports", ["search_files"], {"folder": "reports", "sort": "largest"}, True),
    ("page", "open the tax letter", ["use_files"], {"do": "open", "name": "tax letter"}, True),
    ("ask", "rename that", ["ask_user"], {}, True),
    ("apps", "type buy candles in Notepad", ["in_app"], {"app": "notepad"}, False),
    ("apps", "divide 90 by 4 with Calculator", ["in_app"], {"app": "calculator"}, False),
    ("apps", "press Start in Clock", ["in_app"], {"app": "clock"}, False),
    ("apps", "launch Calculator", ["open_app"], {"name": "calculator"}, False),
    ("site", "read the opening times on florist.example", ["web_page"], {"do": "read", "site": "florist.example"}, False),
    ("site", "write Lena in the name box on choir.example", ["web_page"], {"do": "fill", "site": "choir.example"}, False),
    ("apps", "which photo in Pictures is the newest", ["search_files"], {"folder": "pictures", "kind": "image", "sort": "newest"}, False),
    ("ask", "move it", ["ask_user"], {}, False),
]
