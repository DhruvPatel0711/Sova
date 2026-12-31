// Press and hold. Used on the pill's cards and in the SOVA window.
import { useEffect, useRef, useState } from "react"

/** For actions that reach other people or are hard to undo. A click without a pointer (screen readers) asks twice instead. */
export function HoldButton({ label, onDone, ms = 1200, className = "sova-button main sova-hold" }: { label: string; onDone: () => void; ms?: number; className?: string }) {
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
    <button type="button" className={className}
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
