// A frame of the Style colour that closes around the user's words while SOVA works on them, and fades when it is done.
// After a "Thinking" text field the user found on Dribbble; drawn again from scratch.
import type { ReactNode } from "react"
import { Eyes } from "./eyes"
import "./thinking.css"

/** `line` is what SOVA is doing now. With null there is no frame. */
export const Thinking = ({ line, children }: { line: ReactNode | null; children: ReactNode }) => (
  <div className="sova-think" data-on={line !== null || undefined}>
    <div className="sova-think-frame" aria-hidden="true"><i /></div>
    {line !== null && <div className="sova-think-line"><Eyes state="thinking" size={22} line={4.5} /><span role="status">{line}</span></div>}
    {children}
  </div>
)
