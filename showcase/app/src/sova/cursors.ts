// SOVA's own cursor: four loose corners that close around what SOVA presses. The user picked this one, with a pane of glass, out of 37.
// Plain lines and curves only, so that the chosen one can be drawn the same way in C#.
type C = CanvasRenderingContext2D
export type Point = { x: number; y: number }
export type Box = Point & { w: number; h: number }
/** What the page tells the cursor. `goal` is the box SOVA will press; without one it stays beside `pointer`. `done` is how much of the task is finished, 0 to 1. */
export type Guide = { pointer: Point; goal: Box | null; working: boolean; done: number; press: number; onLand?: () => void; size?: { w: number; h: number } }
export type State = Point & {
  vx: number; vy: number; speed: number; dir: number; turn: number; t: number; dt: number
  work: number; aim: number; press: number; done: number; look: Point; goal: Box | null; still: boolean
  path: (Point & { age: number })[]; tint: string; mem: Record<string, any>
}

const INK = "#161616", PAPER = "#ffffff", TAU = Math.PI * 2
const clamp = (v: number, a: number, b: number) => Math.max(a, Math.min(b, v))
const mix = (a: number, b: number, u: number) => a + (b - a) * u
const near = (from: number, to: number) => Math.atan2(Math.sin(to - from), Math.cos(to - from))
const REST = { x: 30, y: 24 }

export class Mover {
  s: State = { x: 0, y: 0, vx: 0, vy: 0, speed: 0, dir: -0.5, turn: 0, t: 0, dt: 0, work: 0, aim: 0, press: 0, done: 0, look: { x: 0, y: 0 }, goal: null, still: false, path: [], tint: "", mem: {} }
  private from: Point = { x: 0, y: 0 }; private began = 0; private landed = true; private ready = false; private presses = 0

  step(g: Guide, now: number, still: boolean) {
    const s = this.s, dt = clamp(now - s.t, 0.001, 0.034)
    s.t = now; s.dt = dt; s.still = still
    // beside the pointer, and on its other side near an edge, so that it never leaves the screen
    const beside = { x: g.pointer.x + (g.size && g.pointer.x + REST.x > g.size.w - 20 ? -REST.x : REST.x), y: g.pointer.y + (g.size && g.pointer.y + REST.y > g.size.h - 20 ? -REST.y : REST.y) }
    if (!this.ready) { s.x = beside.x; s.y = beside.y; this.presses = g.press; this.ready = true }
    const was = { x: s.x, y: s.y }
    if (g.goal !== s.goal) { s.goal = g.goal; this.from = was; this.began = now; this.landed = !g.goal }
    if (s.goal) {
      const to = { x: s.goal.x + Math.min(s.goal.w - 4, 170), y: s.goal.y + s.goal.h - 6 }, far = Math.hypot(to.x - this.from.x, to.y - this.from.y)
      const u = still ? 1 : clamp((now - this.began) / clamp(far / 700, 0.42, 0.85), 0, 1), e = u < 0.5 ? 4 * u ** 3 : 1 - (-2 * u + 2) ** 3 / 2
      const on = (a: number, c: number, up: number) => (1 - e) ** 2 * a + 2 * (1 - e) * e * ((a + c) / 2 - up) + e * e * c
      s.x = on(this.from.x, to.x, 0); s.y = on(this.from.y, to.y, Math.min(far * 0.2, 80))
      if (u === 1 && !this.landed) { this.landed = true; g.onLand?.() }
    } else {
      const soft = still ? 1 : 1 - Math.exp(-dt * 7)
      s.x += (beside.x - s.x) * soft; s.y += (beside.y - s.y) * soft
    }
    const f = 1 - Math.exp(-dt * 14), slow = 1 - Math.exp(-dt * 6)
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
function at(c: C, x: number, y: number, turn: number, draw: () => void, sx = 1, sy = sx) { c.save(); c.translate(x, y); c.rotate(turn); c.scale(sx, sy); draw(); c.restore() }
function shape(c: C, fill: string | null, rim = 0, line = PAPER) { if (rim) { c.lineWidth = rim * 2; c.strokeStyle = line; c.lineJoin = c.lineCap = "round"; c.stroke() } if (fill) { c.fillStyle = fill; c.fill() } }
function disc(c: C, x: number, y: number, rx: number, ry = rx, turn = 0) { c.beginPath(); c.ellipse(x, y, Math.max(rx, 0), Math.max(ry, 0), turn, 0, TAU) }
function poly(c: C, ...p: number[]) { c.beginPath(); for (let i = 0; i < p.length; i += 2) c.lineTo(p[i], p[i + 1]); c.closePath() }
function shadow(c: C, on = true) { c.shadowColor = on ? "rgb(0 0 0 / 0.34)" : "transparent"; c.shadowBlur = on ? 7 : 0; c.shadowOffsetY = on ? 2 : 0 }
/** A clock that can change its pace without a jump. */
const phase = (s: State, pace: number) => (s.mem.phase = (s.mem.phase ?? 0) + pace * s.dt) as number
const bump = (press: number) => Math.sin(Math.PI * press) // 0, up, 0 while a press fades

// --- the four corners: 0 top left, 1 top right, 2 bottom right, 3 bottom left. Each is on its own spring, so they arrive one by one.
type Corner = Point & { vx: number; vy: number; sx: number; sy: number }
type How = { open?: number; breath?: number; pad?: number; squeeze?: number; k?: number; drop?: number; damp?: number; pace?: number }

function four(s: State, { open = 10.5, breath = 1.5, pad = 7, squeeze = 6, k = 300, drop = 55, damp = 25, pace = 1.5 }: How = {}) {
  const m = (s.mem.four ??= { list: [0, 1, 2, 3].map((i) => ({ x: s.x, y: s.y, vx: 0, vy: 0, sx: i === 0 || i === 3 ? -1 : 1, sy: i < 2 ? -1 : 1 })), spin: 0, wide: 0 }), g = s.goal, quarter = Math.PI / 2
  m.wide = s.still ? +!!g : mix(m.wide, g ? 1 : 0, 1 - Math.exp(-s.dt * 9))
  m.spin = g || s.work < 0.5 ? mix(m.spin, Math.round(m.spin / quarter) * quarter, 1 - Math.exp(-s.dt * 14)) : m.spin + s.dt * pace
  const turn = s.still ? 0 : g ? m.spin - Math.round(m.spin / quarter) * quarter : m.spin % quarter, // around a box the corners stand straight
    wide = m.wide as number, cs = Math.cos(turn), sn = Math.sin(turn)
  const list = m.list as Corner[], in_ = pad - squeeze * bump(s.press), out = open + (s.still ? 0 : Math.sin(s.t * 2.2) * breath)
  list.forEach((p, i) => {
    const to = g ? { x: g.x + g.w / 2 + p.sx * (g.w / 2 + in_), y: g.y + g.h / 2 + p.sy * (g.h / 2 + in_) } : { x: s.x + (p.sx * cs - p.sy * sn) * out, y: s.y + (p.sx * sn + p.sy * cs) * out }
    if (s.still) { p.x = to.x; p.y = to.y; return }
    p.vx += ((to.x - p.x) * (k - i * drop) - p.vx * damp) * s.dt; p.vy += ((to.y - p.y) * (k - i * drop) - p.vy * damp) * s.dt
    p.x += p.vx * s.dt; p.y += p.vy * s.dt
  })
  return { list, turn, wide }
}
/** The path of one corner: an arm to the side, a bend, an arm up or down. */
function bend(c: C, p: Corner, a: number, b = a, r = 4.5) { c.beginPath(); c.moveTo(-p.sx * a, 0); c.arcTo(0, 0, 0, -p.sy * b, Math.min(r, a, b)); c.lineTo(0, -p.sy * b) }
function line(c: C, colour: string, width = 3.2, rim = 1.4) { c.lineCap = c.lineJoin = "round"; if (rim) { c.strokeStyle = PAPER; c.lineWidth = width + rim * 2; c.stroke() } c.strokeStyle = colour; c.lineWidth = width; c.stroke() }
/** The outline of the glass. A corner is never rounded further than half of its side: with arcTo, lines shot out of the glass when the corners squeezed together in flight. */
function pane(c: C, list: Point[], r: number) {
  const along = (from: Point, to: Point) => { const d = Math.hypot(to.x - from.x, to.y - from.y) || 1, k = Math.min(r, d / 2) / d; return [from.x + (to.x - from.x) * k, from.y + (to.y - from.y) * k] as const }
  c.beginPath()
  list.forEach((p, i) => { c.lineTo(...along(p, list[(i + 3) % 4])); c.quadraticCurveTo(p.x, p.y, ...along(p, list[(i + 1) % 4])) })
  c.closePath()
}
export function glass(c: C, s: State) {
  const { list, turn, wide } = four(s, { drop: 35 })
  shadow(c); pane(c, list, 5); c.fillStyle = "rgb(255 255 255 / 0.3)"; c.fill(); shadow(c, false)
  c.globalAlpha = (s.tint === OWN ? 0.16 : 0.34) + bump(s.press) * 0.3; c.fillStyle = s.tint; c.fill(); c.globalAlpha = 1; c.strokeStyle = "rgb(255 255 255 / 0.7)"; c.lineWidth = 1; c.stroke()
  list.forEach((p) => at(c, p.x, p.y, turn, () => { bend(c, p, 5 + wide * 5); line(c, INK, 2.6, 1.1) }))
}

/** The user's choice. Only the glass takes the Style colour (Grey keeps this blue). The corners are always black with a white rim, so they can be seen on any window. */
export const OWN = "#0ea5e9"
