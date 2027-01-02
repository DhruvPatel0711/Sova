// The privacy page: at the first start in place of everything else, later from its tab. What it says is in privacy.ts.
import { useEffect, useRef } from "react"
import { Icon, Logo } from "./desk"
import { PRIVACY, RULES } from "./privacy"

/** `onAnswer` gets true or false for an answer, and nothing when the page is only closed. */
export function Privacy({ first, agreed, companies, onRules, onAnswer }: { first: boolean; agreed: boolean; companies: string[]; onRules: (company: string) => void; onAnswer: (agree?: boolean) => void }) {
  const title = useRef<HTMLHeadingElement>(null)
  useEffect(() => title.current?.focus({ preventScroll: true }), []) // never on a button, or a stray Enter would agree
  return (
    <div className="desk"><div className="desk-sheet">
      <header className="desk-bar"><div><Logo /><div className="desk-status"><h1 ref={title} tabIndex={-1}>Your privacy</h1><p>{first ? "Read this once. It stays under Privacy." : agreed ? "You agreed to this." : "You have not agreed. SOVA works on this PC only."}</p></div></div></header>
      <main className="desk-main">
        <div className="desk-folds">{PRIVACY.map((p, i) => (
          <details key={p.title} className="desk-group" open={i === 0}>
            <summary><span className="desk-name"><h2>{p.title}</h2><small>{p.short}</small></span><Icon name="down" /></summary>
            {p.lines.map((l) => <div className="desk-row" key={l.what}><div className="desk-name"><h3>{l.strong && <Icon name="alert" />}{l.what}</h3><small data-strong={l.strong || undefined}>{l.more}</small></div></div>)}
          </details>))}</div>
        <section aria-labelledby="desk-rules"><h2 id="desk-rules">Their rules</h2><p>{RULES}</p>
          <div className="desk-rules">{companies.map((c) => <button type="button" key={c} onClick={() => onRules(c)}>{c}</button>)}</div>
          <small>Each opens the company's page in your browser. For another address, read theirs before you agree.</small></section>
      </main>
      <footer className="desk-foot"><div className="desk-buttons">
        {first ? <button type="button" onClick={() => onAnswer(false)}>Use SOVA on this PC only</button>
          : <>{agreed && <button type="button" onClick={() => onAnswer(false)}>Take it back</button>}<button type="button" onClick={() => onAnswer()}>Close</button></>}
        {!agreed && <button type="button" className="desk-main-button" onClick={() => onAnswer(true)}>I agree</button>}
      </div></footer>
    </div></div>
  )
}
