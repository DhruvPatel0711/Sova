// A made-up SOVA window for the showcase pages. Python is simulated here: Run takes a moment, and Add a folder adds an example.
import { useEffect, useRef, useState } from "react"
import type { DeskMessage, DeskState } from "@/sova/desk"
import type { HistoryMessage, HistoryState } from "@/sova/memory"
import type { Ask } from "@/sova/sova"
import { useExample } from "./history-example"

export const LONG = "a_file_with_an_extremely_long_name_that_never_seems_to_end_and_has_no_spaces_v12_final.docx"
const FOLDERS = ["D:\\Documents\\Invoices", "D:\\Photos"].map((path) => ({ path, missing: false }))
const need = (by: string, more: Partial<DeskState["needs"]["requests"]> = {}) => ({ by, key: "", model: "", voice: "", using: "", missing: "", tested: false, ...more })
const START: DeskState = { status: "off", folders: FOLDERS, shortcut: "ctrl+shift+space", microphone: "", microphones: ["Microphone Array", "USB headset"], model: "", models: ["qwen3:4b-instruct", "qwen2.5-coder:7b"], theme: "auto", colour: "grey", pill: "glass", cursor: "on", spoken: "off", mode: "ask", online: "on", full: false, agreed: true, answered: true, needs: { requests: need("online", { tested: true }), speech: need("local"), spoken: need("off"), pictures: need("local"), windows: need("off") }, calls: { all: 42, old: 30 }, browsed: true, keys: [{ name: "Google Gemini", host: "generativelanguage.googleapis.com", day: 60 }, { name: "Groq", host: "api.groq.com", day: 100 }], companies: ["Google Gemini", "OpenAI", "Groq", "Mistral", "OpenRouter", "Claude"], apps: ["Notepad", "Calculator", "Clock"].map((name) => ({ id: name, name })), more: ["Paint", "Snipping Tool"].map((name) => ({ id: name, name })) }
const SITUATIONS: Record<string, Partial<DeskState>> = {
  "Ready to run": {}, "First start, privacy page": { folders: [], answered: false, agreed: false, keys: [] }, "First start, no folders": { folders: [] },
  "This PC only": { agreed: false }, "No key yet": { keys: [], needs: { ...START.needs, requests: need("online", { missing: "There is no key for Google Gemini yet. Add one under Keys" }) } }, "Everything online": { needs: { requests: need("online", { tested: true, check: { good: true, text: "It answers in the right form" } }), speech: need("online", { key: "Groq", model: "whisper-large-v3-turbo", check: "busy" }), spoken: need("online", { key: "Groq", model: "orpheus", missing: "Type the name of the voice" }), pictures: need("online", { key: "Google Gemini", model: "gemini-3.5-flash-lite", check: { good: false, text: "Google Gemini did not accept the key" } }), windows: need("online", { key: "Groq", model: "qwen/qwen3.8-27b" }) } }, "Full control is on": { status: "on", full: true },
  "Shortcut in use": { status: "on", problem: "Another program already uses this shortcut. Stop SOVA, choose another one, then run it again." },
  "Ollama is off": { status: "on", problem: "Ollama is not running, so SOVA cannot understand a request. Start Ollama from the Start menu, or choose an online model." },
  "No model yet": { status: "on", agreed: false, keys: [], problem: "SOVA cannot understand a request yet. Add a key of your own for an online model under Keys, or open \"Finish setting up SOVA\" in the Start menu to download the model for this computer." },
  "Folder is gone": { folders: [...FOLDERS, { path: "E:\\Backup", missing: true }], problem: "Allowed folder does not exist: E:\\Backup" },
  "Settings file is broken": { folders: [], problem: "Cannot read D:\\Home\\.sova\\config.toml: Invalid value (at line 2, column 11)" },
  "SOVA is on": { status: "on" }, "Model is gone": { model: "old-model:7b" },
  "Very long names": { folders: Array.from({ length: 6 }, (_, i) => ({ path: `D:\\Work\\${i ? `Folder ${i}` : LONG.repeat(2)}`, missing: false })), shortcut: "ctrl+alt+shift+win+space", microphone: "Microphone that was unplugged a long time ago (High Definition Audio)", more: Array.from({ length: 140 }, (_, i) => ({ id: `a${i}`, name: i ? `App number ${i}` : LONG })), keys: [{ name: "My second key for voice (work, 2026-27)", host: `${"very-long-company-name".repeat(3)}.example.com`, day: null }, { name: "K", host: "localhost", day: 100_000 }], needs: { ...START.needs, speech: need("online", { key: "My second key for voice (work, 2026-27)", model: LONG }) } },
}


export type Look = { dark: boolean; setDark: (d: boolean) => void; colour: DeskState["colour"]; setColour: (c: DeskState["colour"]) => void }
export function useDesk({ dark, setDark, colour, setColour }: Look) {
  const [state, setState] = useState(START)
  const [at, setAt] = useState("Ready to run")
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
  const show = (name: string) => { clearTimeout(later.current); setAt(name); setState((s) => ({ ...START, theme: s.theme, pill: s.pill, problem: null, ...SITUATIONS[name] })) }
  const history: HistoryState = at.startsWith("First") ? { query: "", found: 0, entries: [], picks: [] } : at.startsWith("Very") ? { ...memory.state, found: 1234567, entries: [{ id: 99, time: new Date(2019, 8, 25, 23, 59).toISOString(), said: `find ${LONG.repeat(3)}`, did: `Now at ${LONG.repeat(3)}`, names: [LONG.repeat(4), `${LONG} → ${LONG}`], outcome: "interrupted", undo: true }, ...memory.state.entries] } : memory.state
  return { state: { ...state, theme, colour } as DeskState, history, send, at, show, situations: Object.keys(SITUATIONS), pill, setPill }
}
