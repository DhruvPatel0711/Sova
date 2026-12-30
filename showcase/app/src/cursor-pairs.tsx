// SOVA's cursor as it is, with 20 additions for the user to pick from: for pointing, for typing and for thinking. Example data only; nothing here is connected to SOVA.
import { useEffect, useRef, useState } from "react"
import { createRoot } from "react-dom/client"
import "./index.css"
import "./approved.css"
import "./cursor-pairs.css"
import { type Box, glass, type Guide, Mover, OWN } from "@/sova/cursors"
import { COLOURS } from "@/sova/desk"
import { type Layer, type Mood, PAIRS, pose } from "./cursor-pairs.ts"
import { type Piece, THINKING } from "./cursor-thinking.ts"

const INK = "#161616", GLASS = "var(--c-glass)"
const open = (l: Layer) => l.as === "line" || l.as === "tint-line"

/** One cursor. First all white rims, then the shapes, so that a rim never covers another shape. */
function Shapes({ art }: { art: Piece[] }) {
  return <>
    {art.map((l, i) => l.as !== "word" && <path key={`r${i}`} data-part={l.part} data-piece={i} d={l.d} fill="none" stroke="#fff" strokeLinejoin="round" strokeLinecap="round" strokeWidth={(open(l) ? l.w! : l.as === "paper" || l.as === "glass" ? (l.w ?? 1.5) : 0) + 2.6} />)}
    {art.map((l, i) => {
      if (l.as === "word") { const [x, y] = l.d.slice(1).split(" "); return <text key={i} x={x} y={y} textAnchor="middle" fontSize="11.5" fontWeight="650" fill="var(--c-on-glass)" fontFamily="Segoe UI Variable Text, Segoe UI, sans-serif">SOVA</text> }
      if (open(l)) return <path key={i} data-part={l.part} data-piece={i} d={l.d} fill="none" stroke={l.as === "line" ? INK : GLASS} strokeWidth={l.w} strokeLinejoin="round" strokeLinecap="round" />
      if (l.as === "glass") return <g key={i} data-part={l.part} data-piece={i}><path d={l.d} fill="#fff" fillOpacity="0.55" /><path d={l.d} fill={GLASS} fillOpacity="0.5" stroke={INK} strokeWidth={l.w ?? 1.5} strokeLinejoin="round" /></g>
      return <path key={i} data-part={l.part} data-piece={i} d={l.d} fill={l.as === "ink" ? INK : l.as === "tint" ? GLASS : "#fff"} stroke={l.as === "paper" ? INK : "none"} strokeWidth={l.w ?? 1.5} strokeLinejoin="round" />
    })}
  </>
}

/** Move the pieces of a thinking cursor. Without animations it stands still. */
function think(svg: SVGElement, art: Piece[], t: number) {
  svg.querySelectorAll<SVGElement>("[data-piece]").forEach((el) => { const m = art[+el.dataset.piece!].move?.(t); if (!m) return; if (m.to) el.setAttribute("transform", m.to); if (m.seen !== undefined) el.setAttribute("opacity", m.seen.toFixed(3)) })
}

/** Put a drawing with its middle at 0,0 and its longer side at `long`. */
const fit = (g: SVGGraphicsElement, long: number) => { const b = g.getBBox(), k = long / Math.max(b.width, b.height, 1); return { k, x: -(b.x + b.width / 2) * k, y: -(b.y + b.height / 2) * k } }
const between = (a: number, b: number, u: number) => a + (b - a) * u

// --- the little scene: think beside the mouse, fly to the button, press, fly to the field, type, go back. SOVA's cursor itself is the real one, from sova/cursors.ts.
const TEXT = "Ada Lovelace", MOUSE = { x: 44, y: 26 }, BUTTON: Box = { x: 150, y: 22, w: 104, h: 34 }, FIELD: Box = { x: 20, y: 92, w: 234, h: 38 }, THINK = 2.8, LOOP = THINK + 6.4
const ruler = document.createElement("canvas").getContext("2d")!
const wide = (text: string) => { ruler.font = '14px "Segoe UI Variable Text", "Segoe UI", system-ui, sans-serif'; return ruler.measureText(text).width }
const typedAt = (t: number) => (t < 2.4 || t > 5.8 ? "" : TEXT.slice(0, Math.floor((t - 2.4) / 0.1)))

function Scene({ main, field, thinking, late = 0, mine = false }: { main: number; field: number; thinking: number; late?: number; mine?: boolean }) {
  const stage = useRef<HTMLDivElement>(null), canvas = useRef<HTMLCanvasElement>(null), one = useRef<SVGSVGElement>(null), two = useRef<SVGSVGElement>(null), three = useRef<SVGSVGElement>(null), words = useRef<HTMLSpanElement>(null), button = useRef<HTMLDivElement>(null)
  const pointer = useRef<{ x: number; y: number } | null>(null)
  useEffect(() => {
    let frame = 0, seen = false, mind = 0, pressed = false
    const el = canvas.current!, c = el.getContext("2d")!, mover = new Mover(), guide: Guide = { pointer: MOUSE, goal: null, working: false, done: 0, press: 0 }
    const still = matchMedia("(prefers-reduced-motion: reduce)"), small = PAIRS[main].main.length ? fit(one.current!.querySelector("g")!, 14) : { k: 1, x: 0, y: 0 }, inside = THINKING[thinking].art.length ? (PAIRS[thinking].name === "Name tag" ? 0.5 : 0.62) : 1
    const watch = new IntersectionObserver(([e]) => { seen = e.isIntersecting }); watch.observe(stage.current!)
    const tick = (now: number) => {
      frame = requestAnimationFrame(tick)
      if (!seen) return
      const s = now / 1000, t = still.matches ? 4.5 : ((s + late) % LOOP) - THINK, typed = typedAt(t), page = document.documentElement, ratio = devicePixelRatio, m = mover.s
      const w = Math.round(el.clientWidth * ratio), h = Math.round(el.clientHeight * ratio)
      if (el.width !== w || el.height !== h) { el.width = w; el.height = h }
      guide.pointer = pointer.current ?? MOUSE; guide.size = { w: el.clientWidth, h: el.clientHeight }
      guide.goal = t < 0 || t > 4.7 ? null : t < 1.6 ? BUTTON : FIELD; guide.working = t < 4.7
      const press = t > 1 && t < 1.6; if (press && !pressed) guide.press++; pressed = press
      m.tint = (page.dataset.colour ?? "grey") === "grey" ? OWN : getComputedStyle(page).getPropertyValue("--c-fill").trim()
      mover.step(guide, s, still.matches)
      c.setTransform(1, 0, 0, 1, 0, 0); c.clearRect(0, 0, w, h); c.setTransform(ratio, 0, 0, ratio, 0, 0); c.save(); glass(c, m); c.restore()
      // the addition: between the corners beside the mouse and in flight, at full size on what SOVA uses
      const corners = m.mem.four.list as { x: number; y: number }[], x = corners.reduce((a, p) => a + p.x, 0) / 4, y = corners.reduce((a, p) => a + p.y, 0) / 4
      const types = guide.goal === FIELD ? m.aim : 0, on = guide.goal === BUTTON ? m.aim : 0, soft = still.matches ? 1 : 1 - Math.exp(-m.dt * 16)
      mind += ((t < 0 ? 1 : 0) - mind) * soft
      const k = between(small.k, 1, on) * (1 - Math.sin(Math.PI * m.press) * 0.16)
      one.current!.style.transform = `translate(${between(x + small.x, BUTTON.x + 76, on)}px, ${between(y + small.y, BUTTON.y + 20, on)}px) scale(${k})`
      one.current!.style.opacity = String((1 - mind) * (1 - types))
      two.current!.style.transform = `translate(${FIELD.x + 17 + wide(typed)}px, ${FIELD.y + 19}px) scale(${0.95 + types * 0.05})`
      two.current!.style.opacity = String(types * (!still.matches && (t < 2.4 || t > 3.6) && s % 1.06 > 0.6 ? 0.25 : 1))
      three.current!.style.transform = `translate(${x}px, ${y}px) scale(${inside})`; three.current!.style.opacity = String(mind)
      if (mind > 0.01) think(three.current!, THINKING[thinking].art, s)
      button.current!.style.transform = `scale(${1 - Math.sin(Math.PI * m.press) * 0.04})`
      if (words.current!.textContent !== typed) words.current!.textContent = typed
      const mood: Mood = { t: s, vx: m.vx, vy: m.vy, press: Math.sin(Math.PI * m.press), working: guide.working, still: still.matches }
      for (const [svg, isField] of [[one.current!, false], [two.current!, true]] as const) svg.querySelectorAll<SVGElement>("[data-part]").forEach((p) => { const to = pose(p.dataset.part as Layer["part"], mood, isField); if (to) p.setAttribute("transform", to); else p.removeAttribute("transform") })
    }
    frame = requestAnimationFrame(tick)
    return () => { cancelAnimationFrame(frame); watch.disconnect() }
  }, [late, main, field, thinking])
  const events = mine ? {
    onPointerMove: (e: React.PointerEvent) => { const r = stage.current!.getBoundingClientRect(); pointer.current = { x: e.clientX - r.left, y: e.clientY - r.top } },
    onPointerLeave: () => { pointer.current = null },
  } : {}
  return (
    <div ref={stage} className="cp-stage" aria-hidden="true" {...events}>
      <div ref={button} className="cp-button">Check times</div><div className="cp-field"><span ref={words} /></div>
      {!mine && <svg className="cp-art" style={{ transform: `translate(${MOUSE.x}px, ${MOUSE.y}px)` }}><path d="M0 0L0 17L4 13.4L6.8 19.7L9.6 18.4L6.9 12.3L12.3 12Z" fill="#fff" stroke="#161616" strokeLinejoin="round" /></svg>}
      <canvas ref={canvas} className="cp-canvas" />
      <svg ref={one} className="cp-art"><g><Shapes art={PAIRS[main].main} /></g></svg>
      <svg ref={two} className="cp-art" style={{ opacity: 0 }}><Shapes art={PAIRS[field].field} /></svg>
      <svg ref={three} key={thinking} className="cp-art" style={{ opacity: 0 }}><Shapes art={THINKING[thinking].art} /></svg>
    </div>
  )
}

/** SOVA's four corners and glass, enlarged. */
const Frame = () => <g data-frame="">
  <rect x="-15.5" y="-15.5" width="31" height="31" rx="6" fill="#fff" fillOpacity="0.3" /><rect className="cp-glass" x="-15.5" y="-15.5" width="31" height="31" rx="6" stroke="#fff" strokeOpacity="0.7" />
  {[["#fff", 4.6], [INK, 2.6]].map(([colour, w]) => <path key={colour} d="M-15.5 -8.5L-15.5 -11.5Q-15.5 -15.5 -11.5 -15.5L-8.5 -15.5M8.5 -15.5L11.5 -15.5Q15.5 -15.5 15.5 -11.5L15.5 -8.5M15.5 8.5L15.5 11.5Q15.5 15.5 11.5 15.5L8.5 15.5M-8.5 15.5L-11.5 15.5Q-15.5 15.5 -15.5 11.5L-15.5 8.5" fill="none" stroke={colour} strokeWidth={w} strokeLinecap="round" />)}
</g>

/** The three parts enlarged, on a light and on a dark window. */
function Stills({ i }: { i: number }) {
  const box = useRef<HTMLDivElement>(null)
  useEffect(() => {
    let frame = 0, seen = false
    const still = matchMedia("(prefers-reduced-motion: reduce)"), watch = new IntersectionObserver(([e]) => { seen = e.isIntersecting }); watch.observe(box.current!)
    box.current!.querySelectorAll<SVGGraphicsElement>("[data-fit]").forEach((g) => { if (!g.childElementCount) return; const f = fit(g, 21); g.setAttribute("transform", `translate(${f.x} ${f.y}) scale(${f.k})`) })
    const tick = (now: number) => {
      frame = requestAnimationFrame(tick)
      if (seen) box.current!.querySelectorAll<SVGElement>("[data-thinking]").forEach((svg) => { think(svg, THINKING[i].art, still.matches ? 0.4 : now / 1000); if (!still.matches) svg.querySelector("[data-frame]")!.setAttribute("transform", `rotate(${(now * 0.086) % 360})`) })
    }
    frame = requestAnimationFrame(tick)
    return () => { cancelAnimationFrame(frame); watch.disconnect() }
  }, [i])
  return (
    <div className="cp-stills" ref={box} aria-hidden="true">
      {["#ffffff", "#1f1f1f"].map((back) => (
        <div key={back} style={{ background: back }}>
          <svg viewBox="-23 -23 46 46"><Frame /><g data-fit=""><Shapes art={PAIRS[i].main} /></g></svg>
          <svg viewBox="-23 -23 46 46"><Frame /><g data-fit=""><Shapes art={PAIRS[i].field} /></g></svg>
          <svg viewBox="-23 -23 46 46" data-thinking=""><Frame /><g transform={`scale(${PAIRS[i].name === "Name tag" ? 0.7 : 0.85})`}><Shapes art={THINKING[i].art} /></g></svg>
        </div>
      ))}
    </div>
  )
}

const label = (i: number) => (i ? `${i} ${PAIRS[i].name}` : "as now")
function Page() {
  const [colour, setColour] = useState("grey"), [dark, setDark] = useState(() => matchMedia("(prefers-color-scheme: dark)").matches), [main, setMain] = useState(0), [field, setField] = useState(0), [thinking, setThinking] = useState(0)
  useEffect(() => { document.documentElement.classList.toggle("dark", dark); document.documentElement.dataset.colour = colour }, [dark, colour])
  return (
    <main className="cp">
      <div className="cp-top"><h1>SOVA&apos;s cursor, with 20 additions</h1>
        <select className="ctl" aria-label="Colour" value={colour} onChange={(e) => setColour(e.target.value)}>{Object.entries(COLOURS).map(([id, [, name]]) => <option key={id} value={id}>{id === "grey" ? "Grey" : name}</option>)}</select>
        <button className="ctl" onClick={() => setDark(!dark)}>Light / dark</button></div>
      <p className="cp-lead">The four corners and the glass stay as they are. Each design adds a pointer for pressing, a text cursor for typing, and a movement between the corners for thinking. You can mix the three parts, or leave a part as it is now.</p>
      <div className="cp-try">
        <div><div role="status"><b>Your set: main {label(main)}, field {label(field)}, thinking {label(thinking)}</b></div>
          <p>Move your mouse into the box: SOVA&apos;s cursor stays beside it, and leaves only to work.</p></div>
        <Scene main={main} field={field} thinking={thinking} mine />
      </div>
      <div className="cp-grid">
        {PAIRS.map((p, i) => (
          <section key={p.name} className="cp-card" data-picked={main === i || field === i || thinking === i} aria-label={p.name}>
            <h2>{i > 0 && <span>{i}</span>} {p.name}</h2>
            <Scene main={i} field={i} thinking={i} late={(i % 5) * 0.35} />
            <Stills i={i} />
            <p>{p.about} Thinking: {THINKING[i].about}.</p>
            <div className="cp-pick" role="group" aria-label={`Use from ${p.name}`}>
              <button aria-pressed={main === i} onClick={() => setMain(i)}>Main</button>
              <button aria-pressed={field === i} onClick={() => setField(i)}>Field</button>
              <button aria-pressed={thinking === i} onClick={() => setThinking(i)}>Thinking</button>
            </div>
          </section>
        ))}
      </div>
    </main>
  )
}
createRoot(document.getElementById("root")!).render(<Page />)
