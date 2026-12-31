import { useEffect, useRef, useState } from "react"
import { createRoot } from "react-dom/client"
import "./index.css"
import "./approved.css"
import { Stage } from "./cursor-stage"
import { DynamicIsland, DynamicIslandView } from "@/raw/dynamic-island"
import { ToolApproval } from "@/raw/tool-approval"
import { VoiceOrb, type VoiceOrbState, voiceOrbStateLabels } from "@/raw/voice-orb"
import { type Answer, type Ask, Card, Mark, Sova, Surface, WriteBox } from "@/sova/sova"
import { Eyes, Word } from "@/sova/eyes"
import { COLOURS, Desk, type DeskMessage, type DeskState } from "@/sova/desk"
import type { HistoryMessage } from "@/sova/memory"
import { useExample } from "./history-example"

type Task = { say: string; run: string[]; ask?: Ask; then?: string[]; done?: string; undo?: boolean; bad?: boolean }
const PAGE = "data:image/svg+xml," + encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 1000" width="760" height="1000"><rect width="760" height="1000" fill="#fff"/><g font-family="Arial" font-size="34" fill="#111"><text x="50" y="80" font-size="44">RECEIPT</text><text x="50" y="160">Shop: Northwind Traders</text><text x="50" y="220">Date: 2026-12-05</text><text x="50" y="280">Total: $1,284.50</text><text x="50" y="420" font-size="24">Thank you for your visit.</text></g></svg>`)
const FORM = "data:image/svg+xml," + encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 460" width="760" height="460"><rect width="760" height="460" fill="#fff"/><g font-family="Arial" font-size="24" fill="#111"><text x="40" y="56" font-size="34">Book a table</text>${[["Name", "Ada Lovelace"], ["Date", "12 January 2027"], ["Guests", "4"]].map(([a, b], i) => `<text x="40" y="${118 + i * 84}">${a}</text><rect x="220" y="${84 + i * 84}" width="480" height="52" rx="6" fill="none" stroke="#777"/><text x="238" y="${119 + i * 84}">${b}</text>`).join("")}<rect x="220" y="350" width="190" height="56" rx="6" fill="#1a5fb4"/><text x="252" y="386" fill="#fff">Book now</text></g></svg>`)
const LONG = "a_file_with_an_extremely_long_name_that_never_seems_to_end_and_has_no_spaces_v12_final.docx"
// Example data only. sova.tsx knows nothing about any of these tasks.
const UNDO: Task = { say: "Undo", run: ["Undo"], then: ["Moving 6 of 18", "Moving 15 of 18"], done: "18 files put back",
  ask: { title: "Put 18 files back?", yes: "Put 18 files back", text: "SOVA made these changes on 25 Dec 2026 at 14:32. The file it made stays. You can ask SOVA to delete it. 1 file left alone, listed at the end.",
    rows: [...Array.from({ length: 18 }, (_, i) => ({ name: `Documents\\Tea House\\till ${i + 3}.pdf`, to: `Documents\\till ${i + 3}.pdf` })), { name: "Documents\\Book Nook\\scan_02.pdf", note: "Left alone: it was changed since then" }, { name: "Documents\\SOVA reports\\Receipts.xlsx", note: "Stays: it is a new file, and undo only puts files back" }] } }
const TASKS: Task[] = [
  { say: "Sort last month's invoices by vendor", run: ["Reading 16 files", "Checking amounts"], then: ["Moving files", "Checking the result"], done: "Moved 14 files",
    ask: { title: "Move 14 files into 4 folders?", yes: "Move files", rows: [{ name: "INV-2041.pdf", to: "Northwind Traders" }, { name: "scan_0093.pdf", to: "Contoso" }, { name: "invoice(3).pdf", to: "Fabrikam" }, ...Array.from({ length: 11 }, (_, i) => ({ name: `INV-20${50 + i}.pdf`, to: "Adventure Works" }))] } },
  { say: "Send the report to the design team", run: ["Finding the report", "Writing the email"], then: ["Sending"], done: "Sent",
    ask: { title: "Send this email?", yes: "Hold to send", hold: true, rows: [{ name: "Design team", note: "6 people" }, { name: "Monthly report.pdf", note: "Attached, 2 MB" }] } },
  { say: "Fill in the delivery form from this email", run: ["Reading the email", "Finding the form"], then: ["Filling in the form"], done: "Form filled in, not sent",
    ask: { title: "Fill in these values?", yes: "Fill in form", rows: [{ name: "Name", edit: "Ada Lovelace" }, { name: "Delivery date", edit: "12 January", note: "Check this. The email gives two dates." }] } },
  { say: "Open the budget", run: ["Looking for it"], then: ["Opening it"], done: "Opened", ask: { title: "Which one?", pick: ["Budget 2026.xlsx", "Budget 2027 draft.xlsx", "Household budget.xlsx"] } },
  { say: "Turn the volume down a little", run: ["Changing the volume"], done: "Volume is 40%" },
  { say: "When is the rent due?", run: ["Looking through your documents"], ask: { title: "On the 5th of each month", text: "From page 2 of Lease agreement.pdf." } },
  { say: "Rename my holiday photos by date", run: ["Reading dates", "Renaming photos"], then: ["Checking the result"], done: "Finished",
    ask: { title: "1 photo is open in another app", text: "31 of 32 photos are renamed. IMG_4410.jpg has not changed.", pick: ["Try that photo again", "Leave it as it is"] } },
  { say: "Read the lease agreement", run: ["Looking for the lease agreement", "Reading Lease agreement.pdf"], ask: { title: "Lease agreement.pdf", quote: "Rent is due on the 5th of each month.\nThe deposit is returned within 30 days.\n".repeat(20) } },
  { say: "Who is the landlord and when is rent due?", run: ["Reading Lease agreement.pdf"], ask: { title: "From Lease agreement.pdf", facts: true, rows: [{ name: "Landlord", to: "Contoso Homes" }, { name: "Due date", to: "2026-12-05", note: "Check this: read from an image" }] } },
  { say: "Make a spreadsheet called scores", run: ["Working out the rows"], then: ["Doing it, then checking the result"], done: "Saved Reports\\scores.xlsx",
    ask: { title: "Create 1 file?", yes: "Create 1 file", rows: [{ name: "Reports\\scores.xlsx", note: "New file" }], table: [["Name", "Score"], ["Priya", "91"], ["Sam", "84"], ["Lee", "77"], ["Ana", "90"]] } },
  { say: "Rename it", run: ["Rename it"], ask: { title: "Which file should I rename?", write: "" }, then: ["Looking for that file"], done: "Renamed 1 file" },
  { say: "Sort my receipts by shop and make a list of them", undo: true, run: ["Looking through 8 of 30", "Looking through 21 of 30", "Reading 4 of 19", "Reading 17 of 19"], then: ["Moving 1 of 20", "Moving 9 of 20", "Moving 18 of 20", "Writing 20 of 20"], done: "Done: 20 changes made and checked",
    ask: { title: "Move 19 files and create 1?", yes: "Do all 20", text: "Looked at 30 files, kept 19: date from 1 December 2026 to 31 December 2026. 1 file left alone, listed at the end.",
      rows: [{ name: "Documents\\scan_01.pdf", to: "Documents\\Tea House\\scan_01.pdf (new folder)" }, { name: "Documents\\scan_02.pdf", to: "Documents\\Book Nook\\scan_02.pdf (new folder)" }, ...Array.from({ length: 17 }, (_, i) => ({ name: `Documents\\till ${i + 3}.pdf`, to: `Documents\\Tea House\\till ${i + 3}.pdf` })), { name: "SOVA reports\\Receipts 2026-12.xlsx", note: "New file" }, { name: "Documents\\broken.pdf", note: "Left alone: damaged, locked or not a real .pdf file" }],
      table: [["file", "shop", "total"], ["scan_02.pdf", "Book Nook", "20.00"], ["scan_01.pdf", "Tea House", "4.50"], ["till 3.pdf", "Tea House", "3.00"]] } },
  { say: "Check a value read from a scan", run: ["Reading 6 of 19"], then: ["Reading 19 of 19"], done: "Values confirmed. Changes still need their own approval",
    ask: { title: "Check scan_0093.jpg (1 of 6)", yes: "Use these", no: "Leave this file out", text: "Read from an image, so letters may be wrong. Compare each value with the page.", picture: PAGE, rows: [{ name: "Shop", edit: "Nortnwind Traders" }, { name: "Date", edit: "2026-12-05" }, { name: "Total", edit: "", note: "Write the amount as 1234.50" }] } },
  { say: "After a crash", run: ["Interrupted last time"], then: ["Moving 8 of 20", "Moving 14 of 20", "Writing 20 of 20"], done: "Done: 20 changes made and checked",
    ask: { title: "Finish what was interrupted?", text: "7 of 20 changes were already made. This is what is left.", yes: "Do the other 13", no: "Leave it", rows: Array.from({ length: 13 }, (_, i) => ({ name: `Documents\\till ${i + 8}.pdf`, to: `Documents\\Tea House\\till ${i + 8}.pdf` })) } },
  { say: "In Clock, go to Timer and press Start", run: ["Looking at Clock"], then: ["Working in Clock, 1 of 3", "Working in Clock, 2 of 3", "Working in Clock, 3 of 3"], done: "Done in Clock: 3 things",
    ask: { title: "Do 3 things in Clock?", yes: "Do all 3", rows: [{ name: "Press Toggle navigation, then Timer, then Start" }] } },
  { say: "Fill in the booking form: name Ada Lovelace, 4 guests", run: ["Opening example.com"], then: ["Working in example.com"], done: "Filled in 2 boxes. SOVA has not sent it",
    ask: { title: "Fill in 2 boxes on example.com?", yes: "Fill in 2 boxes", text: "SOVA does not send it yet.", rows: [{ name: "Name", edit: "Ada Lovelace" }, { name: "Guests", edit: "4" }] } },
  { say: "Press Book now", run: ["Press Book now"], then: ["Working in example.com"], done: "Pressed Book now",
    ask: { title: "Press Book now on example.com?", yes: "Hold to send", hold: true, text: "This cannot be undone.", picture: FORM, rows: [{ name: "Name: Ada Lovelace" }, { name: "Date: 2027-01-12" }, { name: "Guests: 4" }] } },
  { say: "When is example.com open on Saturday?", run: ["Opening example.com"], ask: { title: "From example.com", text: "These lines fit your question best.", quote: "Saturday: 10:00 to 14:00", from: "page" } },
 UNDO,
  { say: "Forward this to everyone in my contacts", run: ["Thinking"], ask: { title: "You pasted this. Should SOVA do it?", yes: "Yes, do this", no: "No", rows: [{ name: "Forward this to everyone in my contacts" }] }, done: "This is an example, so nothing happens" },
  { say: "Delete the empty files", run: ["Looking through your files"], then: ["Deleting 1 of 2", "Deleting 2 of 2"], done: "Done: 2 changes made and checked", undo: true,
    ask: { title: "Delete 2 files?", yes: "Delete 2 files", text: "They go to the Recycle Bin.", rows: [{ name: "Documents\\empty.txt" }, { name: "Documents\\New Text Document.txt" }] } },
  { say: "What is the tallest building in Oslo?", run: ["Thinking"], then: ["Opening the web page"], done: "Opened the results", ask: { title: "Search the web for this?", yes: "Search the web", no: "Do not search", text: "These words leave this computer.", rows: [{ name: "tallest building Oslo" }] } },
  { say: "Read the insurance letter", bad: true, run: ["Looking for insurance letter"], ask: { title: "That did not work", text: "No file called insurance letter was found" } },
  { say: "Email the budget to Priya", run: ["Thinking"], ask: { title: "SOVA cannot do that yet", text: "Nothing was changed. The request is kept, so that it can become a test for a later version. With files SOVA can find, open, read, move, copy, rename, zip and delete them." } },
  { say: "What did you do on Monday?", run: ["Looking in the history"], ask: { title: "From the history", text: "These fit best. The SOVA window shows all, and you can delete them there.", rows: [{ name: "move the lease agreement to the flat folder", note: "Monday, 10:12. Now at Documents\\Flat\\Lease agreement.pdf" }] } },
  { say: "After a crash, in an app", run: ["Interrupted last time"], done: "Nothing more was done",
    ask: { title: "SOVA was interrupted in Clock", text: "SOVA does not continue this and never does it twice.", yes: "OK", no: "Close", rows: [{ name: "Press Timer", note: "Done" }, { name: "Press Start", note: "May or may not have been done. Please check" }] } },
  { say: "When the shortcut is taken", bad: true, run: ["Shortcut in use"], ask: { title: "Another program already uses ctrl+shift+space", text: "Stop SOVA, choose another shortcut in its settings, then run it again." } },
  { say: "Very long names", run: [`Reading ${LONG}`], then: ["Renaming"], done: "Renamed 1 file", ask: { title: "Rename 1 file?", yes: "Rename file", rows: [{ name: LONG, to: "Report.docx" }] } },
]

type View = { mark: VoiceOrbState; line: React.ReactNode; ask?: Ask; stop?: boolean; undo?: boolean; typing?: boolean } | null
const wait = (ms: number) => new Promise((r) => setTimeout(r, ms))

function Together() {
  const [i, setI] = useState(0)
  const [view, setView] = useState<View>(null)
  const run = useRef(0) // raising it cancels whatever is in progress
  const answer = useRef<(a?: Answer) => void>(() => {})
  const held = useRef(false)
  const task = TASKS[i]
  const hide = () => { run.current++; setView(null) }
  const finish = async (line: string, undo?: boolean) => { const id = ++run.current; setView({ mark: "idle", line, undo }); await wait(undo ? 7000 : 3500); if (id === run.current) setView(null) }
  const stop = () => { if (view?.stop) void finish("Stopped"); else hide() }
  const steps = async (list: string[], id: number) => { for (const line of list) { setView({ mark: "thinking", line, stop: true }); await wait(1100); if (id !== run.current) return false } return true }
  const start = async (t: Task) => {
    const id = ++run.current
    if (!(await steps(t.run, id))) return
    if (t.ask) {
      const said = new Promise<Answer | undefined>((r) => { answer.current = r })
      const decision = !!(t.ask.yes || t.ask.pick || t.ask.write !== undefined)
      setView({ mark: t.bad ? "error" : "idle", line: decision ? "Needs you" : t.bad ? t.say : "Answer", ask: t.ask, stop: decision })
      const a = await said
      if (id !== run.current) return
      if (!decision) return hide()
      if (a === undefined) return void finish("Stopped")
      if (!(await steps(t.then ?? [], id))) return
    }
    if (t.done) void finish(t.done, t.undo)
  }
  const down = async () => {
    if (held.current) return
    held.current = true
    const id = ++run.current
    setView({ mark: "listening", line: "Listening", stop: true })
    const words = task.say.split(" ")
    for (let n = 1; n <= words.length; n++) { await wait(300); if (id !== run.current) return; setView({ mark: "listening", line: words.slice(0, n).join(" "), stop: true }) }
  }
  const up = async () => { if (!held.current) return; held.current = false; if (!view) return; const id = ++run.current; setView({ mark: "thinking", line: task.say, stop: true }); await wait(500); if (id === run.current) void start(task) }
  const type = () => {
    run.current++
    setView({ mark: "idle", stop: true, line: "", typing: true })
  }
  const latest = useRef(stop); latest.current = stop
  useEffect(() => { const esc = (e: KeyboardEvent) => { if (e.key === "Escape") { held.current = false; latest.current() } }; addEventListener("keydown", esc); return () => removeEventListener("keydown", esc) }, [])
  const isKey = (e: React.KeyboardEvent) => e.key === " " || e.key === "Enter"
  return (
    <>
      <div className="mb-3 flex flex-wrap gap-2">
        <button className="ctl" style={{ background: "var(--foreground)", color: "var(--background)", touchAction: "none" }}
          onPointerDown={(e) => { e.currentTarget.setPointerCapture(e.pointerId); void down() }} onPointerUp={up} onPointerCancel={up} onBlur={up}
          onKeyDown={(e) => { if (isKey(e)) { e.preventDefault(); if (!e.repeat) void down() } }} onKeyUp={(e) => { if (isKey(e)) void up() }}>Hold to talk</button>
        <button className="ctl" onClick={type}>Type instead</button>
        <select className="ctl" aria-label="Example task" value={i} onChange={(e) => { hide(); setI(+e.target.value) }}>{TASKS.map((t, n) => <option key={t.say} value={n}>{t.say}</option>)}</select>
      </div>
      <div id="together" className="wall flex items-start justify-center rounded-xl p-4" style={{ minHeight: 460 }}>
        {view?.typing ? <Surface><div className="sova-pill"><WriteBox focus label="What should SOVA do?" start={task.say} onDone={() => void start(task)} /><button type="button" className="sova-button stop" aria-label="Close" onClick={hide} /></div></Surface> : view && <Sova mark={view.mark} line={view.line} said={task.say} ask={view.ask} onAnswer={(a) => answer.current(a)} onUndo={view.undo ? () => void start(UNDO) : undefined} onStop={view.stop ? stop : undefined} />}
      </div>
    </>
  )
}

const FOLDERS = ["D:\\Documents\\Invoices", "D:\\Photos"].map((path) => ({ path, missing: false }))
const need = (by: string, more: Partial<DeskState["needs"]["requests"]> = {}) => ({ by, key: "", model: "", voice: "", using: "", missing: "", tested: false, ...more })
const START: DeskState = { status: "off", folders: FOLDERS, shortcut: "ctrl+shift+space", microphone: "", microphones: ["Microphone Array", "USB headset"], model: "", models: ["qwen3:4b-instruct", "qwen2.5-coder:7b"], theme: "auto", colour: "grey", pill: "glass", cursor: "on", spoken: "off", mode: "ask", online: "on", full: false, agreed: true, answered: true, needs: { requests: need("online", { tested: true }), speech: need("local"), spoken: need("off"), pictures: need("local") }, calls: { all: 42, old: 30 }, browsed: true, keys: [{ name: "Google Gemini", host: "generativelanguage.googleapis.com", day: 60 }, { name: "Groq", host: "api.groq.com", day: 100 }], companies: ["Google Gemini", "OpenAI", "Groq", "Mistral", "OpenRouter", "Claude"], apps: ["Notepad", "Calculator", "Clock"].map((name) => ({ id: name, name })), more: ["Paint", "Snipping Tool"].map((name) => ({ id: name, name })) }
const SITUATIONS: Record<string, Partial<DeskState>> = {
  "Ready to run": {}, "First start, privacy page": { folders: [], answered: false, agreed: false, keys: [] }, "First start, no folders": { folders: [] },
  "This PC only": { agreed: false }, "No key yet": { keys: [], needs: { ...START.needs, requests: need("online", { missing: "There is no key for Google Gemini yet. Add one below" }) } }, "Everything online": { needs: { requests: need("online", { tested: true, check: { good: true, text: "It answers in the right form" } }), speech: need("online", { key: "Groq", model: "whisper-large-v3-turbo", check: "busy" }), spoken: need("online", { key: "Groq", model: "orpheus", missing: "Type the name of the voice" }), pictures: need("online", { key: "Google Gemini", model: "gemini-3.5-flash-lite", check: { good: false, text: "Google Gemini did not accept the key" } }) } }, "Full control is on": { status: "on", full: true },
  "Shortcut in use": { status: "on", problem: "Another program already uses this shortcut. Stop SOVA, choose another one, then run it again." },
  "Ollama is off": { status: "on", problem: "Ollama is not running, so SOVA cannot understand a request. Start Ollama from the Start menu, or choose an online model." },
  "No model yet": { status: "on", agreed: false, keys: [], problem: "SOVA cannot understand a request yet. Add a key of your own for an online model in Settings, or open \"Finish setting up SOVA\" in the Start menu to download the model for this computer." },
  "Folder is gone": { folders: [...FOLDERS, { path: "E:\\Backup", missing: true }], problem: "Allowed folder does not exist: E:\\Backup" },
  "Settings file is broken": { folders: [], problem: "Cannot read D:\\Home\\.sova\\config.toml: Invalid value (at line 2, column 11)" },
  "SOVA is on": { status: "on" }, "Model is gone": { model: "old-model:7b" },
  "Very long names": { folders: Array.from({ length: 6 }, (_, i) => ({ path: `D:\\Work\\${i ? `Folder ${i}` : LONG.repeat(2)}`, missing: false })), shortcut: "ctrl+alt+shift+win+space", microphone: "Microphone that was unplugged a long time ago (High Definition Audio)", more: Array.from({ length: 140 }, (_, i) => ({ id: `a${i}`, name: i ? `App number ${i}` : LONG })), keys: [{ name: "My second key for voice (work, 2026-27)", host: `${"very-long-company-name".repeat(3)}.example.com`, day: null }, { name: "K", host: "localhost", day: 100_000 }], needs: { ...START.needs, speech: need("online", { key: "My second key for voice (work, 2026-27)", model: LONG }) } },
}

/** The app window. Python is simulated here: Run takes a moment, and Add a folder adds an example. */
function Window({ dark, setDark, colour, setColour }: { dark: boolean; setDark: (d: boolean) => void; colour: DeskState["colour"]; setColour: (c: DeskState["colour"]) => void }) {
  const [state, setState] = useState(START)
  const [at, setAt] = useState("Ready to run")
  const [narrow, setNarrow] = useState(false)
  const later = useRef(0)
  const change = (s: Partial<DeskState>) => setState((old) => ({ ...old, ...s }))
  const soon = (s: Partial<DeskState>) => { clearTimeout(later.current); later.current = window.setTimeout(() => change(s), 1600) }
  useEffect(() => () => clearTimeout(later.current), [])
  const memory = useExample()
  const [pill, setPill] = useState<{ words?: string; ask?: Ask } | null>(null) // what the pill would show
  const send = (m: DeskMessage | HistoryMessage) => {
    if ("history" in m) {
      const e = memory.state.entries.find((x) => x.id === (m.again ?? m.back))
      if (e) setPill(m.again ? { words: e.said } : { ask: { title: "Put 1 file back?", yes: "Put 1 file back", text: "SOVA made these changes on 25 Dec 2026 at 14:32.", rows: [{ name: e.names[0].split(" → ")[1], to: e.names[0].split(" → ")[0] }] } })
      memory.send(m)
    }
    else if ("run" in m) { change({ status: "starting", problem: null }); soon({ status: "on" }) }
    else if ("stop" in m) { change({ status: "stopping" }); soon({ status: "off", problem: null, full: false }) }
    else if ("add" in m) setState((s) => ({ ...s, folders: [...s.folders, { path: `D:\\Example ${s.folders.length + 1}`, missing: false }] }))
    else if ("remove" in m) setState((s) => ({ ...s, problem: null, folders: s.folders.filter((f) => f.path !== m.remove) }))
    else if ("allow" in m) setState((s) => ({ ...s, apps: [...s.apps, ...s.more.filter((a) => a.id === m.allow)], more: s.more.filter((a) => a.id !== m.allow) }))
    else if ("disallow" in m) setState((s) => ({ ...s, more: [...s.more, ...s.apps.filter((a) => a.id === m.disallow)], apps: s.apps.filter((a) => a.id !== m.disallow) }))
    else if ("agree" in m) change({ agreed: m.agree, answered: true })
    else if ("need" in m) setState((s) => {
      const name = m.need as keyof DeskState["needs"], { need: _, ...more } = m, next = { ...s.needs[name], check: null, ...("key" in more ? { model: "", voice: "" } : {}), ...more }
      const missing = next.by !== "online" || name === "requests" && !next.key ? "" : !next.key ? "Choose a key" : !next.model ? "Type the name of the model" : name === "spoken" && !next.voice ? "Type the name of the voice" : ""
      return { ...s, needs: { ...s.needs, [name]: { ...next, missing, tested: name === "requests" && !next.key } } }
    })
    else if ("key" in m) setState((s) => {
      const name = m.key.name.trim() || m.key.company
      return s.keys.some((k) => k.name.toLowerCase() === name.toLowerCase()) ? { ...s, problem: `There is already a key named ${name}. Give this one another name, or remove the other one first` } : { ...s, problem: null, keys: [...s.keys, { name, host: `api.${m.key.company.toLowerCase().replace(/ /g, "-")}.example`, day: 100 }] }
    })
    else if ("forgetCalls" in m) setState((s) => ({ ...s, calls: { all: s.calls.all - s.calls.old, old: 0 } }))
    else if ("forgetBrowser" in m) change({ browsed: false })
    else if ("unkey" in m) setState((s) => ({ ...s, problem: null, keys: s.keys.filter((k) => k.name !== m.unkey) }))
    else if ("limit" in m) setState((s) => ({ ...s, keys: s.keys.map((k) => k.name === m.limit.name ? { ...k, day: m.limit.day } : k) }))
    else if ("check" in m) {
      const done = (check: DeskState["needs"]["requests"]["check"]) => setState((s) => ({ ...s, needs: { ...s.needs, [m.check]: { ...s.needs[m.check as keyof DeskState["needs"]], check } } }))
      done("busy"); setTimeout(() => done({ good: true, text: "It answers in the right form" }), 1200)
    }
    else if ("spoken" in m) return send({ need: "spoken", by: m.spoken })
    else if ("mode" in m) change({ mode: m.mode as DeskState["mode"], full: false })
    else if ("colour" in m) setColour(m.colour as DeskState["colour"])
    else {
      if ("theme" in m) setDark(m.theme === "dark" || m.theme === "auto" && matchMedia("(prefers-color-scheme: dark)").matches)
      change(m as Partial<DeskState>)
    }
  }
  const theme = state.theme === "auto" ? "auto" : dark ? "dark" : "light"
  return (
    <>
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <select className="ctl" aria-label="Situation" value={at} onChange={(e) => { clearTimeout(later.current); setAt(e.target.value); setState((s) => ({ ...START, theme: s.theme, pill: s.pill, problem: null, ...SITUATIONS[e.target.value] })) }}>{Object.keys(SITUATIONS).map((s) => <option key={s}>{s}</option>)}</select>
        <button className="ctl" aria-pressed={narrow} onClick={() => setNarrow(!narrow)}>Smallest window</button>
      </div>
      {pill && <div className="wall mb-3 rounded-xl p-4" id="window-pill">{pill.ask ? <Sova mark="idle" line="Put files back" ask={pill.ask} onAnswer={() => setPill(null)} />
        : <Surface><div className="sova-pill"><WriteBox key={pill.words} focus label="What should SOVA do?" start={pill.words} onDone={() => setPill(null)} /><button type="button" className="sova-button stop" aria-label="Close" onClick={() => setPill(null)} /></div></Surface>}</div>}
      <div id="window" className="frame" style={{ width: narrow ? 420 : 720 }}><Desk state={{ ...state, theme, colour }} history={at.startsWith("First") ? { query: "", found: 0, entries: [], picks: [] } : at.startsWith("Very") ? { ...memory.state, found: 1234567, entries: [{ id: 99, time: new Date(2019, 8, 25, 23, 59).toISOString(), said: `find ${LONG.repeat(3)}`, did: `Now at ${LONG.repeat(3)}`, names: [LONG.repeat(4), `${LONG} → ${LONG}`], outcome: "interrupted", undo: true }, ...memory.state.entries] } : memory.state} send={send} /></div>
    </>
  )
}

function ThinkingDemo() {
  const [line, setLine] = useState<string | null>(null), run = useRef(0), said = "Sort my receipts by shop"
  useEffect(() => () => { run.current++ }, [])
  const start = async () => {
    const id = ++run.current
    for (const l of [said, "Reading 4 of 19", "Reading 17 of 19", null]) { setLine(l); await wait(1500); if (id !== run.current) return }
  }
  const stop = () => { run.current++; setLine(null) }
  return (
    <div className="wall flex flex-col items-center gap-6 rounded-xl p-8" style={{ minHeight: 220 }}>
      <Sova mark={line === null ? "idle" : "thinking"} line={line ?? "Ready"} said={said} onStop={line === null ? undefined : stop} />
      <button className="ctl" onClick={() => (line === null ? void start() : stop())}>{line === null ? "Let SOVA think" : "Stop"}</button>
    </div>
  )
}
const Head = ({ id, name, href, by, changed }: { id: string; name: string; href: string; by: string; changed: string }) => (
  <div id={id} className="mt-14 mb-3">
    <h2 className="text-xl font-semibold">{name}</h2>
    <p className="text-muted-foreground max-w-prose">By <a className="underline underline-offset-3" href={href} target="_blank" rel="noopener noreferrer">{by}</a>, MIT licence. {changed}</p>
  </div>
)
const Pair = ({ raw, styled }: { raw: React.ReactNode; styled: React.ReactNode }) => (
  <div className="pair"><section className="cell"><h3>Raw</h3><div>{raw}</div></section><section className="cell"><h3>Styled for SOVA</h3><div className="wall">{styled}</div></section></div>
)

function Page() {
  const [dark, setDark] = useState(() => matchMedia("(prefers-color-scheme: dark)").matches)
  const [orb, setOrb] = useState<VoiceOrbState>("listening")
  const [open, setOpen] = useState(false)
  const [round, setRound] = useState(0)
  const [hold, setHold] = useState(true)
  const [said, setSaid] = useState("")
  const [colour, setColour] = useState<DeskState["colour"]>("grey")
  useEffect(() => { document.documentElement.classList.toggle("dark", dark); document.documentElement.dataset.colour = colour }, [dark, colour])
  const again = () => { setRound(round + 1); setSaid("") }
  return (
    <main className="mx-auto max-w-[1400px] px-4 py-6 text-[15px]">
      <div className="flex flex-wrap items-center gap-2"><h1 className="mr-auto text-2xl font-semibold">Approved components, raw and styled</h1><select className="ctl" aria-label="Colour" value={colour} onChange={(e) => setColour(e.target.value as DeskState["colour"])}>{Object.entries(COLOURS).map(([id, [, name]]) => <option key={id} value={id}>{name}</option>)}</select><button className="ctl" onClick={() => setDark(!dark)}>Light / dark</button></div>
      <p className="text-muted-foreground mt-2 max-w-prose">The raw side is the author's code, unchanged. Voice and tasks are simulated.</p>

      <div id="logo" className="mt-14 mb-3"><h2 className="text-xl font-semibold">Logo</h2><p className="text-muted-foreground max-w-prose">Two panes of glass that watch: &quot;sova&quot; means owl. Only the glass takes the colour from Style. Small sizes have a heavier line, so they stay clear.</p></div>
      <div className="wall flex flex-wrap items-center justify-center gap-x-14 gap-y-8 rounded-xl p-10">
        <div className="flex items-center gap-5"><Eyes still size={96} /><Word height={44} /></div>
        <div className="flex items-center gap-5"><Eyes still size={48} /><Eyes still size={32} line={4} /><Eyes still size={20} line={4.5} /><Eyes still size={16} line={5} /></div>
      </div>

      <Head id="orb" name="Voice mark" href="https://chatcn.dev/docs/components/voice-orb" by="chatcn, Voice Orb" changed="SOVA has its own eyes here now. The states are the same: they follow your mouse, widen while you talk, and read while SOVA works." />
      <div className="mb-3 flex flex-wrap gap-2">{(["idle", "listening", "thinking", "speaking", "muted", "error"] as const).map((s) => <button key={s} className="ctl" aria-pressed={s === orb} onClick={() => setOrb(s)}>{voiceOrbStateLabels[s]}</button>)}</div>
      <Pair raw={<VoiceOrb state={orb} simulate size="xl" />} styled={<Surface><div className="sova-pill" style={{ paddingRight: 14 }}><Mark state={orb} simulate /><span>{voiceOrbStateLabels[orb]}</span></div></Surface>} />

      <Head id="island" name="Pill that opens" href="https://beui.dev/components/blocks/dynamic-island" by="beUI, Dynamic Island" changed="Black becomes grey glass. The bounce and blur are gone, and it opens in 0.28 s, not 0.8 s." />
      <button className="ctl mb-3" onClick={() => setOpen(!open)}>{open ? "Close" : "Open"}</button>
      <Pair raw={<DynamicIsland view={open ? "more" : null} compact="Reading 16 files"><DynamicIslandView id="more"><div className="w-56 text-sm"><b>Moved 14 files</b><p>2 stayed where they were.</p></div></DynamicIslandView></DynamicIsland>}
        styled={<Surface><div className="sova-pill" style={{ paddingRight: 14 }}><Mark state={open ? "idle" : "thinking"} /><span>{open ? "Moved 14 files" : "Reading 16 files"}</span></div>{open && <div className="sova-card"><p>2 stayed where they were.</p></div>}</Surface>} />

      <Head id="approval" name="Approval card" href="https://ui.tinkererslabs.com" by="Tinkerers Labs, Tool Approval" changed="Plain words replace tool names. Red is gone. &quot;Always allow&quot; is gone too, so SOVA asks each time." />
      <div className="mb-3 flex flex-wrap items-center gap-2"><button className="ctl" aria-pressed={hold} onClick={() => { setHold(!hold); again() }}>Risky action</button><button className="ctl" onClick={again}>Reset</button><span role="status">{said}</span></div>
      <Pair raw={<ToolApproval key={`r${round}`} className="w-full max-w-[420px]" name="send_email" input={{ to: "Design team", attachment: "Monthly report.pdf" }} destructive={hold} onDecision={() => {}} />}
        styled={<Surface key={`s${round}`}><div style={{ paddingTop: 12 }}><Card ask={{ ...TASKS[1].ask!, hold, yes: hold ? "Hold to send" : "Send" }} onAnswer={(a) => setSaid(a ? "Approved" : "Cancelled")} /></div></Surface>} />

      <div id="all" className="mt-14 mb-3"><h2 className="text-xl font-semibold">All three together</h2><p className="text-muted-foreground max-w-prose">This is all SOVA puts on screen. Hold the button, then let go. Escape stops it.</p></div>
      <Together />

      <div id="thinking" className="mt-14 mb-3"><h2 className="text-xl font-semibold">Thinking frame</h2><p className="text-muted-foreground max-w-prose">A frame closes around what you asked while SOVA works on it, and fades when it is done. Your words stay inside it, and the top line says what is happening.</p></div>
      <ThinkingDemo />

      <div id="cursor" className="mt-14 mb-3"><h2 className="text-xl font-semibold">SOVA&apos;s own cursor</h2><p className="text-muted-foreground max-w-prose">It stays beside your mouse and flies to what SOVA uses. Only its glass takes the colour from Style; the corners stay black with a white rim. It is a drawing, so your own mouse stays free.</p></div>
      <Stage />

      <div id="app" className="mt-14 mb-3"><h2 className="text-xl font-semibold">The SOVA window</h2><p className="text-muted-foreground max-w-prose">Settings and Style are one page and the history is another, after the rules and colours of Nina. The colour you pick here also changes the pill above. Add a folder opens Windows&apos; own folder window in the app; here it adds an example.</p></div>
      <Window dark={dark} setDark={setDark} colour={colour} setColour={setColour} />
    </main>
  )
}
createRoot(document.getElementById("root")!).render(<Page />)
