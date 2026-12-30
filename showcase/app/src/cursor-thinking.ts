// The third part of each design: what moves between the four corners while SOVA thinks. The middle is at 0,0, about 26 wide.
// Every piece only moves, turns, grows or fades, so that the chosen one can be drawn the same way in C#. `move` gets the seconds since it began.
import { type Layer, box, circle } from "./cursor-pairs.ts"

export type Move = { to?: string; seen?: number }
export type Piece = Layer & { move?: (t: number) => Move }
const TAU = Math.PI * 2, f = (v: number) => v.toFixed(3)
const turn = (deg: number, x = 0, y = 0) => `rotate(${f(deg % 360)} ${x} ${y})`, by = (x: number, y: number) => `translate(${f(x)} ${f(y)})`, size = (s: number, y = s) => `scale(${f(s)} ${f(y)})`
const part = (t: number, long: number, late = 0) => (((t - late) % long) + long) % long / long // 0 to 1, again and again
const soft = (u: number) => { u = Math.max(0, Math.min(1, u)); return u < 0.5 ? 4 * u ** 3 : 1 - (-2 * u + 2) ** 3 / 2 }
const wave = (t: number, long: number, late = 0) => (1 - Math.cos(TAU * part(t, long, late))) / 2 // 0, 1, 0
const row = <T,>(count: number, make: (i: number) => T) => Array.from({ length: count }, (_, i) => make(i))
/** Part of a circle around the middle, from one angle to another, in pieces of at most a quarter. */
const arc = (r: number, from: number, to: number) => {
  const steps = Math.ceil(Math.abs(to - from) / 90), d = ((to - from) / steps) * (Math.PI / 180), k = (4 / 3) * Math.tan(d / 4) * r, at = (a: number) => [r * Math.cos(a), r * Math.sin(a)]
  let a = from * (Math.PI / 180), out = `M${at(a).map(f).join(" ")}`
  for (let i = 0; i < steps; i++) { const [x, y] = at(a), [X, Y] = at(a + d); out += `C${f(x - (k / r) * y)} ${f(y + (k / r) * x)} ${f(X + (k / r) * Y)} ${f(Y - (k / r) * X)} ${f(X)} ${f(Y)}`; a += d }
  return out
}

/** In the order of PAIRS. */
export const THINKING: { about: string; art: Piece[] }[] = [
  { about: "the corners turn slowly", art: [] },
  { about: "a ring that turns", art: [{ d: arc(9, 0, 359.9), as: "line", w: 2 }, { d: arc(9, 0, 100), as: "tint-line", w: 4, move: (t) => ({ to: turn(t * 330) }) }] },
  { about: "an hourglass that turns over", art: [{ d: "M-7.5 -11L7.5 -11C7.5 -5 1.6 -3 1.6 0C1.6 3 7.5 5 7.5 11L-7.5 11C-7.5 5 -1.6 3 -1.6 0C-1.6 -3 -7.5 -5 -7.5 -11Z", as: "glass", move: (t) => ({ to: turn(180 * (Math.floor(t / 1.6) + soft(part(t, 1.6) * 2 - 1))) }) }] },
  { about: "the kite turns in quarters", art: [{ d: "M-10 -10L-3.5 11L0.6 1.6L10 -2.4Z", as: "ink", move: (t) => ({ to: turn(90 * (Math.floor(t / 0.8) + soft(part(t, 0.8) * 1.6))) }) }] },
  { about: "three pebbles hop", art: row(3, (i) => ({ d: circle((i - 1) * 9, 3, 3.4), as: "ink" as const, move: (t: number) => ({ to: by(0, -8 * Math.max(0, Math.sin(TAU * part(t, 1.1, i * 0.16)))) }) })) },
  { about: "two halves circle each other", art: [{ d: "M0 -11C-6 -11 -11 -6 -11 0C-11 6 -6 11 0 11Z", as: "ink", move: (t) => ({ to: `${turn(t * 200)} ${by(-3 * wave(t, 1.8), 0)}` }) }, { d: "M0 -11C6 -11 11 -6 11 0C11 6 6 11 0 11Z", as: "glass", move: (t) => ({ to: `${turn(t * 200)} ${by(3 * wave(t, 1.8), 0)}` }) }] },
  { about: "the plane flies in circles", art: (["M0 -10L-6.5 5L0 1.5Z", "M0 -10L6.5 5L0 1.5Z"] as const).map((d) => ({ d, as: "paper" as const, move: (t: number) => ({ to: `${turn(t * 260)} ${by(-9, 0)} scale(0.8)` }) })) },
  { about: "the owl looks around and blinks", art: [{ d: circle(-6, 0, 6) + circle(6, 0, 6), as: "paper", w: 2, move: (t) => ({ to: size(1, 1 - 0.88 * Math.max(0, 1 - Math.abs(part(t, 2.6) - 0.92) / 0.05)) }) }, { d: circle(-6, 0, 2.5) + circle(6, 0, 2.5), as: "ink", move: (t) => { const u = part(t, 2.6), x = u < 0.3 ? -2.4 : u < 0.6 ? 2.4 : 0, last = u < 0.3 ? 0 : u < 0.6 ? -2.4 : 2.4, e = soft((u % 0.3) / 0.07); return { to: by(last + (x - last) * e, u > 0.6 ? -1.6 * e : 0), seen: u > 0.88 && u < 0.96 ? 0 : 1 } } }] },
  { about: "the quill scribbles", art: [{ d: "M-10 11L10 11", as: "tint-line", w: 2, move: (t) => ({ to: `translate(-10 0) scale(${f(Math.max(0.05, part(t, 1.8)))} 1) translate(10 0)` }) }, { d: "M0 10C0 3 3 -6 11 -11C13 -3 9 6 0 10Z", as: "glass", move: (t) => ({ to: `${by(-10 + 20 * part(t, 1.8), 1.5 * Math.sin(t * 22))} rotate(${f(6 * Math.sin(t * 11))})` }) }] },
  { about: "three bars rise and fall", art: row(3, (i) => ({ d: box(-9.5 + i * 7, -10, 5, 20), as: i === 1 ? "tint" as const : "ink" as const, move: (t: number) => ({ to: size(1, 0.3 + 0.7 * wave(t, 0.95, i * 0.16)) }) })) },
  { about: "two rings turn against each other", art: [{ d: arc(10, 0, 250), as: "line", w: 2.4, move: (t) => ({ to: turn(t * 210) }) }, { d: arc(4.8, 0, 220), as: "tint-line", w: 2.6, move: (t) => ({ to: turn(-t * 300) }) }] },
  { about: "a dot runs from corner to corner", art: [{ d: circle(0, 0, 3.6), as: "tint", move: (t) => { const u = part(t, 2.4) * 4, n = Math.floor(u), e = soft((u - n) * 1.5), at = [[-7, -7], [7, -7], [7, 7], [-7, 7]], a = at[n], b = at[(n + 1) % 4]; return { to: by(a[0] + (b[0] - a[0]) * e, a[1] + (b[1] - a[1]) * e) } } }] },
  { about: "squares light up in a ring", art: row(8, (i) => { const [x, y] = [[-1, -1], [0, -1], [1, -1], [1, 0], [1, 1], [0, 1], [-1, 1], [-1, 0]][i]; return { d: box(x * 7.6 - 2.8, y * 7.6 - 2.8, 5.6, 5.6), as: "ink" as const, move: (t: number) => ({ seen: 1 - 0.8 * ((((Math.floor(t * 9) - i) % 8) + 8) % 8) / 7 }) } }) },
  { about: "a drop falls and makes a ring", art: [{ d: arc(9, 0, 359.9), as: "tint-line", w: 1.8, move: (t) => { const u = Math.max(0, part(t, 1.3) - 0.45) / 0.55; return { to: `translate(0 8) ${size(0.1 + u * 1.1, 0.04 + u * 0.42)}`, seen: u ? 1 - u : 0 } } }, { d: "M0 -8C2.4 -4 4.4 -2 4.4 0.8C4.4 3.4 2.4 5.2 0 5.2C-2.4 5.2 -4.4 3.4 -4.4 0.8C-4.4 -2 -2.4 -4 0 -8Z", as: "glass", move: (t) => { const u = part(t, 1.3) / 0.45; return { to: by(0, -7 + 11 * Math.min(1, u) ** 2), seen: u < 1 ? Math.min(1, u * 4) : 0 } } }] },
  { about: "the needle searches for north", art: (["M0 -13L3.4 0L-3.4 0Z", "M0 13L3.4 0L-3.4 0Z"] as const).map((d, i) => ({ d, as: i ? "paper" as const : "ink" as const, move: (t: number) => { const u = part(t, 2.8) * 2.8; return { to: turn(120 * Math.floor(t / 2.8) + 120 * (1 - Math.exp(-u * 2.6) * Math.cos(u * 7))) } } })) },
  { about: "rings spread like an echo", art: [...row(2, (i) => ({ d: arc(12, 0, 359.9), as: "tint-line" as const, w: 2, move: (t: number) => { const u = part(t, 1.8, i * 0.9); return { to: size(0.3 + 0.8 * u), seen: 1 - u } } })), { d: circle(0, 0, 3.8), as: "ink" }] },
  { about: "three dots type inside the tag", art: [{ d: box(-17, -9, 34, 18, 6), as: "tint" }, ...row(3, (i) => ({ d: circle((i - 1) * 8, 0, 2.3), as: "ink" as const, move: (t: number) => ({ to: by(0, -3 * Math.max(0, Math.sin(TAU * part(t, 1.2, i * 0.15)))), seen: 0.45 + 0.55 * wave(t, 1.2, i * 0.15) }) }))] },
  { about: "four fingers tap in turn", art: row(4, (i) => ({ d: box(-13 + i * 6.6, [-6, -10, -9, -5][i], 5.4, [15, 19, 18, 14][i], 2.7), as: "paper" as const, move: (t: number) => ({ to: by(0, -5 * Math.max(0, Math.sin(TAU * part(t, 1, i * 0.12)))) }) })) },
  { about: "a comet circles with its tail", art: row(6, (j) => { const i = 5 - j; return { d: circle(0, -9.5, 3.6 - i * 0.45), as: i ? "tint" as const : "ink" as const, move: (t: number) => ({ to: turn(t * 300 - i * 24), seen: 1 - i * 0.15 }) } }) },
  { about: "a ball rolls from side to side", art: [{ d: box(-14, -6.5, 28, 13, 6.5), as: "paper", w: 2.2 }, { d: circle(0, 0, 3.4), as: "ink", move: (t) => ({ to: by(-7.5 + 15 * soft(part(t, 1.6) < 0.5 ? part(t, 1.6) * 2 : 2 - part(t, 1.6) * 2), 0) }) }] },
  { about: "three wings run ahead", art: row(3, (i) => ({ d: `M${-11 + i * 8} -7.5L${-4 + i * 8} 0L${-11 + i * 8} 7.5`, as: i === 2 ? "tint-line" as const : "line" as const, w: 3, move: (t: number) => ({ to: by(2.5 * wave(t, 1, i * 0.16), 0), seen: 0.25 + 0.75 * wave(t, 1, i * 0.16) }) })) },
]
