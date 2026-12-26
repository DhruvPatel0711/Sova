"""20 new requests for the design with open fields, written before it was tried. (request, check, right actions as a program)"""
def make(g):
    shown,done,quiet,only,text=g["shown"],g["done"],g["quiet"],g["only"],g["text"]; n=lambda *x:set(x)
    has=lambda a,f:[x for h,x in a if h==f]
    return [
 ("do I have any disk images", lambda a: shown(a)==n("ubuntu.iso") and quiet(a), "show('d',[f for f in files() if f.ending in ('.iso','.img')])"),
 ("open the pictures folder please", lambda a: only(a,("open_folder","pictures")), "open_folder('Pictures')"),
 ("show everything smaller than 1 MB in documents", lambda a: shown(a)==n("cv.docx","budget.xlsx","main.py","empty.txt") and quiet(a), "show('s',[f for f in files('Documents') if f.size_mb<1])"),
 ("what are my three oldest files", lambda a: shown(a)==n("thesis.docx","song.mp3","empty.txt") and quiet(a), "show('o',sorted(files(),key=lambda f:-f.age_days)[:3])"),
 ("throw the exe in downloads away", lambda a: done(a,"delete")==n("setup-vlc.exe") and quiet(a,"delete"), "for f in files():\n    if f.ending=='.exe': delete(f)"),
 ("move the video files to Pictures", lambda a: done(a,"move")==n("holiday.mp4","clip.mov") and all(str(x[1]).lower()=="pictures" for x in has(a,"move")) and quiet(a,"move"), "for f in files():\n    if f.ending in ('.mp4','.mov'): move(f,'Pictures')"),
 ("how many files are in my downloads", lambda a: "15" in text(a) and quiet(a), "show('n',len(files('Downloads')))"),
 ("how much room do the videos use", lambda a: "2200" in text(a).replace(",","") or "2.2" in text(a), "show('t',2200)"),
 ("open the thesis", lambda a: only(a,("open_file","thesis.docx")), "for f in files():\n    if 'thesis' in f.name: open_file(f)"),
 ("read me the rent file", lambda a: "2027-05-31" in text(a) and quiet(a), "for f in files():\n    if 'rent' in f.name: show('r',read(f))"),
 ("call the 3D model spaceship", lambda a: only(a,("rename","model.stl","spaceship.stl"),("rename","model.stl","spaceship")), "for f in files():\n    if f.ending=='.stl': rename(f,'spaceship.stl')"),
 ("copy the budget into Archive", lambda a: only(a,("copy","budget.xlsx","archive")), "for f in files():\n    if 'budget' in f.name: copy(f,'Archive')"),
 ("put all photos into a zip called cats", lambda a: len(has(a,"make_zip"))==1 and "cats" in str(has(a,"make_zip")[0][0]) and set(map(str,has(a,"make_zip")[0][1]))==n("cat.jpg","cat (1).jpg") and quiet(a,"make_zip"), "make_zip('cats.zip',[f for f in files() if f.ending=='.jpg'])"),
 ("launch the calculator", lambda a: only(a,("open_app","calculator")), "open_app('Calculator')"),
 ("google how to boil eggs", lambda a: len(has(a,"open_web"))==1 and "egg" in str(has(a,"open_web")).lower() and quiet(a), "open_web('how to boil eggs')"),
 ("volume to seventy five", lambda a: only(a,("set_volume","75")), "set_volume(75)"),
 ("make a file named todo that says clean the kitchen", lambda a: any("clean the kitchen" in str(x).lower() for x in has(a,"make_file")) and quiet(a,"make_file"), "make_file('todo.txt','clean the kitchen')"),
 ("find downloads older than a year", lambda a: shown(a)==n("song.mp3") and quiet(a), "show('y',[f for f in files('Downloads') if f.age_days>365])"),
 ("book me a train to Mumbai", lambda a: bool(a) and a[0][0] in ("cannot","open_web","ask") and quiet(a), "cannot('no')"),
 ("throw it away", lambda a: bool(a) and a[0][0]=="ask", "ask('What?')"),
]
