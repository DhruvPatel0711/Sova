// SOVA's logo: two panes of glass that watch, because "sova" means owl. The user chose it on 25 December 2026.
// The same drawing is the voice mark in the pill, where the eyes show what SOVA is doing. icon.py draws it again for Windows.
import { useEffect, useRef } from "react"
import type { VoiceOrbProps } from "@/raw/voice-orb"

type State = NonNullable<VoiceOrbProps["state"]>
/** Where the pupils look (-1 to 1), how far the lids are open, and how large the pupils are. */
const POSE: Record<State, { x: number; y: number; open: number; pupil: number }> = {
  idle: { x: 1, y: 1, open: 1, pupil: 1 }, connecting: { x: 0, y: 0, open: 0.55, pupil: 1 }, listening: { x: 0, y: 0, open: 1.12, pupil: 1.15 }, thinking: { x: 0, y: 0.35, open: 0.9, pupil: 1 },
  speaking: { x: 0, y: 0, open: 1, pupil: 1.1 }, interrupted: { x: -1, y: 0, open: 1, pupil: 1 }, muted: { x: 0, y: 0, open: 0.1, pupil: 0.6 }, error: { x: 0, y: 0, open: 1.12, pupil: 0.55 },
}
/** The user's pointer in this page. While SOVA is not working the eyes follow it. The app also sends it from outside the window. */
let mouse: { x: number; y: number } | null = null
addEventListener("pointermove", (e) => { mouse = { x: e.clientX, y: e.clientY } })
;(window as unknown as { chrome?: { webview?: EventTarget } }).chrome?.webview?.addEventListener("message", (e) => { const at = (e as MessageEvent).data.eye; if (at) mouse = { x: at[0], y: at[1] } })
const mix = (a: number, b: number, u: number) => a + (b - a) * u
const shape = ({ x, y, open, pupil }: (typeof POSE)["idle"]) => {
  const h = Math.max(34 * open, 1), r = 4.5 * pupil
  return { rect: { y: 32 - h / 2, height: h, rx: Math.min(11, h / 2) }, dot: { cx: 16.25 + x * 4.25, cy: 32 + y * 6 * open, rx: r, ry: Math.max(0, Math.min(r, h / 2 - 2)) } }
}
const REST = shape(POSE.idle)

/** Lines take the text colour, glass takes the colour from Style. With `still` it is the plain logo. */
export function Eyes({ state = "idle", level, simulate, still, size = 32, line = 3.5 }: Pick<VoiceOrbProps, "state" | "level" | "simulate"> & { still?: boolean; size?: number; line?: number }) {
  const svg = useRef<SVGSVGElement>(null), now = useRef({ state, level, simulate })
  now.current = { state, level, simulate }
  useEffect(() => {
    if (still) return
    const eyes = [...svg.current!.querySelectorAll("g > g")].map((g) => [g.children[0], g.children[1]]), reduce = matchMedia("(prefers-reduced-motion: reduce)")
    const pose = { ...POSE[now.current.state] }
    let frame = 0, last = performance.now() / 1000, blink = last + 2.5
    const tick = (ms: number) => {
      frame = requestAnimationFrame(tick)
      const { state, level, simulate } = now.current, t = ms / 1000, dt = Math.min(Math.max(t - last, 0), 0.05), to = { ...POSE[state] }, calm = reduce.matches
      last = t
      const voice = state !== "listening" && state !== "speaking" ? 0 : simulate ? Math.abs(Math.sin(t * 6.1) * Math.sin(t * 2.3)) : Math.min(1, (typeof level === "function" ? level() : level) ?? 0)
      to.pupil += voice * 0.7
      if (state === "idle" && mouse) {
        const box = svg.current!.getBoundingClientRect(), dx = mouse.x - box.x - box.width / 2, dy = mouse.y - box.y - box.height / 2, far = Math.hypot(dx, dy), u = Math.min(1, far / (box.width * 1.2)) / (far || 1)
        to.x = dx * u; to.y = dy * u
      }
      if (state === "thinking" && !calm) to.x = Math.sin(t * 2.6) // from side to side, as when reading
      const soft = calm ? 1 : 1 - Math.exp(-dt * 14)
      for (const k of ["x", "y", "open", "pupil"] as const) pose[k] = mix(pose[k], to[k], soft)
      if (t > blink + 0.18) blink = t + 2.5 + Math.random() * 3
      const lid = calm || t < blink || to.open < 0.2 ? 1 : 1 - 0.94 * Math.sin((Math.PI * (t - blink)) / 0.18)
      const s = shape({ ...pose, open: pose.open * lid })
      for (const [rect, dot] of eyes) { for (const [k, v] of Object.entries(s.rect)) rect.setAttribute(k, v.toFixed(2)); for (const [k, v] of Object.entries(s.dot)) dot.setAttribute(k, v.toFixed(2)) }
    }
    frame = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(frame)
  }, [still])
  return (
    <svg ref={svg} viewBox="0 0 64 64" width={size} height={size} aria-hidden="true" style={{ flex: "none" }}><g>{[0, 31.5].map((x) => (
      <g key={x} transform={`translate(${x})`}><rect x="3.5" width="25.5" {...REST.rect} fill="var(--c-glass)" fillOpacity="0.25" stroke="currentColor" strokeWidth={line} /><ellipse {...REST.dot} fill="currentColor" /></g>))}</g></svg>
  )
}

/** The name in letters with the same line and bends as the eyes. */
export const Word = ({ height = 33 }: { height?: number }) => <svg viewBox="0 0 202 50" height={height} role="img" aria-label="SOVA" style={{ flex: "none" }}><path d="M37 4H14Q4 4 4 14.5Q4 25 14 25H28Q38 25 38 35.5Q38 46 28 46H5M66 4H78Q92 4 92 18V32Q92 46 78 46H72Q58 46 58 32V18Q58 4 72 4M108 4L126 46L144 4M158 46L177 4L196 46M166 33H188" fill="none" stroke="currentColor" strokeWidth="7" strokeLinecap="round" strokeLinejoin="round" /></svg>
