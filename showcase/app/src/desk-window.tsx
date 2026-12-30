// The page inside the SOVA window. Python sends the state, and what is pressed goes back.
import { useLayoutEffect, useState } from "react"
import { createRoot } from "react-dom/client"
import "./index.css"
import { Desk, type DeskState } from "@/sova/desk"
import type { HistoryState } from "@/sova/memory"

type Host = { postMessage: (m: unknown) => void; addEventListener: (t: "message", f: (e: { data: { state?: DeskState; history?: HistoryState; ended?: boolean; dark?: boolean; colour?: string } }) => void) => void }
const webview = window.chrome.webview as unknown as Host

function App() {
  const [state, setState] = useState<DeskState | null>(null)
  const [history, setHistory] = useState<HistoryState | null>(null)
  useLayoutEffect(() => {
    webview.addEventListener("message", ({ data }) => {
      const root = document.documentElement
      if (data.dark !== undefined) root.classList.toggle("dark", data.dark)
      if (data.colour) root.dataset.colour = data.colour
      if (data.state) setState(data.state)
      if (data.ended) window.dispatchEvent(new Event("sova-ended"))
      if (data.history) setHistory(data.history)
    })
  }, [])
  return state && <Desk state={state} history={history} send={(m) => webview.postMessage(m)} />
}
createRoot(document.getElementById("root")!).render(<App />)
