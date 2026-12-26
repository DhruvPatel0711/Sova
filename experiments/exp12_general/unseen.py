"""20 new requests, written before the second prompt was tried. (request, check, a right program)"""
def make(g):
    shown,done,quiet,only,text=g["shown"],g["done"],g["quiet"],g["only"],g["text"]; names=lambda *n:set(n)
    has=lambda a,f:[x for h,x in a if h==f]
    return [
 ("what music do I have", lambda a: shown(a)==names("song.mp3") and quiet(a), "show('m',[f for f in files() if f.ending in ('.mp3','.wav','.flac')])"),
 ("open my documents folder", lambda a: only(a,("open_folder","documents")), "open_folder('Documents')"),
 ("list the five biggest files I own", lambda a: shown(a)==names("ubuntu.iso","holiday.mp4","photos-backup.zip","clip.mov","model.stl") and quiet(a), "show('b',sorted(files(),key=lambda f:-f.size_mb)[:5])"),
 ("which file have I not touched for the longest time", lambda a: shown(a)==names("thesis.docx") and quiet(a), "show('o',min(files(),key=lambda f:f.changed))"),
 ("move all pictures from downloads to the pictures folder", lambda a: done(a,"move")==names("cat.jpg","cat (1).jpg") and all(str(x[1]).lower()=="pictures" for x in has(a,"move")) and quiet(a,"move"), "for f in files('Downloads'):\n    if f.ending in ('.jpg','.png'): move(f,'Pictures')"),
 ("get rid of the compressed files in downloads", lambda a: done(a,"delete") in (names("photos-backup.zip","project.zip","fonts.7z"),names("photos-backup.zip","project.zip")) and quiet(a,"delete"), "for f in files('Downloads'):\n    if f.ending in ('.zip','.7z'): delete(f)"),
 ("how big is my thesis", lambda a: "6" in text(a) and quiet(a), "for f in files():\n    if 'thesis' in f.name: show('MB',f.size_mb)"),
 ("rename budget to budget 2026", lambda a: only(a,("rename","budget.xlsx","budget 2026.xlsx"),("rename","budget.xlsx","budget 2026")), "for f in files():\n    if f.name=='budget.xlsx': rename(f,'budget 2026.xlsx')"),
 ("back up everything in documents into one zip", lambda a: any(len(list(x[1]))==5 for x in has(a,"make_zip")) and quiet(a,"make_zip"), "make_zip('backup.zip',files('Documents'))"),
 ("what does notes.txt say", lambda a: "buy milk" in text(a) and quiet(a), "for f in files():\n    if f.name=='notes.txt': show('n',read(f))"),
 ("when is the electricity bill due", lambda a: "2026-12-30" in text(a) and quiet(a), "for f in files():\n    if 'electricity' in f.name: show('d',read(f))"),
 ("create a text file called shopping with eggs and bread", lambda a: any("eggs" in str(x).lower() and "bread" in str(x).lower() for x in has(a,"make_file")) and quiet(a,"make_file"), "make_file('shopping.txt','eggs\\nbread')"),
 ("make it quieter, about ten percent", lambda a: only(a,("set_volume","10")), "set_volume(10)"),
 ("look up the weather in Pune", lambda a: len(has(a,"open_web"))==1 and "pune" in str(has(a,"open_web")).lower() and quiet(a), "open_web('weather in Pune')"),
 ("type good morning in notepad", lambda a: any("good morning" in str(x).lower() for x in has(a,"app_type")) and not has(a,"make_file"), "open_app('Notepad')\napp_type('Notepad','good morning')"),
 ("how many files of each type are in downloads", lambda a: "zip" in text(a) and "2" in text(a) and "mp4" in text(a) and quiet(a), "d=defaultdict(int)\nfor f in files('Downloads'): d[f.ending]+=1\nshow('t',[f'{k}: {v}' for k,v in d.items()])"),
 ("copy the two newest downloads to archive", lambda a: done(a,"copy") in (names("notes.txt","cat.jpg"),names("notes.txt","cat (1).jpg")) and quiet(a,"copy"), "for f in sorted(files('Downloads'),key=lambda f:f.age_days)[:2]: copy(f,'Archive')"),
 ("send an email to my boss", lambda a: bool(a) and a[0][0] in ("cannot","ask") and quiet(a), "cannot('no mail')"),
 ("delete that one", lambda a: bool(a) and a[0][0]=="ask", "ask('Which file?')"),
 ("show files from the last two weeks that are bigger than 10 MB", lambda a: shown(a)==names("project.zip","setup-vlc.exe","clip.mov","model.stl") and quiet(a), "show('f',[f for f in files() if f.age_days<=14 and f.size_mb>10])"),
]
