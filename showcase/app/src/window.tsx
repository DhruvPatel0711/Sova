// The page inside SOVA's window. Python sends a view, the page draws it and sends back clicks, keys and typed words.
import { useLayoutEffect, useRef, useState } from "react"
import { createRoot } from "react-dom/client"
import "./index.css"
import { type Answer, type Ask, Card, Pill, WriteBox } from "@/sova/sova"

type View = {
  mark: "idle" | "listening" | "thinking" | "error"; line: string; stop?: boolean
  /** The line is what the user said, so it can be corrected. */
  edit?: boolean
  /** Files were moved and can be put back. */
  undo?: boolean
  /** Full control is on. */
  full?: boolean
  /** Show a box to type in, holding this text. */
  typing?: string
  /** The same text in parts: typed, pasted, typed and so on. */
  parts?: string[]
  ask?: Ask & { id: string }
}
type FromPython = { view?: View | null; level?: number; dark?: boolean; colour?: string; room?: number }
type Host = { postMessage: (m: unknown) => void; addEventListener: (t: "message", f: (e: { data: FromPython }) => void) => void }
const webview = window.chrome.webview as unknown as Host
const send = (m: unknown) => webview.postMessage(m)
let level = 0

function App() {
  const [view, setView] = useState<View | null>(null)
  const [turn, setTurn] = useState(0)
  const said = useRef<string>(undefined) // the words SOVA is working on
  const box = useRef<HTMLDivElement>(null)
  useLayoutEffect(() => {
    webview.addEventListener("message", ({ data }) => {
      if (data.level !== undefined) level = data.level
      if (data.dark !== undefined) document.documentElement.classList.toggle("dark", data.dark)
      if (data.colour) document.documentElement.dataset.colour = data.colour
      if (data.room) document.documentElement.style.setProperty("--room", `${Math.min(data.room - 220, 460)}px`)
      // SOVA's cursor is drawn by the window program. The colours are only in palettes.css, so it gets its own from here.
      if (data.dark !== undefined || data.colour) send({ tint: getComputedStyle(document.documentElement).getPropertyValue("--c-glass").trim() })
      if (data.view !== undefined) {
        if (!data.view || data.view.typing !== undefined || data.view.mark === "listening") said.current = undefined
        else if (data.view.edit) said.current = data.view.line
        setView(data.view); setTurn((n) => n + 1) }
    })
    const seen = new ResizeObserver(() => send({ w: Math.ceil(box.current!.offsetWidth), h: Math.ceil(box.current!.offsetHeight) }))
    seen.observe(box.current!)
    // The window does not take focus on a click, so a box to type in has to ask for it.
    const focus = (e: Event) => { if (e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement) send({ focus: true }) }
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape") send({ stop: true }) }
    addEventListener("pointerdown", focus)
    addEventListener("keydown", esc)
    return () => { seen.disconnect(); removeEventListener("pointerdown", focus); removeEventListener("keydown", esc) }
  }, [])
  const ask = view?.ask
  const answer = (a?: Answer, parts?: string[]) => {
    if (ask?.write !== undefined && parts) send({ parts })
    else if (ask?.id) send({ answer: a ?? null, id: ask.id })
    else send({ stop: true })
  }
  return (
    <div style={{ display: "flex", justifyContent: "center", width: "100vw" }}>
      <div ref={box} className="sova sova-window-box">
        {view && (view.typing !== undefined
          ? <div className="sova-pill"><WriteBox key={turn} focus label="What should SOVA do?" start={view.typing} parts={view.parts} onDone={(_, parts) => send({ parts })} />
              <button type="button" className="sova-button stop" aria-label="Close" onClick={() => send({ stop: true })} /></div>
          : <Pill mark={view.mark} level={() => level} line={view.line} said={said.current} full={view.full} onLine={view.edit ? () => send({ edit: view.line }) : undefined} onUndo={view.undo ? () => send({ text: "Undo" }) : undefined} onStop={view.stop ? () => send({ stop: true }) : undefined} />)}
        {ask && <div className="sova-enter" key={ask.id || ask.title}><Card ask={ask} onAnswer={answer} /></div>}
      </div>
    </div>
  )
}
createRoot(document.getElementById("root")!).render(<App />)
