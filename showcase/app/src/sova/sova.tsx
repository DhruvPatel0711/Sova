// SOVA's whole interface: one pill that opens into one card.
// Adapted from Dynamic Island (beui.dev) and Tool Approval (ui.tinkererslabs.com), all MIT.
import { AnimatePresence, motion, useReducedMotion } from "motion/react"
import { type FormEvent, type ReactNode, useEffect, useId, useLayoutEffect, useRef, useState } from "react"
import type { VoiceOrbProps } from "@/raw/voice-orb"
import { Eyes } from "./eyes"
import { addPlace, changed, movedPlaces, partsOf, type Place, placesOf } from "./pasted"
import { Thinking } from "./thinking"
import "./palettes.css"
import "./sova.css"

export type Row = { name: string; to?: string; edit?: string; note?: string }
/** What the card can hold. It describes the shape of the data, never the task. */
export type Ask = {
  title: string; text?: string | null; rows?: Row[]; pick?: string[]; yes?: string; hold?: boolean
  /** Text from a file, a web page or an app. Always shown as not SOVA's own words. */
  quote?: string
  from?: "page" | "app"
  table?: string[][]
  /** SOVA asked something the user answers in words. The value is what the box starts with. */
  write?: string
  /** Rows are names and found values rather than changes. */
  facts?: boolean
  /** The page the values were read from, so the user can compare. */
  picture?: string | null
  /** Words on the button that says no. */
  no?: string
}
/** "yes", a picked option or typed words. Rows with `edit` give their values instead: that confirms values, never a change. */
export type Answer = string | { values: string[] }

const EASE = [0.16, 1, 0.3, 1] as const
const ROWS = 3

/** The glass surface. It glides to the size of whatever is inside. */
export function Surface({ children }: { children: ReactNode }) {
  const inner = useRef<HTMLDivElement>(null)
  const [size, setSize] = useState<{ width: number; height: number }>()
  const reduce = useReducedMotion()
  useLayoutEffect(() => {
    const el = inner.current!
    const measure = () => setSize({ width: el.offsetWidth, height: el.offsetHeight })
    measure()
    const seen = new ResizeObserver(measure)
    seen.observe(el)
    return () => seen.disconnect()
  }, [])
  return (
    <div className="sova-space">
    <motion.div className="sova sova-glass" style={{ display: "flex", justifyContent: "center", alignItems: "flex-start" }}
      initial={false} animate={size} transition={reduce ? { duration: 0 } : { duration: 0.28, ease: EASE }}>
      <div ref={inner} style={{ width: "max-content", maxWidth: "min(420px, 100cqw)", flex: "none" }}>{children}</div>
    </motion.div>
    </div>
  )
}

/** For actions that reach other people or are hard to undo. A click without a pointer (screen readers) asks twice instead. */
export function HoldButton({ label, onDone, ms = 1200 }: { label: string; onDone: () => void; ms?: number }) {
  const [phase, setPhase] = useState<"idle" | "holding" | "armed">("idle")
  const fill = useRef<HTMLElement>(null)
  const frame = useRef(0)
  const timer = useRef(0)
  const key = useRef("")
  const keyUp = useRef(-Infinity)
  const clear = () => { cancelAnimationFrame(frame.current); clearTimeout(timer.current); if (fill.current) fill.current.style.transform = "scaleX(0)" }
  const cancel = () => { if (phase === "holding") { clear(); setPhase("idle") } }
  useEffect(() => clear, [])
  const begin = () => {
    clear(); setPhase("holding")
    const start = performance.now()
    const tick = (now: number) => {
      const done = Math.min((now - start) / ms, 1)
      if (fill.current) fill.current.style.transform = `scaleX(${done})`
      if (done < 1) frame.current = requestAnimationFrame(tick)
      else { setPhase("idle"); onDone() }
    }
    frame.current = requestAnimationFrame(tick)
  }
  return (
    <button type="button" className="sova-button main sova-hold"
      onPointerDown={(e) => { if (e.button === 0) { e.currentTarget.setPointerCapture(e.pointerId); begin() } }}
      onPointerUp={cancel} onPointerCancel={cancel} onLostPointerCapture={cancel} onContextMenu={(e) => e.preventDefault()}
      onBlur={() => { key.current = ""; cancel() }}
      onKeyDown={(e) => { if (e.key !== "Enter" && e.key !== " ") return; e.preventDefault(); if (!e.repeat && !key.current) { key.current = e.key; begin() } }}
      onKeyUp={(e) => { if (e.key !== key.current) return; e.preventDefault(); key.current = ""; keyUp.current = performance.now(); cancel() }}
      onClick={(e) => {
        if (e.detail !== 0 || key.current || performance.now() - keyUp.current < 400) return
        if (phase === "armed") { clear(); onDone() }
        else { setPhase("armed"); timer.current = window.setTimeout(() => setPhase("idle"), 5000) }
      }}>
      <i ref={fill} aria-hidden="true" style={{ transform: "scaleX(0)" }} />
      {phase === "armed" ? "Press again to confirm" : phase === "holding" ? "Keep holding" : label}
    </button>
  )
}

/** One decision, correction or answer. `onAnswer(undefined)` means the user said no. */
export function Card({ ask, onAnswer }: { ask: Ask; onAnswer: (a?: Answer, parts?: string[]) => void }) {
  const [more, setAll] = useState(false)
  const id = useId()
  const body = useRef<HTMLDivElement>(null)
  const title = useRef<HTMLHeadingElement>(null)
  // Focus the title, not a button, so a stray Enter approves nothing.
  useEffect(() => title.current?.focus({ preventScroll: true }), [])
  const rows = ask.rows ?? []
  const editing = rows.some((r) => r.edit !== undefined)
  const all = more || editing // every value to check is in sight
  const yes = () => onAnswer(editing ? { values: Array.from(body.current!.querySelectorAll("input"), (i) => i.value) } : "yes")
  const [head, ...cells] = ask.table ?? [[]]
  const hidden = Math.max(rows.length - ROWS, 0) + Math.max(cells.length - ROWS, 0)
  const cut = <T,>(list: T[]) => (all ? list : list.slice(0, ROWS))
  return (
    <div className="sova-card" role="group" aria-labelledby={id}>
      <h2 id={id} ref={title} tabIndex={-1}>{ask.title}</h2>
      {ask.text && <p>{ask.text}</p>}
      {ask.picture && <div className="sova-page" tabIndex={0} role="region" aria-label="The page"><img src={ask.picture} alt="The page these values were read from" /></div>}
      {(rows.length > 0 || ask.quote !== undefined || ask.table) && (
        <div ref={body} className={ask.picture ? "sova-body under-page" : "sova-body"} tabIndex={all || ask.quote !== undefined ? 0 : undefined} role={all || ask.quote !== undefined ? "region" : undefined} aria-labelledby={id}>
          {cut(rows).map((r, i) => r.edit === undefined
            ? <div className="sova-row" key={i}>{ask.facts ? <><small>{r.name}</small>{r.to}</> : <>{r.name}{r.to && <small>to {r.to}</small>}</>}{r.note && <small>{r.note}</small>}</div>
            : <label className="sova-row edit" key={i}>{r.name}<input defaultValue={r.edit} maxLength={200} spellCheck={false} autoComplete="off" />{r.note && <small>{r.note}</small>}</label>)}
          {ask.table && <table><thead><tr>{head.map((c, i) => <th key={i}>{c}</th>)}</tr></thead><tbody>{cut(cells).map((r, i) => <tr key={i}>{r.map((c, j) => <td key={j}>{c}</td>)}</tr>)}</tbody></table>}
          {ask.quote !== undefined && <figure><figcaption>Text from the {ask.from ?? "file"}, not from SOVA</figcaption><blockquote>{ask.quote}</blockquote></figure>}
        </div>
      )}
      {!all && hidden > 0 && <button type="button" className="sova-button more" onClick={() => { setAll(true); title.current?.focus() }}>Show {hidden} more</button>}
      {ask.pick?.map((p) => <button type="button" className="sova-button pick" key={p} onClick={() => onAnswer(p)}>{p}</button>)}
      {ask.write !== undefined ? <WriteBox label={ask.title} start={ask.write} onDone={onAnswer} /> : !ask.pick && (
        <div className="sova-actions">
          {ask.yes && (ask.hold ? <HoldButton label={ask.yes} onDone={yes} /> : <button type="button" className="sova-button main" onClick={yes}>{ask.yes}</button>)}
          <button type="button" className="sova-button" onClick={() => onAnswer()}>{ask.no ?? (ask.yes ? "Cancel" : "Close")}</button>
        </div>
      )}
    </div>
  )
}

/** Typed words. The box grows with them, so that a long request stays in sight. Enter sends them, the same as speaking them. `onDone` also gets them in parts: typed, pasted, typed and so on,
    because SOVA does not follow orders in text that came from somewhere else. */
export function WriteBox({ label, start = "", parts, onDone, focus }: { label: string; start?: string; parts?: string[]; onDone: (text: string, parts: string[]) => void; focus?: boolean }) {
  const box = useRef<HTMLTextAreaElement>(null)
  const pasted = useRef<{ old: string; at: Place[]; cut: Place }>(undefined)
  pasted.current ??= { old: start, at: placesOf(parts ?? [start]), cut: [0, 0] }
  const input = (e: FormEvent<HTMLTextAreaElement>) => {
    const el = e.currentTarget, how = (e.nativeEvent as InputEvent).inputType, p = pasted.current!
    p.at = movedPlaces(p.at, how === "insertText" || how === "insertFromPaste" ? p.cut : changed(p.old, el.value), el.value.length - p.old.length)
    // A paste ends at the cursor. Dropped text is selected.
    if (how === "insertFromPaste") p.at = addPlace(p.at, [p.cut[0], el.selectionEnd ?? el.value.length])
    if (how === "insertFromDrop") p.at = addPlace(p.at, [el.selectionStart ?? 0, el.selectionEnd ?? el.value.length])
    p.old = el.value
  }
  useEffect(() => {
    const go = () => box.current?.focus()
    if (focus) { go(); box.current?.select() }
    const el = box.current!, before = () => { pasted.current!.cut = [el.selectionStart ?? 0, el.selectionEnd ?? 0] } // React has no such event for every edit
    el.addEventListener("beforeinput", before)
    addEventListener("focus", go) // the window was given the keyboard
    return () => { removeEventListener("focus", go); el.removeEventListener("beforeinput", before) }
  }, [focus])
  return <textarea ref={box} rows={1} aria-label={label} placeholder="Type here, then Enter" defaultValue={start} maxLength={1500} spellCheck={false} autoComplete="off"
    onInput={input}
    onKeyDown={(e) => {
      if (e.key !== "Enter" || e.nativeEvent.isComposing) return
      e.preventDefault()
      const line = (t: string) => t.replace(/\s*\n\s*/g, " "), v = e.currentTarget.value // a request is one line, also when several were pasted
      if (v.trim()) onDone(line(v.trim()), partsOf(v, pasted.current!.at).map(line))
    }} />
}

export function Mark(props: Pick<VoiceOrbProps, "state" | "level" | "simulate">) {
  return <Eyes {...props} />
}

type PillProps = { mark: VoiceOrbProps["state"]; level?: VoiceOrbProps["level"]; line: ReactNode; said?: string; onLine?: () => void; onUndo?: () => void; onStop?: () => void }

/** The one line that is always there. With `onLine` the line can be pressed, to correct what was heard.
    While SOVA works on what the user `said`, those words stay, and a frame around them says what is happening. */
export function Pill({ mark, level, line, said, onLine, onUndo, onStop }: PillProps) {
  const works = mark === "thinking" && !!said, words = works ? said : line
  return (
    <Thinking line={works ? (line === said ? "Thinking" : line) : null}>
      <div className="sova-pill">
        {!works && <Mark state={mark} level={level} simulate={level === undefined} />}
        {onLine ? <button type="button" className="sova-line" title="Correct this" onClick={onLine}><span role={works ? undefined : "status"}>{words}</span></button> : <span role={works ? undefined : "status"}>{words}</span>}
        {onUndo && <button type="button" className="sova-button" onClick={onUndo}>Undo</button>}
        {onStop && <button type="button" className="sova-button stop" aria-label="Stop" onClick={onStop} />}
      </div>
    </Thinking>
  )
}

/** Everything SOVA shows. Render nothing when it has nothing to say. */
export function Sova({ ask, onAnswer, ...pill }: PillProps & { ask?: Ask; onAnswer?: (a?: Answer) => void }) {
  const reduce = useReducedMotion()
  return (
    <Surface>
      <Pill {...pill} />
      <AnimatePresence mode="popLayout" initial={false}>
        {ask && (
          <motion.div key={ask.title} initial={{ opacity: 0, y: reduce ? 0 : -6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, transition: { duration: 0.08 } }} transition={{ duration: 0.2, ease: EASE }}>
            <Card ask={ask} onAnswer={onAnswer ?? (() => {})} />
          </motion.div>
        )}
      </AnimatePresence>
    </Surface>
  )
}
