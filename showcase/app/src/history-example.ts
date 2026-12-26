// A made-up history for the showcase pages.
import { useState } from "react"
import type { HistoryMessage, HistoryState } from "@/sova/memory"

const ago = (days: number, at: string) => { const d = new Date(Date.now() - days * 864e5); const [h, m] = at.split(":"); d.setHours(+h, +m, 0, 0); return d.toISOString() }
const E = (id: number, days: number, at: string, said: string, did: string, names: string[] = [], outcome = "done", undo = false) => ({ id, time: ago(days, at), said, did, names, outcome, undo })
export const START: HistoryState = { query: "", found: 0, picks: [{ id: 1, kind: "file", words: "budget", picked: "D:\\Documents\\Money\\household budget.xlsx" }, { id: 2, kind: "new spreadsheet", words: "", picked: "D:\\Documents" }], entries: [
  E(12, 0, "09:20", "read the warranty for the coffee machine", "Coffee machine warranty.pdf", ["Documents\\Flat\\Coffee machine warranty.pdf"]),
  E(11, 0, "08:55", "", "Filled in 3 boxes. SOVA has not sent it", ["bistro-lumiere.example"]),
  E(10, 1, "16:10", "find all receipts from November, sort them by shop and list the totals in Excel", "Done: 4 changes made and checked", ["Documents\\Receipts\\r01.pdf → Documents\\Receipts\\Ikea\\r01.pdf", "Documents\\Receipts\\r02.pdf → Documents\\Receipts\\Lidl\\r02.pdf", "Documents\\Receipts\\r03.pdf → Documents\\Receipts\\Lidl\\r03.pdf", "Documents\\Receipts\\Receipts November 2026.xlsx"], "done", true),
  E(9, 1, "11:30", "rename the gift list to Presents 2026", "Now at Documents\\Presents 2026.docx", ["Documents\\list.docx → Documents\\Presents 2026.docx"], "done", true),
  E(8, 1, "10:02", "email the budget to Priya", "SOVA cannot do that yet", [], "cannot"),
  E(7, 4, "14:15", "move the heating contract to the flat folder", "Nothing was changed", [], "declined"),
  E(6, 20, "11:11", "what are the opening hours on citylibrary.example", "From citylibrary.example", ["citylibrary.example"]),
  E(5, 23, "14:00", "", "Done in Calculator: 8 things", ["Calculator"]),
  E(4, 52, "10:12", "move the lease agreement to the flat folder", "Now at Documents\\Flat\\Lease agreement 2026.pdf", ["Documents\\Lease agreement 2026.pdf → Documents\\Flat\\Lease agreement 2026.pdf"], "done", true)] }

/** A stand-in for Python: the real search is SQLite's. */
export function useExample() {
  const [all, setAll] = useState(START), [query, setQuery] = useState("")
  const send = (m: HistoryMessage) => { setQuery(m.history); setAll((a) => m.forgetAll ? { ...a, entries: [], picks: [] } : { ...a, entries: a.entries.filter((e) => e.id !== m.forget), picks: a.picks.filter((p) => p.id !== m.unpick) }) }
  const words = query.toLowerCase().split(/\W+/).filter(Boolean)
  const entries = all.entries.filter((e) => !words.length || words.some((w) => `${e.said} ${e.did} ${e.names}`.toLowerCase().includes(w)))
  return { state: { ...all, query, entries, found: entries.length }, send }
}
