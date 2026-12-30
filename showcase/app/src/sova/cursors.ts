// SOVA's own cursor: four loose corners with a pane of glass, which the user picked out of 37. They close around a field that SOVA fills in.
// For a button they join into an arrow that points at it, and while SOVA thinks they draw together and open again (the user, 2026-12-30).
// Plain lines and curves only, so that the chosen one can be drawn the same way in C#.
type C = CanvasRenderingContext2D
export type Point = { x: number; y: number }
export type Box = Point & { w: number; h: number }
/** What the page tells the cursor. `goal` is the box SOVA will use, and `button` says that it will be pressed; without a goal it stays beside `pointer`. `done` is how much of the task is finished, 0 to 1. */
export type Guide = { pointer: Point; goal: Box | null; button?: boolean; working: boolean; done: number; press: number; onLand?: () => void; size?: { w: number; h: number } }
export type State = Point & {
  vx: number; vy: number; speed: number; dir: number; turn: number; t: number; dt: number
  work: number; aim: number; press: number; done: number; look: Point; goal: Box | null; button: boolean; arrow: number; moved: Point; still: boolean
  path: (Point & { age: number })[]; tint: string; mem: Record<string, any>
}

const INK = "#161616", PAPER = "#ffffff", TAU = Math.PI * 2
const clamp = (v: number, a: number, b: number) => Math.max(a, Math.min(b, v))
const mix = (a: number, b: number, u: number) => a + (b - a) * u
const near = (from: number, to: number) => Math.atan2(Math.sin(to - from), Math.cos(to - from))
const REST = { x: 30, y: 24 }

export class Mover {
  s: State = { x: 0, y: 0, vx: 0, vy: 0, speed: 0, dir: -0.5, turn: 0, t: 0, dt: 0, work: 0, aim: 0, press: 0, done: 0, look: { x: 0, y: 0 }, goal: null, button: false, arrow: 0, moved: { x: 0, y: 0 }, still: false, path: [], tint: "", mem: {} }
  private from: Point = { x: 0, y: 0 }; private began = 0; private landed = true; private ready = false; private presses = 0

  step(g: Guide, now: number, still: boolean) {
    const s = this.s, dt = clamp(now - s.t, 0.001, 0.034)
    s.t = now; s.dt = dt; s.still = still
    // beside the pointer, and on its other side near an edge, so that it never leaves the screen
    const beside = { x: g.pointer.x + (g.size && g.pointer.x + REST.x > g.size.w - 20 ? -REST.x : REST.x), y: g.pointer.y + (g.size && g.pointer.y + REST.y > g.size.h - 20 ? -REST.y : REST.y) }
    if (!this.ready) { s.x = beside.x; s.y = beside.y; this.presses = g.press; this.ready = true }
    const was = { x: s.x, y: s.y }
    if (g.goal !== s.goal) { s.goal = g.goal; s.button = !!g.goal && !!g.button; this.from = was; this.began = now; this.landed = !g.goal }
    if (s.goal) {
      const to = s.button ? { x: s.goal.x + s.goal.w / 2 + Math.min(s.goal.w * 0.2, 24), y: s.goal.y + s.goal.h * 0.55 } : { x: s.goal.x + Math.min(s.goal.w - 4, 170), y: s.goal.y + s.goal.h - 6 }, far = Math.hypot(to.x - this.from.x, to.y - this.from.y)
      const u = still ? 1 : clamp((now - this.began) / clamp(far / 700, 0.42, 0.85), 0, 1), e = u < 0.5 ? 4 * u ** 3 : 1 - (-2 * u + 2) ** 3 / 2
      const on = (a: number, c: number, up: number) => (1 - e) ** 2 * a + 2 * (1 - e) * e * ((a + c) / 2 - up) + e * e * c
      s.x = on(this.from.x, to.x, 0); s.y = on(this.from.y, to.y, Math.min(far * 0.2, 80))
      if (u === 1 && !this.landed) { this.landed = true; g.onLand?.() }
    } else {
      const soft = still ? 1 : 1 - Math.exp(-dt * 7)
      s.x += (beside.x - s.x) * soft; s.y += (beside.y - s.y) * soft
    }
    const f = 1 - Math.exp(-dt * 14), slow = 1 - Math.exp(-dt * 6)
    s.moved = { x: s.x - was.x, y: s.y - was.y }; s.arrow = still ? +s.button : mix(s.arrow, +s.button, 1 - Math.exp(-dt * 13))
    s.vx += ((s.x - was.x) / dt - s.vx) * f; s.vy += ((s.y - was.y) / dt - s.vy) * f
    s.speed = Math.hypot(s.vx, s.vy)
    const turn = s.speed > 25 ? near(s.dir, Math.atan2(s.vy, s.vx)) * (1 - Math.exp(-dt * 11)) : 0
    s.dir += turn; s.turn += (turn / dt - s.turn) * f
    s.work += ((g.working ? 1 : 0) - s.work) * slow; s.aim += ((s.goal && this.landed ? 1 : 0) - s.aim) * f; s.done += (g.done - s.done) * slow
    if (g.press !== this.presses) { this.presses = g.press; s.press = 1 }
    s.press = Math.max(0, s.press - dt / 0.42)
    const at = s.goal ? { x: s.goal.x + s.goal.w / 2, y: s.goal.y + s.goal.h / 2 } : g.pointer, d = Math.hypot(at.x - s.x, at.y - s.y), l = Math.min(1, d / 24) / (d || 1)
    s.look.x += ((at.x - s.x) * l - s.look.x) * slow; s.look.y += ((at.y - s.y) * l - s.look.y) * slow
    s.path = s.path.map((p) => ({ ...p, age: p.age + dt })).filter((p) => p.age < 0.9)
    const end = s.path.at(-1)
    if (!still && (!end || Math.hypot(end.x - s.x, end.y - s.y) > 3)) s.path.push({ x: s.x, y: s.y, age: 0 })
  }
}

// --- small drawing helpers
function shadow(c: C, on = true) { c.shadowColor = on ? "rgb(0 0 0 / 0.34)" : "transparent"; c.shadowBlur = on ? 7 : 0; c.shadowOffsetY = on ? 2 : 0 }
const bump = (press: number) => Math.sin(Math.PI * press) // 0, up, 0 while a press fades

// --- the four corners: 0 top left, 1 top right, 2 bottom right, 3 bottom left. Each is on its own spring, so they arrive one by one.
type Corner = Point & { vx: number; vy: number; sx: number; sy: number }
/** Where the corners go for the arrow: the tip, one wing, the notch, the other wing. */
const ARROW = [[0, 0], [25, 9], [13.4, 13.4], [9, 25]], QUARTER = Math.PI / 2, BREATH = 1.9

function four(s: State) {
  const m = (s.mem.four ??= { list: [0, 1, 2, 3].map((i) => ({ x: s.x, y: s.y, vx: 0, vy: 0, sx: i === 0 || i === 3 ? -1 : 1, sy: i < 2 ? -1 : 1 })), spin: 0, wide: 0, beat: 0, from: 0, deep: 0 }), g = s.goal, thinks = !g && s.work > 0.5 && !s.still
  m.wide = s.still ? +(!!g && !s.button) : mix(m.wide, g && !s.button ? 1 : 0, 1 - Math.exp(-s.dt * 9))
  // thinking is a deeper breath: the corners draw in until they touch, and open again a quarter further round
  if (thinks) { if (!m.beat) m.from = 0; m.beat += s.dt / BREATH } else m.beat = 0
  const part = m.beat % 1, in_ = (1 - Math.cos(TAU * part)) / 2, u = clamp((part - 0.3) / 0.5, 0, 1)
  m.deep = mix(m.deep, in_, 1 - Math.exp(-s.dt * 14))
  m.spin = thinks ? m.from + QUARTER * (Math.floor(m.beat) + u * u * (3 - 2 * u)) : mix(m.spin, 0, 1 - Math.exp(-s.dt * 14))
  const list = m.list as Corner[], on = Math.round(m.spin / QUARTER)
  if (on) { // past half a quarter each corner takes over the place of the next one. All four look the same, so nobody sees it, and nothing has to turn back
    const was = list.map((p) => ({ ...p })); was.forEach(({ x, y, vx, vy }, i) => Object.assign(list[(i + on) % 4], { x, y, vx, vy })); m.spin -= on * QUARTER; m.from -= on * QUARTER
  }
  const turn = s.still ? 0 : m.spin, cs = Math.cos(turn), sn = Math.sin(turn), wave = s.still ? 0 : Math.sin(s.t * 2.2)
  const pad = 7 - 6 * bump(s.press), out = 10.5 + wave * 1.5 * (1 - m.deep) - 4.2 * in_, big = (1 + wave * 0.05) * (1 - bump(s.press) * 0.2)
  list.forEach((p, i) => {
    const to = g && s.button ? { x: s.x + ARROW[i][0] * big, y: s.y + ARROW[i][1] * big } : g ? { x: g.x + g.w / 2 + p.sx * (g.w / 2 + pad), y: g.y + g.h / 2 + p.sy * (g.h / 2 + pad) } : { x: s.x + (p.sx * cs - p.sy * sn) * out, y: s.y + (p.sx * sn + p.sy * cs) * out }
    if (s.still) { p.x = to.x; p.y = to.y; return }
    p.x += s.moved.x * s.arrow; p.y += s.moved.y * s.arrow // the arrow flies in one piece
    p.vx += ((to.x - p.x) * (300 - i * 35) - p.vx * 25) * s.dt; p.vy += ((to.y - p.y) * (300 - i * 35) - p.vy * 25) * s.dt
    p.x += p.vx * s.dt; p.y += p.vy * s.dt
  })
  return { list, turn, wide: m.wide as number, deep: m.deep as number }
}
/** The path of one corner: an arm, a bend, an arm. Loose corners keep their arms level and upright. In the arrow each arm reaches for its neighbour, until they meet. */
function bend(c: C, list: Corner[], i: number, turn: number, arm: number, join: number) {
  const p = list[i], r = mix(4.5, i ? 2.2 : 1.6, join), q = r * 0.4477
  const [a, b] = [[list[i ^ 1], -p.sx, 0], [list[3 - i], 0, -p.sy]].map(([to, x, y]) => {
    const n = to as Corner, d = Math.hypot(n.x - p.x, n.y - p.y) || 1, X = mix((x as number) * Math.cos(turn) - (y as number) * Math.sin(turn), (n.x - p.x) / d, join), Y = mix((x as number) * Math.sin(turn) + (y as number) * Math.cos(turn), (n.y - p.y) / d, join), l = Math.hypot(X, Y) || 1
    return { x: X / l, y: Y / l, long: Math.max(r, mix(arm, d / 2, join)) }
  })
  c.beginPath(); c.moveTo(p.x + a.x * a.long, p.y + a.y * a.long); c.lineTo(p.x + a.x * r, p.y + a.y * r)
  c.bezierCurveTo(p.x + a.x * q, p.y + a.y * q, p.x + b.x * q, p.y + b.y * q, p.x + b.x * r, p.y + b.y * r); c.lineTo(p.x + b.x * b.long, p.y + b.y * b.long)
}
/** The outline of the glass. A corner is never rounded further than half of its side: with arcTo, lines shot out of the glass when the corners squeezed together in flight. */
function pane(c: C, list: Point[], r: number) {
  const along = (from: Point, to: Point) => { const d = Math.hypot(to.x - from.x, to.y - from.y) || 1, k = Math.min(r, d / 2) / d; return [from.x + (to.x - from.x) * k, from.y + (to.y - from.y) * k] as const }
  c.beginPath()
  list.forEach((p, i) => { c.lineTo(...along(p, list[(i + 3) % 4])); c.quadraticCurveTo(p.x, p.y, ...along(p, list[(i + 1) % 4])) })
  c.closePath()
}
export function glass(c: C, s: State) {
  const { list, turn, wide, deep } = four(s)
  shadow(c); pane(c, list, mix(5, 2.2, s.arrow)); c.fillStyle = "rgb(255 255 255 / 0.3)"; c.fill(); shadow(c, false)
  c.globalAlpha = Math.min(0.9, (s.tint === OWN ? 0.16 : 0.34) + bump(s.press) * 0.3 + s.arrow * 0.3 + deep * 0.3); c.fillStyle = s.tint; c.fill(); c.globalAlpha = 1; c.strokeStyle = "rgb(255 255 255 / 0.7)"; c.lineWidth = 1; c.stroke()
  c.lineCap = c.lineJoin = "round"
  for (const [colour, width] of [[PAPER, 4.8], [INK, 2.6]] as const) list.forEach((_, i) => { bend(c, list, i, turn, 5 + wide * 5, s.arrow); c.strokeStyle = colour; c.lineWidth = width; c.stroke() }) // all rims first, or one would cut the next corner
}

/** The user's choice. Only the glass takes the Style colour (Grey keeps this blue). The corners are always black with a white rim, so they can be seen on any window. */
export const OWN = "#0ea5e9"
