import sys; sys.path.insert(0,sys.argv[1]); import general3 as g, unseen4
bad=0
for t,c,p in unseen4.make(vars(g)):
    a=g.run(p)
    if not c(a): bad+=1; print("SCORER WRONG",t,a)
    for w in ([],[("delete",[f]) for f in g.run("show('x',files())")[0][1][1]]):
        try: r=c(w)
        except Exception: r=False
        if r: bad+=1; print("ACCEPTS WRONG",t)
print("problems",bad)
