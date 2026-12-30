// The demo of SOVA's own cursor, for the cursor page and the main showcase. Nothing here is connected to SOVA.
import { useEffect, useRef, useState } from "react"
import { Companion } from "@/sova/companion"
import { type Guide } from "@/sova/cursors"
import { Sova } from "@/sova/sova"

const wait = (ms: number) => new Promise((r) => setTimeout(r, ms))
const guideAt = (x: number, y: number): Guide => ({ pointer: { x, y }, goal: null, working: false, done: 0, press: 0 })
const inside = (el: Element, box: Element, scale = 1) => { const a = box.getBoundingClientRect(), b = el.getBoundingClientRect(); return { x: (b.left - a.left) / scale, y: (b.top - a.top) / scale, w: b.width / scale, h: b.height / scale } }

/** SOVA's own cursor at its real size, in a pretend app. */
export function Stage() {
  const box = useRef<HTMLDivElement>(null), run = useRef(0), guide = useRef(guideAt(60, 260))
  const [busy, setBusy] = useState(false), [values, setValues] = useState(["", ""]), [line, setLine] = useState("Move your mouse in here"), [pressed, setPressed] = useState(false)
  useEffect(() => () => { run.current++ }, [])
  const fly = (name: string) => new Promise<void>((land) => { guide.current.onLand = land; guide.current.button = name === "Check times"; guide.current.goal = inside(box.current!.querySelector(`[data-goal="${name}"]`)!, box.current!) })
  const rest = () => { guide.current.goal = null; guide.current.working = false; setPressed(false) }
  const work = async () => {
    const id = ++run.current, gone = () => id !== run.current, g = guide.current
    setBusy(true); setValues(["", ""]); g.done = 0; g.working = true; setLine("Thinking"); await wait(4200); if (gone()) return
    for (const [i, name, text] of [[0, "Name", "Ada Lovelace"], [1, "Guests", "4"]] as const) {
      setLine(`Typing in ${name}`); await fly(name); if (gone()) return
      g.press++; await wait(250)
      for (let n = 1; n <= text.length; n++) { await wait(55); if (gone()) return; setValues((v) => v.map((x, j) => (j === i ? text.slice(0, n) : x))) }
      g.done = (i + 1) / 3; await wait(350); if (gone()) return
    }
    setLine("Pressing Check times"); await fly("Check times"); if (gone()) return
    await wait(250); g.press++; g.done = 1; setPressed(true); await wait(500); if (gone()) return
    rest(); setLine("Done: 3 things done and checked"); await wait(2500); if (gone()) return
    g.done = 0; setBusy(false)
  }
  const stop = () => { run.current++; rest(); guide.current.done = 0; setBusy(false); setLine("Stopped") }
  return (
    <div ref={box} className="wall relative overflow-hidden rounded-xl p-4" style={{ height: 430 }} onPointerMove={(e) => { const r = e.currentTarget.getBoundingClientRect(); guide.current.pointer = { x: e.clientX - r.left, y: e.clientY - r.top } }}>
      <div className="flex justify-center"><Sova mark={busy ? "thinking" : "idle"} line={line} onStop={busy ? stop : undefined} /></div>
      <div className="bg-card text-card-foreground mx-auto mt-6 grid max-w-[460px] gap-3 rounded-xl border p-5">
        <b>Book a table (a pretend app)</b>
        {["Name", "Guests"].map((n, i) => <label key={n} className="grid gap-1">{n}<input data-goal={n} className="rounded-lg border px-3 py-2" style={{ fontSize: 16 }} value={values[i]} onChange={(e) => setValues(values.map((x, j) => (j === i ? e.target.value : x)))} /></label>)}
        <button data-goal="Check times" className="ctl justify-self-start" style={pressed ? { transform: "scale(0.95)" } : undefined}>Check times</button>
      </div>
      <button className="ctl absolute bottom-4 left-4" style={{ background: "var(--foreground)", color: "var(--background)" }} onClick={() => (busy ? stop() : void work())}>{busy ? "Stop" : "Let SOVA work"}</button>
      <Companion guide={guide} />
    </div>
  )
}
