// Candidates for Milestone 4, for the user to pick from. Example data only; nothing here is connected to SOVA.
import { useEffect, useState } from "react"
import { createRoot } from "react-dom/client"
import "./index.css"
import "./approved.css"
import "@/sova/desk.css"
import { COLOURS } from "@/sova/desk"
import { type Ask, Sova } from "@/sova/sova"

const FORM = "data:image/svg+xml," + encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 460" width="760" height="460"><rect width="760" height="460" fill="#fff"/><g font-family="Arial" font-size="24" fill="#111"><text x="40" y="56" font-size="34">Book a table</text>${[["Name", "Ada Lovelace"], ["Date", "12 January 2027"], ["Guests", "4"]].map(([a, b], i) => `<text x="40" y="${118 + i * 84}">${a}</text><rect x="220" y="${84 + i * 84}" width="480" height="52" rx="6" fill="none" stroke="#777"/><text x="238" y="${119 + i * 84}">${b}</text>`).join("")}<rect x="220" y="350" width="190" height="56" rx="6" fill="#1a5fb4"/><text x="252" y="386" fill="#fff">Book now</text></g></svg>`)
const VALUES = [["Name", "Ada Lovelace"], ["Date", "12 January 2027"], ["Guests", "4"]]
const plain = VALUES.map(([name, to]) => ({ name: `${name}: ${to}` }))

type Option = { id: string; name: string; why: string; line: string; undo?: boolean; ask?: Ask }
const GROUPS: { title: string; about: string; options: Option[] }[] = [
  { title: "1. Opening an app", about: "You say: open Valorant", options: [
    { id: "1A", name: "Opens at once", why: "Fast. Opening an app changes nothing.", line: "VALORANT is open" },
    { id: "1B", name: "Asks first", why: "One more click every time.", line: "Open Valorant", ask: { title: "Open VALORANT?", yes: "Open it" } },
    { id: "Both", name: "When several apps fit", why: "Shown in both cases.", line: "Open sticky notes", ask: { title: "Which app?", pick: ["Sticky Notes", "Sticky Notes (new)"] } }] },
  { title: "2. Doing something in an app", about: "You say: in Clock, add an alarm for 7 called Gym", options: [
    { id: "2A", name: "One card with every step", why: "One click for the whole list.", line: "Add an alarm in Clock", ask: { title: "Do 4 things in Clock?", yes: "Do all 4", rows: [{ name: "Press Add an alarm" }, { name: "Type 7 in Hour" }, { name: "Type Gym in Alarm name" }, { name: "Press Save" }] } },
    { id: "2B", name: "A card for each step", why: "Safest, but four clicks here.", line: "Add an alarm in Clock", ask: { title: "Press Add an alarm in Clock?", yes: "Press it", text: "Step 1 of 4" } }] },
  { title: "3. Filling in a web form", about: "You say: fill in the booking form with my name, 12 January, 4 guests", options: [
    { id: "3A", name: "Plain list", why: "Small and quick to read. To change a value, say or type it again.", line: "Fill in the booking form", ask: { title: "Fill in 3 boxes on example.com?", yes: "Fill in 3 boxes", text: "Nothing is sent yet.", rows: plain } },
    { id: "3B", name: "Boxes you can correct", why: "You can fix a value right on the card.", line: "Fill in the booking form", ask: { title: "Fill in 3 boxes on example.com?", yes: "Fill in 3 boxes", text: "Nothing is sent yet.", rows: VALUES.map(([name, edit]) => ({ name, edit })) } }] },
  { title: "4. Sending a form", about: "Always its own card, after the form is filled in", options: [
    { id: "4A", name: "Picture of the page, hold to send", why: "You see the real page. The card is taller.", line: "Send the booking form", ask: { title: "Press Book now on example.com?", yes: "Hold to send", hold: true, text: "This cannot be undone.", picture: FORM, rows: plain } },
    { id: "4B", name: "List only, hold to send", why: "Smaller. You look at the browser window yourself.", line: "Send the booking form", ask: { title: "Press Book now on example.com?", yes: "Hold to send", hold: true, text: "This cannot be undone.", rows: plain } },
    { id: "4C", name: "List only, one click", why: "Quickest, but one stray click sends it.", line: "Send the booking form", ask: { title: "Press Book now on example.com?", yes: "Send", text: "This cannot be undone.", rows: plain } }] },
]

function Settings({ id, name, why, web }: { id: string; name: string; why: string; web: boolean }) {
  const [apps, setApps] = useState(["Notepad", "Calculator", "Clock"])
  return (
    <section className="cell"><h3>{id}. {name}</h3><p className="px-4 pt-3 text-muted-foreground">{why}</p>
      <div className="desk" style={{ height: "auto", padding: 16, minHeight: 0, display: "block" }}><div className="desk-group">
        <div className="desk-row wide"><div><h3>Apps SOVA may use</h3><small>SOVA can open any app. It presses and types only in these. Leave games out: their anti-cheat could ban you.</small></div>
          <ul className="desk-folders">{apps.map((a) => <li key={a}><span>{a}</span><button type="button" className="desk-remove" aria-label={`Remove ${a}`} onClick={() => setApps(apps.filter((x) => x !== a))}><svg className="desk-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18" /></svg></button></li>)}</ul>
          <button type="button" onClick={() => setApps([...apps, `Example ${apps.length + 1}`])}>Add an app</button></div>
        {web && <div className="desk-row"><div className="desk-name"><h3>Browser</h3><small>SOVA has its own browser window. Open it here to sign in to a site yourself.</small></div><button type="button">Open browser</button></div>}
      </div></div>
    </section>
  )
}

function Page() {
  const [colour, setColour] = useState("grey")
  const [dark, setDark] = useState(() => matchMedia("(prefers-color-scheme: dark)").matches)
  const [round, setRound] = useState(0)
  const [said, setSaid] = useState<Record<string, string>>({})
  useEffect(() => { document.documentElement.classList.toggle("dark", dark); document.documentElement.dataset.colour = colour }, [dark, colour])
  return (
    <main className="mx-auto max-w-[1400px] px-4 py-6 text-[15px]">
      <div className="flex flex-wrap items-center gap-2"><h1 className="mr-auto text-2xl font-semibold">Milestone 4: choose the cards</h1><select className="ctl" aria-label="Colour" value={colour} onChange={(e) => setColour(e.target.value)}>{Object.entries(COLOURS).map(([id, [, name]]) => <option key={id} value={id}>{name}</option>)}</select><button className="ctl" onClick={() => { setRound(round + 1); setSaid({}) }}>Reset</button><button className="ctl" onClick={() => setDark(!dark)}>Light / dark</button></div>
      <p className="text-muted-foreground mt-2 max-w-prose">These use the pill, card and hold button you already approved. The buttons work, but nothing is connected.</p>
      {GROUPS.map((g) => (
        <section key={g.title} className="mt-10"><h2 className="text-xl font-semibold">{g.title}</h2><p className="text-muted-foreground mb-3">{g.about}</p>
          <div className="pair" style={{ gridTemplateColumns: "repeat(auto-fit, minmax(min(100%, 400px), 1fr))" }}>{g.options.map((o) => (
            <section className="cell" key={o.id}><h3>{o.id}. {o.name}</h3><p className="text-muted-foreground px-4 pt-3" style={{ minHeight: 40 }}>{o.why} <b role="status">{said[o.id]}</b></p>
              <div className="wall" style={{ marginTop: 12, minHeight: o.ask ? 340 : 120 }}><Sova key={round} mark="idle" line={o.line} ask={said[o.id] ? undefined : o.ask} onAnswer={(a) => setSaid({ ...said, [o.id]: a === undefined ? "You said no." : "You said yes." })} /></div></section>))}</div>
        </section>))}
      <section className="mt-10"><h2 className="text-xl font-semibold">5. New settings</h2><p className="text-muted-foreground mb-3">In the SOVA window, below Folders</p>
        <div className="pair"><Settings id="5A" name="Apps and browser" why="Everything new is in one place." web /><Settings id="5B" name="Apps only" why="Shorter. You ask SOVA to open its browser instead." web={false} /></div></section>
    </main>
  )
}
createRoot(document.getElementById("root")!).render(<Page />)
