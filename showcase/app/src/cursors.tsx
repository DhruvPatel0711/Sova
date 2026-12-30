// SOVA's own cursor, as the user picked it. Nothing here is connected to SOVA.
import { useEffect, useState } from "react"
import { createRoot } from "react-dom/client"
import "./index.css"
import "./approved.css"
import { Stage } from "./cursor-stage"
import { COLOURS } from "@/sova/desk"

function Page() {
  const [colour, setColour] = useState("grey"), [dark, setDark] = useState(() => matchMedia("(prefers-color-scheme: dark)").matches)
  useEffect(() => { document.documentElement.classList.toggle("dark", dark); document.documentElement.dataset.colour = colour }, [dark, colour])
  return (
    <main className="mx-auto max-w-[1400px] px-4 py-6 text-[15px]">
      <div className="flex flex-wrap items-center gap-2"><h1 className="mr-auto text-2xl font-semibold">SOVA&apos;s own cursor</h1>
        <select className="ctl" aria-label="Colour" value={colour} onChange={(e) => setColour(e.target.value)}>{Object.entries(COLOURS).map(([id, [, name]]) => <option key={id} value={id}>{id === "grey" ? "Grey" : name}</option>)}</select>
        <button className="ctl" onClick={() => setDark(!dark)}>Light / dark</button></div>
      <p className="text-muted-foreground mt-2 mb-6 max-w-prose">Move your mouse into the box, then press Let SOVA work. It breathes while it thinks, closes around a field, and becomes an arrow for a button. Its glass takes the colour from Style.</p>
      <Stage />
    </main>
  )
}
createRoot(document.getElementById("root")!).render(<Page />)
