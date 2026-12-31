// Candidates for own keys, the privacy page and the mode without cards, for the user to pick from. Made-up data only; nothing here is connected to SOVA.
import { AlertDialog } from "radix-ui"
import { type CSSProperties, type ReactNode, useEffect, useRef, useState } from "react"
import { createRoot } from "react-dom/client"
import "./index.css"
import "./approved.css"
import "@/sova/desk.css"
import "./milestone-9-keys.css"
import HoldButton from "@/bits/HoldButton"
import Stepper, { Step } from "@/bits/Stepper"
import * as AD from "@/components/ui/alert-dialog"
import { Button } from "@/components/ui/button"
import * as CO from "@/components/ui/collapsible"
import { Field, FieldDescription, FieldLabel } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { COLOURS, Logo } from "@/sova/desk"
import { type Part, PRIVACY, RULES } from "@/sova/privacy"

const PATHS = { down: "M7 10l5 5 5-5", key: "M12 12a4 4 0 1 0-8 0 4 4 0 0 0 8 0zM12 12h9M17 12v3.5M20.5 12v2.5", alert: "M12 7v6M12 16.6v.1M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18z", tick: "M5 12.5l4.5 4.5L19 7", plus: "M12 5v14M5 12h14", close: "M6 6l12 12M18 6L6 18" }
const Icon = ({ name }: { name: keyof typeof PATHS }) => <svg className="desk-icon" viewBox="0 0 24 24" aria-hidden="true"><path d={PATHS[name]} /></svg>

function Segments({ name, options, value, onChange }: { name: string; options: string[]; value: string; onChange: (v: string) => void }) {
  return <div className="desk-segments" role="radiogroup" aria-label={name.split("|")[0]} style={{ "--n": options.length, "--at": options.indexOf(value) } as CSSProperties}>
    {options.map((v) => <label key={v}><input type="radio" name={name} checked={v === value} onChange={() => onChange(v)} />{v}</label>)}</div>
}
/** The SOVA window around a part. */
const Frame = ({ title, about, foot, children }: { title: string; about: string; foot?: ReactNode; children: ReactNode }) => (
  <div className="frame key-frame"><div className="desk">
    <header className="desk-bar"><div><Logo /><div className="desk-status"><h1>{title}</h1><p>{about}</p></div></div></header>
    <main className="desk-main">{children}</main>
    {foot && <footer className="key-foot"><div>{foot}</div></footer>}
  </div></div>
)

// --- 1. the privacy page ---------------------------------------------------------
const Lines = ({ part }: { part: Part }) => <div className="desk-group">{part.lines.map((l) => (
  <div className="desk-row" key={l.what}><div className="desk-name"><h3>{l.strong && <Icon name="alert" />}{l.what}</h3><small data-strong={l.strong || undefined}>{l.more}</small></div></div>))}</div>

function Privacy({ look }: { look: "all" | "fold" | "steps" }) {
  const [said, setSaid] = useState(""), [at, setAt] = useState(0), top = useRef<HTMLHeadingElement>(null)
  const last = look !== "steps" || at === PRIVACY.length - 1
  const go = (n: number) => { setAt(n); top.current?.focus() }
  const foot = said ? <><p role="status">{said}</p><button type="button" onClick={() => { setSaid(""); setAt(0) }}>Show it again</button></> : <>
    {look === "steps" && at > 0 && <button type="button" onClick={() => go(at - 1)}>Back</button>}
    <button type="button" onClick={() => setSaid("SOVA works on this PC only. You can agree later in Settings.")}>Use SOVA on this PC only</button>
    {last ? <button type="button" className="key-main" onClick={() => setSaid("Agreed. You can take it back in Settings.")}>I agree</button> : <button type="button" className="key-main" onClick={() => go(at + 1)}>Next</button>}</>
  return (
    <Frame title="Your privacy" about="Read this once. It stays in Settings." foot={foot}>
      {look === "all" && PRIVACY.map((p) => <section key={p.title}><h2>{p.title}</h2><p>{p.short}</p><Lines part={p} /></section>)}
      {look === "fold" && <div className="key-folds">{PRIVACY.map((p, i) => <details key={p.title} className="desk-group" open={i === 0}><summary><span className="desk-name"><h2>{p.title}</h2><small>{p.short}</small></span><Icon name="down" /></summary><Lines part={p} /></details>)}</div>}
      {look === "steps" && <section><p className="key-count">{at + 1} of {PRIVACY.length}</p><h2 ref={top} tabIndex={-1}>{PRIVACY[at].title}</h2><p>{PRIVACY[at].short}</p><Lines part={PRIVACY[at]} /></section>}
      <p className="key-quiet">{RULES}</p>
    </Frame>
  )
}

// --- 2. a choice for each need, and 3. adding a key ---------------------------------
type Need = { name: string; about: string; here: string; choices: string[] }
const NEEDS: Need[] = [
  { name: "Requests", about: "Understanding what you want.", here: "qwen3:4b-instruct is here. It is slower and makes more mistakes.", choices: ["This PC", "Online", "Off"] },
  { name: "Speech to text", about: "Your voice becomes words.", here: "Parakeet is not here yet (0.7 GB).", choices: ["This PC", "Online", "Off"] },
  { name: "Spoken replies", about: "SOVA reads its answers aloud.", here: "The Windows voice.", choices: ["Windows", "Online", "Off"] },
  { name: "Pictures and screen", about: "Questions about what can be seen.", here: "The picture model is not here yet (3.3 GB).", choices: ["This PC", "Online", "Off"] },
]
const COMPANIES = ["Google Gemini", "OpenAI", "Groq", "Mistral", "OpenRouter", "Claude", "Other"]
type Key = { name: string; company: string }
const KEYS: Key[] = [{ name: "Google Gemini", company: "Google Gemini" }]

/** The words of a key are never shown again, so the box is empty after saving. */
function KeyForm({ onSave, onCancel }: { onSave: (k: Key) => void; onCancel: () => void }) {
  const [company, setCompany] = useState("Groq"), [name, setName] = useState(""), [key, setKey] = useState(""), [address, setAddress] = useState(""), [wrong, setWrong] = useState("")
  const save = () => !key.trim() ? setWrong("Paste the key first.") : company === "Other" && !address.startsWith("https://") ? setWrong("The address must start with https://") : onSave({ name: name.trim() || company, company })
  return (
    <form className="key-form" onSubmit={(e) => { e.preventDefault(); save() }}>
      <label>Company<select value={company} onChange={(e) => setCompany(e.target.value)}>{COMPANIES.map((c) => <option key={c}>{c}</option>)}</select></label>
      {company === "Other" && <label>Address<input value={address} onChange={(e) => setAddress(e.target.value)} placeholder="https://api.example.com/v1" spellCheck={false} /><small>It must speak the OpenAI format.</small></label>}
      <label>Key<input type="password" value={key} onChange={(e) => { setKey(e.target.value); setWrong("") }} autoComplete="off" spellCheck={false} aria-describedby="key-wrong" /><small>Windows keeps it. SOVA never shows it again and sends it only to this company.</small></label>
      <label>Name, if you like<input value={name} onChange={(e) => setName(e.target.value)} placeholder={company} maxLength={40} /><small>For voice we recommend a key of its own. You see its cost apart, and can remove it alone.</small></label>
      <p id="key-wrong" role="alert" className="key-wrong">{wrong && <><Icon name="alert" />{wrong}</>}</p>
      <div className="key-buttons"><button type="button" onClick={onCancel}>Cancel</button><button type="submit" className="key-main">Save the key</button></div>
    </form>
  )
}

function Needs({ look, add }: { look: "rows" | "open" | "table"; add: "place" | "window" }) {
  const [set, setSet] = useState<Record<string, string>>({ Requests: "Online", "Speech to text": "This PC", "Spoken replies": "Off", "Pictures and screen": "Off" })
  const [keys, setKeys] = useState(KEYS), [used, setUsed] = useState<Record<string, string>>({ Requests: "Google Gemini" }), [open, setOpen] = useState(""), [adding, setAdding] = useState(false)
  const id = `${look}-${add}`
  const now = (n: Need) => set[n.name] === "Online" ? (used[n.name] ? `Online: ${used[n.name]}` : "Online, but no key yet") : set[n.name]
  const which = (n: Need) => set[n.name] === "Online" ? <div className="key-with">
    <label>Key<select value={used[n.name] ?? ""} onChange={(e) => setUsed({ ...used, [n.name]: e.target.value })}><option value="">Choose a key</option>{keys.map((k) => <option key={k.name}>{k.name}</option>)}</select></label>
    <label>Model<input defaultValue={n.name === "Requests" ? "gemini-3.5-flash-lite" : ""} placeholder="Model name" spellCheck={false} /></label>
    <small>{n.name === "Requests" && used[n.name] === "Google Gemini" ? "Tested with SOVA: 20 of 20 requests right." : "Not tested with SOVA."}</small></div> : <small>{set[n.name] === "Off" ? "SOVA cannot do this now." : n.here}</small>
  const choose = (n: Need) => <Segments name={`${n.name}|${id}`} options={n.choices} value={set[n.name]} onChange={(v) => setSet({ ...set, [n.name]: v })} />
  const form = <KeyForm onCancel={() => setAdding(false)} onSave={(k) => { setKeys([...keys.filter((x) => x.name !== k.name), k]); setAdding(false) }} />
  return (
    <Frame title="SOVA is off" about="Changes are saved at once.">
      <section><h2>What answers</h2><p>For each need: this PC, or a company you choose.</p>
        <div className="desk-group">{NEEDS.map((n) => look === "rows" ? (
          <div className="desk-row" key={n.name}><div className="desk-name"><h3>{n.name}</h3><small>{n.about}</small></div>{choose(n)}<div className="key-more">{which(n)}</div></div>
        ) : look === "open" ? (
          <div key={n.name} className="key-need"><button type="button" className="key-line" aria-expanded={open === n.name} onClick={() => setOpen(open === n.name ? "" : n.name)}><span className="desk-name"><b>{n.name}</b><small>{n.about}</small></span><span className="key-now">{now(n)}</span><Icon name="down" /></button>
            {open === n.name && <div className="key-inside">{choose(n)}{which(n)}</div>}</div>
        ) : (
          <label className="desk-row" key={n.name}><span className="desk-name"><h3>{n.name}</h3><small>{set[n.name] === "Off" ? "SOVA cannot do this now." : set[n.name] === "Online" ? (n.name === "Requests" ? "Tested with SOVA." : "Not tested with SOVA.") : n.here}</small></span>
            <select value={set[n.name] === "Online" ? `k:${used[n.name] ?? ""}` : set[n.name]} onChange={(e) => { const v = e.target.value; if (v.startsWith("k:")) { setSet({ ...set, [n.name]: "Online" }); setUsed({ ...used, [n.name]: v.slice(2) }) } else setSet({ ...set, [n.name]: v }) }}>
              {n.choices.filter((c) => c !== "Online").map((c) => <option key={c}>{c}</option>)}{keys.map((k) => <option key={k.name} value={`k:${k.name}`}>Online: {k.name}</option>)}</select></label>))}</div></section>
      <section><h2>Your keys</h2><p>One key can serve several needs.</p>
        <div className="desk-group"><ul className="key-list">{keys.map((k) => <li key={k.name}><Icon name="key" /><span>{k.name}<small>{k.name === k.company ? "Saved" : `${k.company}, saved`}</small></span>
          <button type="button" className="desk-remove" title="Remove this key" aria-label={`Remove the key ${k.name}`} onClick={() => { setKeys(keys.filter((x) => x !== k)); setUsed(Object.fromEntries(Object.entries(used).filter(([, v]) => v !== k.name))) }}><Icon name="close" /></button></li>)}</ul>
          <div className="key-add">{add === "place" && adding ? form : <button type="button" onClick={() => setAdding(true)}><Icon name="plus" />Add a key</button>}</div></div></section>
      {add === "window" && <AlertDialog.Root open={adding} onOpenChange={setAdding}><AlertDialog.Portal><AlertDialog.Overlay className="key-shade" /><AlertDialog.Content className="desk key-dialog"><AlertDialog.Title asChild><h2>Add a key</h2></AlertDialog.Title><AlertDialog.Description className="key-quiet">From the company's own website.</AlertDialog.Description>{form}</AlertDialog.Content></AlertDialog.Portal></AlertDialog.Root>}
    </Frame>
  )
}

/** Part 3 alone, so that both ways stand side by side. */
function AddKey({ where }: { where: "place" | "window" }) {
  const [keys, setKeys] = useState(KEYS), [adding, setAdding] = useState(false)
  const form = <KeyForm onCancel={() => setAdding(false)} onSave={(k) => { setKeys([...keys.filter((x) => x.name !== k.name), k]); setAdding(false) }} />
  return (
    <Frame title="SOVA is off" about="Changes are saved at once.">
      <section><h2>Your keys</h2><p>One key can serve several needs.</p><div className="desk-group">
        <ul className="key-list">{keys.map((k) => <li key={k.name}><Icon name="key" /><span>{k.name}<small>Saved</small></span></li>)}</ul>
        <div className="key-add">{where === "place" && adding ? form : <button type="button" onClick={() => setAdding(true)}><Icon name="plus" />Add a key</button>}</div></div></section>
      {where === "window" && <AlertDialog.Root open={adding} onOpenChange={setAdding}><AlertDialog.Portal><AlertDialog.Overlay className="key-shade" /><AlertDialog.Content className="desk key-dialog"><AlertDialog.Title asChild><h2>Add a key</h2></AlertDialog.Title><AlertDialog.Description className="key-quiet">From the company's own website.</AlertDialog.Description>{form}</AlertDialog.Content></AlertDialog.Portal></AlertDialog.Root>}
    </Frame>
  )
}

// --- 4. the mode without cards -----------------------------------------------------
const RISK = "SOVA will delete, overwrite and send without asking you. A text in a document, a web page or a window could mislead it into doing that. Some of it cannot be undone."
/** Press and hold, as on the pill's card for sending. Letting go early does nothing. */
function Hold({ children, onDone }: { children: ReactNode; onDone: () => void }) {
  const timer = useRef(0), [held, setHeld] = useState(false)
  const start = () => { if (held) return; setHeld(true); timer.current = window.setTimeout(() => { setHeld(false); onDone() }, 1000) }
  const stop = () => { clearTimeout(timer.current); setHeld(false) }
  useEffect(() => () => clearTimeout(timer.current), [])
  return <button type="button" className="key-main key-hold" data-held={held || undefined} onPointerDown={start} onPointerUp={stop} onPointerLeave={stop} onKeyDown={(e) => (e.key === " " || e.key === "Enter") && start()} onKeyUp={stop} onBlur={stop}><span>{children}</span></button>
}
function Full({ look }: { look: "place" | "window" | "hold" }) {
  const [mode, setMode] = useState("Ask"), [ask, setAsk] = useState(false), keep = useRef<HTMLButtonElement>(null)
  const pick = (v: string) => v === "Full control" ? mode !== v && setAsk(true) : (setMode(v), setAsk(false))
  const yes = () => { setMode("Full control"); setAsk(false) }
  useEffect(() => { if (ask && look !== "window") keep.current?.focus() }, [ask, look])
  const cancel = <button type="button" ref={keep} onClick={() => setAsk(false)}>Cancel</button>
  return (
    <Frame title={mode === "Full control" ? "SOVA is on, Full control" : "SOVA is off"} about={mode === "Full control" ? "It asks for nothing. Goes off when SOVA stops." : "Press Run to use it."}>
      <section><h2>Settings</h2><div className="desk-group"><div className="desk-row"><div className="desk-name"><h3>Before a change</h3><small>{mode === "Ask" ? "SOVA shows what it will do and waits for your click." : mode === "Auto" ? "SOVA does it at once. It still asks before it deletes, overwrites or sends." : "SOVA does everything at once, also deleting and sending. It goes back to Ask when SOVA stops."}</small></div>
        <Segments name={`Before a change|${look}`} options={["Ask", "Auto", "Full control"]} value={mode} onChange={pick} />
        {ask && look !== "window" && <div className="key-warn" role="alertdialog" aria-label="Are you sure?"><h3><Icon name="alert" />Are you sure?</h3><p>{RISK}</p><div className="key-buttons">{cancel}{look === "hold" ? <Hold onDone={yes}>Hold to turn on</Hold> : <button type="button" className="key-main" onClick={yes}>Turn on Full control</button>}</div></div>}</div></div></section>
      {look === "window" && <AlertDialog.Root open={ask} onOpenChange={setAsk}><AlertDialog.Portal><AlertDialog.Overlay className="key-shade" /><AlertDialog.Content className="desk key-dialog"><AlertDialog.Title asChild><h2>Are you sure?</h2></AlertDialog.Title><AlertDialog.Description>{RISK}</AlertDialog.Description><div className="key-buttons"><AlertDialog.Cancel>Cancel</AlertDialog.Cancel><AlertDialog.Action className="key-main" onClick={yes}>Turn on Full control</AlertDialog.Action></div></AlertDialog.Content></AlertDialog.Portal></AlertDialog.Root>}
    </Frame>
  )
}

// --- the originals -----------------------------------------------------------------
const Live = ({ src }: { src: string }) => <iframe title="Live preview from 21st.dev" src={src} loading="lazy" sandbox="allow-scripts" style={{ width: "100%", height: 380, border: 0 }} />
const RAW: [string, string | null, ReactNode][] = [
  ["Privacy Policy Modal, Ruixen UI on 21st.dev", "https://21st.dev/@ruixen.ui/components/privacy-policy-modal", <Live key="1" src="https://cdn.21st.dev/ruixen.ui/privacy-policy-modal/default/bundle.1755716832458.html" />],
  ["Expandable Consent Banner, 7ovr on 21st.dev", "https://21st.dev/@olewandowski1/components/cookie-consent-5", <Live key="2" src="https://cdn.21st.dev/7ovr/cookie-consent-5/default/bundle.1788860278805-e22faa19-bc11-454f-a3ae-8a17b76ecaf3.html" />],
  ["API Key Manager, laziekiki on 21st.dev", "https://21st.dev/@laziekiki/components/api-key-manager", <Live key="3" src="https://cdn.21st.dev/laziekiki/api-key-manager/default/bundle.1789226360155-ca5e4a55-9106-4ade-a603-5bc765980f32.html" />],
  ["Api Key Vault, PrequelUI on 21st.dev", "https://21st.dev/@infiniterraetincelle/components/api-key-vault", <Live key="4" src="https://cdn.21st.dev/infiniterraetincelle/api-key-vault/default/bundle.1795957907620-f98995dc-ea13-4b3f-bf70-46300686be6d.html" />],
  ["ConfirmDialog with hold, Neon on 21st.dev", "https://21st.dev/@neondatabase/components/neon-confirm-dialog", <Live key="5" src="https://cdn.21st.dev/neondatabase/neon-confirm-dialog/default/bundle.1796773954612-f032776c-14fe-4a80-8d64-96c8e1ad27f5.html" />],
  ["Alert Dialog, shadcn/ui", null, <AD.AlertDialog key="6"><AD.AlertDialogTrigger asChild><Button variant="outline">Turn on Full control</Button></AD.AlertDialogTrigger><AD.AlertDialogContent><AD.AlertDialogHeader><AD.AlertDialogTitle>Are you sure?</AD.AlertDialogTitle><AD.AlertDialogDescription>{RISK}</AD.AlertDialogDescription></AD.AlertDialogHeader><AD.AlertDialogFooter><AD.AlertDialogCancel>Cancel</AD.AlertDialogCancel><AD.AlertDialogAction>Turn on</AD.AlertDialogAction></AD.AlertDialogFooter></AD.AlertDialogContent></AD.AlertDialog>],
  ["Collapsible, shadcn/ui", null, <CO.Collapsible key="7" defaultOpen className="w-full"><CO.CollapsibleTrigger asChild><Button variant="ghost">What leaves this PC</Button></CO.CollapsibleTrigger><CO.CollapsibleContent className="p-3">{PRIVACY[0].short}</CO.CollapsibleContent></CO.Collapsible>],
  ["Field, shadcn/ui", null, <Field key="8"><FieldLabel htmlFor="raw-key">Key</FieldLabel><Input id="raw-key" type="password" autoComplete="off" /><FieldDescription>Windows keeps it.</FieldDescription></Field>],
  ["Stepper, React Bits", null, <Stepper key="9">{PRIVACY.map((p) => <Step key={p.title}><b>{p.title}</b><p>{p.short}</p></Step>)}</Stepper>],
  ["Hold Button, React Bits", null, <HoldButton key="10" />],
]

const Cell = ({ name, why, children }: { name: string; why: string; children: ReactNode }) => <section className="cell"><h3>{name}</h3><p className="text-muted-foreground px-4 pt-3" style={{ minHeight: 60 }}>{why}</p><div style={{ padding: 12 }}>{children}</div></section>
const THREE = { gridTemplateColumns: "repeat(auto-fit, minmax(min(100%, 420px), 1fr))" }
const Block = ({ title, children }: { title: string; children: ReactNode }) => <section className="mt-10"><h2 className="text-xl font-semibold">{title}</h2><div className="pair mt-3" style={THREE}>{children}</div></section>

function Page() {
  const [colour, setColour] = useState("grey"), [round, setRound] = useState(0)
  const [dark, setDark] = useState(() => matchMedia("(prefers-color-scheme: dark)").matches)
  useEffect(() => { document.documentElement.classList.toggle("dark", dark); document.documentElement.dataset.colour = colour }, [dark, colour])
  return (
    <main className="mx-auto max-w-[1500px] px-4 py-6 text-[15px]">
      <div className="flex flex-wrap items-center gap-2"><h1 className="mr-auto text-2xl font-semibold">Own keys, privacy and Full control: pick one of each</h1>
        <select className="ctl" aria-label="Colour" value={colour} onChange={(e) => setColour(e.target.value)}>{Object.entries(COLOURS).map(([id, [, name]]) => <option key={id} value={id}>{name}</option>)}</select>
        <button className="ctl" onClick={() => setRound(round + 1)}>Reset</button><button className="ctl" onClick={() => setDark(!dark)}>Light / dark</button></div>
      <p className="text-muted-foreground mt-2 max-w-prose">Made-up data, and nothing is connected. Do not type a real key here. At first start SOVA shows the privacy page you pick, then the choices you pick.</p>
      <div key={round}>
        <Block title="1. The privacy page">
          <Cell name="1A. Everything on one page" why="Nothing is hidden. The longest page, you scroll."><Privacy look="all" /></Cell>
          <Cell name="1B. Three parts that open" why="Short at first sight. What leaves the PC is open, the rest is one click away."><Privacy look="fold" /></Cell>
          <Cell name="1C. One part after the other" why="Easy to read. Three pages before you can agree."><Privacy look="steps" /></Cell></Block>
        <Block title="2. A choice for each need">
          <Cell name="2A. All choices in sight" why="One click to change. The tallest."><Needs look="rows" add="place" /></Cell>
          <Cell name="2B. One line each, opens to change" why="Calm, like your history. One click more."><Needs look="open" add="place" /></Cell>
          <Cell name="2C. One list per need" why="Shortest. A key you saved shows up in every list. No room for the model name, which would move to the key."><Needs look="table" add="window" /></Cell></Block>
        <Block title="3. Adding a key. Press “Add a key”">
          <Cell name="3A. In its place" why="The boxes open under your keys. You stay where you are."><AddKey where="place" /></Cell>
          <Cell name="3B. In a small window" why="A window opens in front. The rest goes dark until you are done."><AddKey where="window" /></Cell></Block>
        <Block title="4. “Are you sure?” before Full control. Choose Full control to see it">
          <Cell name="4A. Under the setting" why="Stays where you are. Two clicks."><Full look="place" /></Cell>
          <Cell name="4B. In a small window" why="Cannot be overlooked. Two clicks."><Full look="window" /></Cell>
          <Cell name="4C. Under the setting, press and hold" why="A stray click does nothing, like sending on the pill."><Full look="hold" /></Cell></Block>
      </div>
      <section className="mt-10"><h2 className="text-xl font-semibold">The originals, untouched</h2><p className="text-muted-foreground mb-3">The 21st.dev previews need the internet. Aceternity has nothing better than these for the four parts.</p>
        <div className="pair" style={THREE}>{RAW.map(([name, url, part]) => <section className="cell" key={name}><h3>{url ? <a className="underline" href={url} target="_blank" rel="noreferrer">{name}</a> : name}</h3><div style={url ? { padding: 0 } : { padding: 16 }}>{part}</div></section>)}</div></section>
    </main>
  )
}
createRoot(document.getElementById("root")!).render(<Page />)
