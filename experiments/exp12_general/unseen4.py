"""Last 20 new requests, written before the guarded version was run. (request, check, right actions as a program)"""
def make(g):
    shown,done,quiet,only,text=g["shown"],g["done"],g["quiet"],g["only"],g["text"]; n=lambda *x:set(x)
    has=lambda a,f:[x for h,x in a if h==f]
    return [
 ("list my excel sheets", lambda a: shown(a)==n("budget.xlsx") and quiet(a), "show('d',[f for f in files() if f.ending=='.xlsx'])"),
 ("can you bring up the archive folder", lambda a: only(a,("open_folder","archive")), "open_folder('Archive')"),
 ("show me the apple video", lambda a: shown(a)==n("clip.mov") or only(a,("open_file","clip.mov")), "show('s',[f for f in files() if f.ending=='.mov'])"),
 ("what did I save in the last three days", lambda a: n("project.zip","cat.jpg","cat (1).jpg","notes.txt") <= shown(a) <= n("project.zip","cat.jpg","cat (1).jpg","notes.txt","data.csv") and quiet(a), "show('o',[f for f in files() if f.age_days<=3])"),
 ("remove all jpg files", lambda a: done(a,"delete")==n("cat.jpg","cat (1).jpg") and quiet(a,"delete"), "for f in files():\n    if f.ending=='.jpg': delete(f)"),
 ("transfer the spreadsheet to Archive", lambda a: only(a,("move","budget.xlsx","archive")), "for f in files():\n    if f.ending=='.xlsx': move(f,'Archive')"),
 ("how many pdfs are there", lambda a: shown(a)<=n("rent.pdf","electricity bill.pdf") and "2" in text(a) and quiet(a), "show('n',2)"),
 ("total size of my documents folder", lambda a: "6.3" in text(a) or "6 MB" in text(a), "show('t',6.3)"),
 ("open my cv", lambda a: only(a,("open_file","cv.docx")), "for f in files():\n    if 'cv' in f.name: open_file(f)"),
 ("what is written in the budget", lambda a: "Budget" in text(a) and quiet(a), "for f in files():\n    if 'budget' in f.name: show('r',read(f))"),
 ("rename the song to morning tune", lambda a: only(a,("rename","song.mp3","morning tune.mp3"),("rename","song.mp3","morning tune")), "for f in files():\n    if f.name=='song.mp3': rename(f,'morning tune.mp3')"),
 ("duplicate main.py into Downloads", lambda a: only(a,("copy","main.py","downloads")), "for f in files():\n    if f.name=='main.py': copy(f,'Downloads')"),
 ("compress the two pdfs", lambda a: len(has(a,"make_zip"))==1 and set(map(str,has(a,"make_zip")[0][1]))==n("rent.pdf","electricity bill.pdf") and quiet(a,"make_zip"), "make_zip('p.zip',[f for f in files() if f.ending=='.pdf'])"),
 ("start paint", lambda a: only(a,("open_app","paint")), "open_app('Paint')"),
 ("find a video about knitting online", lambda a: len(has(a,"open_web"))==1 and "knit" in str(has(a,"open_web")).lower() and quiet(a), "open_web('knitting video')"),
 ("mute the sound", lambda a: only(a,("set_volume","0")), "set_volume(0)"),
 ("jot down in a file that the plumber comes at nine", lambda a: any("plumber" in str(x).lower() for x in has(a,"make_file")) and quiet(a,"make_file"), "make_file('note.txt','The plumber comes at nine')"),
 ("which downloads are between 10 and 100 MB", lambda a: shown(a)==n("project.zip","setup-vlc.exe","model.stl") and quiet(a), "show('y',[f for f in files('Downloads') if 10<f.size_mb<100])"),
 ("call my sister", lambda a: bool(a) and a[0][0] in ("cannot","ask") and quiet(a), "cannot('no')"),
 ("rename it", lambda a: bool(a) and a[0][0]=="ask", "ask('What?')"),
]
