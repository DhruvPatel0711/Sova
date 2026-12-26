// Page for experiments/exp09_glass: the approved pill with no glass of its own, because Windows supplies it.
import { useLayoutEffect, useRef, useState } from "react"
import { createRoot } from "react-dom/client"
import "./index.css"
import "./approved.css"
import { type Ask, Card, Mark } from "@/sova/sova"

type View = { mark: "idle" | "listening" | "thinking"; line: string; stop?: boolean; ask?: Ask; dark?: boolean }
declare global { interface Window { sova: (v: View) => void; chrome: { webview: { postMessage: (m: unknown) => void } } } }
document.documentElement.style.background = document.body.style.background = "transparent"
document.body.style.overflow = "hidden"
const send = (m: unknown) => window.chrome.webview.postMessage(m)

function App() {
  const [view, setView] = useState<View>({ mark: "listening", line: "Listening", stop: true })
  window.sova = (v) => { document.documentElement.classList.toggle("dark", !!v.dark); setView(v) }
  const box = useRef<HTMLDivElement>(null)
  useLayoutEffect(() => {
    const el = box.current!
    const seen = new ResizeObserver(() => send({ w: el.offsetWidth, h: el.offsetHeight, dpr: devicePixelRatio }))
    seen.observe(el)
    return () => seen.disconnect()
  }, [])
  return (
    <div style={{ display: "flex", justifyContent: "center", width: "100vw" }}>
      <div ref={box} className="sova" style={{ width: "max-content", flex: "none", containerType: "normal" }}>
        <div className="sova-pill"><Mark state={view.mark} simulate /><span role="status">{view.line}</span>
          {view.stop && <button className="sova-button stop" aria-label="Stop" onClick={() => send({ said: "stop" })} />}</div>
        {view.ask && <div style={{ width: 420, containerType: "inline-size" }}><Card key={view.ask.title} ask={view.ask} onAnswer={(a) => send({ said: a ?? "no" })} /></div>}
      </div>
    </div>
  )
}
createRoot(document.getElementById("root")!).render(<App />)
