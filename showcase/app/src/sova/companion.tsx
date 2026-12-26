// SOVA's own cursor: a drawing that stays beside the user's pointer and flies to what SOVA presses. It never presses anything itself.
import { useEffect, useRef } from "react"
import { glass, type Guide, Mover, OWN } from "./cursors"

export function Companion({ guide, scale = 1 }: { guide: React.RefObject<Guide>; scale?: number }) {
  const canvas = useRef<HTMLCanvasElement>(null)
  useEffect(() => {
    const el = canvas.current!, c = el.getContext("2d")!, mover = new Mover(), reduce = matchMedia("(prefers-reduced-motion: reduce)")
    let frame = 0, seen = true
    const watch = new IntersectionObserver(([e]) => { seen = e.isIntersecting }); watch.observe(el)
    const tick = (now: number) => {
      frame = requestAnimationFrame(tick)
      if (!seen) return
      const ratio = devicePixelRatio, w = Math.round(el.clientWidth * ratio), h = Math.round(el.clientHeight * ratio), page = document.documentElement
      if (el.width !== w || el.height !== h) { el.width = w; el.height = h }
      mover.s.tint = (page.dataset.colour ?? "grey") === "grey" ? OWN : getComputedStyle(page).getPropertyValue("--c-fill").trim()
      guide.current.size = { w: el.clientWidth / scale, h: el.clientHeight / scale }
      mover.step(guide.current, now / 1000, reduce.matches)
      c.setTransform(1, 0, 0, 1, 0, 0); c.clearRect(0, 0, w, h); c.setTransform(ratio * scale, 0, 0, ratio * scale, 0, 0)
      c.save(); glass(c, mover.s); c.restore()
    }
    frame = requestAnimationFrame(tick)
    return () => { cancelAnimationFrame(frame); watch.disconnect() }
  }, [guide, scale])
  return <canvas ref={canvas} aria-hidden="true" style={{ position: "absolute", inset: 0, width: "100%", height: "100%", pointerEvents: "none", zIndex: 5 }} />
}
