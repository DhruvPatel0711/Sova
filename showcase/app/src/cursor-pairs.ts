// 20 additions to SOVA's cursor, for the user to pick from. The four corners and the glass stay as they are (sova/cursors.ts). Each design adds a main cursor that points and presses,
// and a field cursor that types. The third, for thinking, is in cursor-thinking.ts. The first entry adds nothing.
// The tip of a main cursor is at 0,0. The middle of a field cursor is at 0,0, about 24 high. Only M, L, C and Z, so that the chosen one can be drawn the same way in C#.
export type Role = "ink" | "paper" | "glass" | "tint" | "line" | "tint-line" | "word"
/** `part` names what moves by itself: see `pose`. */
export type Layer = { d: string; as: Role; w?: number; part?: Part }
export type Part = "spin" | "tail" | "echo" | "eyes" | "gap"
export type Pair = { name: string; about: string; main: Layer[]; field: Layer[] }

const n = (v: number) => +v.toFixed(2)
export const circle = (x: number, y: number, r: number) => { const k = r * 0.5523; return `M${n(x + r)} ${n(y)}C${n(x + r)} ${n(y + k)} ${n(x + k)} ${n(y + r)} ${n(x)} ${n(y + r)}C${n(x - k)} ${n(y + r)} ${n(x - r)} ${n(y + k)} ${n(x - r)} ${n(y)}C${n(x - r)} ${n(y - k)} ${n(x - k)} ${n(y - r)} ${n(x)} ${n(y - r)}C${n(x + k)} ${n(y - r)} ${n(x + r)} ${n(y - k)} ${n(x + r)} ${n(y)}Z` }
export const box = (x: number, y: number, w: number, h: number, r = 0) => {
  if (!r) return `M${x} ${y}L${x + w} ${y}L${x + w} ${y + h}L${x} ${y + h}Z`
  const k = r * 0.4477, X = x + w, Y = y + h
  return `M${n(x + r)} ${y}L${n(X - r)} ${y}C${n(X - k)} ${y} ${X} ${n(y + k)} ${X} ${n(y + r)}L${X} ${n(Y - r)}C${X} ${n(Y - k)} ${n(X - k)} ${Y} ${n(X - r)} ${Y}L${n(x + r)} ${Y}C${n(x + k)} ${Y} ${x} ${n(Y - k)} ${x} ${n(Y - r)}L${x} ${n(y + r)}C${x} ${n(y + k)} ${n(x + k)} ${y} ${n(x + r)} ${y}Z`
}
/** Rows of a small picture: every # is one square. */
const pixels = (rows: string[], size: number, x = 0, y = 0) => rows.flatMap((row, j) => [...row.matchAll(/#+/g)].map((m) => box(n(x + m.index * size), n(y + j * size), n(m[0].length * size), size))).join("")

const ARROW = "M0 0L0 21.5L5 17L8.6 25L12.2 23.4L8.7 15.6L15.6 15.2Z"
const KITE = "M0 0L6.2 20.5L10.2 11.4L19.4 7.6Z"
const SMALL = "M0 0L4.9 16.2L8 9L15.3 6Z"
const ROUND = "M2.4 0.3C0.9 -0.3 -0.3 0.9 0.3 2.4L6.9 19.6C7.5 21.2 9.7 21.2 10.3 19.6L12.6 13.6C12.8 13.1 13.1 12.8 13.6 12.6L19.6 10.3C21.2 9.7 21.2 7.5 19.6 6.9Z"
const BEAM = "M-4 -11C-1.5 -11 0 -10 0 -8.5L0 8.5C0 10 -1.5 11 -4 11M4 -11C1.5 -11 0 -10 0 -8.5M0 8.5C0 10 1.5 11 4 11"
const bar = (from = -12, to = 12) => `M0 ${from}L0 ${to}`

export const PAIRS: Pair[] = [
  { name: "As now", about: "SOVA's cursor without any addition.", main: [], field: [] },
  { name: "Classic", about: "The pointer everybody knows, in black.", main: [{ d: ARROW, as: "ink" }], field: [{ d: BEAM, as: "line", w: 2.2 }] },
  { name: "Glass", about: "The same pointer, filled with SOVA's glass.", main: [{ d: ARROW, as: "glass" }], field: [{ d: box(-3, -12, 6, 24, 3), as: "glass" }] },
  { name: "Kite", about: "Sharp, without a tail. The field cursor wears a small kite.", main: [{ d: KITE, as: "ink" }], field: [{ d: bar(-6), as: "line", w: 2.2 }, { d: "M0 -14L4 -9.5L0 -5L-4 -9.5Z", as: "ink" }] },
  { name: "Pebble", about: "Every corner is round.", main: [{ d: ROUND, as: "ink" }], field: [{ d: box(-2.5, -12, 5, 24, 2.5), as: "ink" }] },
  { name: "Split", about: "Half black, half glass. The halves part on a press.", main: [{ d: "M0 0L6 21L10.5 10.5Z", as: "ink" }, { d: "M0 0L21 6L10.5 10.5Z", as: "glass", part: "gap" }], field: [{ d: box(-3, -12, 3, 24), as: "ink" }, { d: box(0, -12, 3, 24), as: "glass", part: "gap" }] },
  { name: "Paper plane", about: "Folded paper that flies to its target.", main: [{ d: "M0 0L7 22L11 13Z", as: "paper" }, { d: "M0 0L11 13L22 9Z", as: "paper" }, { d: "M0 0L9.2 17L11 13Z", as: "ink" }], field: [{ d: bar(-12), as: "line", w: 2.2 }, { d: "M1 -12L10 -8.5L1 -5Z", as: "paper" }] },
  { name: "Owl", about: "SOVA means owl. Its eyes look where it goes.", main: [{ d: ROUND, as: "ink" }, { d: circle(5.4, 10, 3.3) + circle(10, 5.4, 3.3), as: "paper" }, { d: circle(5.4, 10, 1.5) + circle(10, 5.4, 1.5), as: "ink", part: "eyes" }], field: [{ d: bar(-7), as: "line", w: 2.4 }, { d: circle(-3.4, -11, 3.3) + circle(3.4, -11, 3.3), as: "paper" }, { d: circle(-3.4, -11, 1.4) + circle(3.4, -11, 1.4), as: "ink", part: "eyes" }] },
  { name: "Quill", about: "A feather. It points, and it writes.", main: [{ d: "M0 0L3 9C4.5 17 9 23 17.5 26C20 18 17.5 9.5 8.5 3.4Z", as: "glass" }, { d: "M0 0L13.5 20", as: "line", w: 1.5 }], field: [{ d: bar(-3), as: "line", w: 2.2 }, { d: "M0 -3C0.5 -11 5 -15.5 12 -17C12.5 -10 8 -4.5 0 -3Z", as: "glass" }] },
  { name: "Cut", about: "Clean separate pieces, the tail in colour.", main: [{ d: "M0 0L0 17L5 12.8L12 12.4Z", as: "ink" }, { d: "M6.6 15.4L9.8 23.2L13 21.8L9.9 14.2Z", as: "tint", part: "tail" }], field: [{ d: box(-4.5, -12, 9, 2.8), as: "ink" }, { d: box(-1.4, -7, 2.8, 14), as: "tint" }, { d: box(-4.5, 9.2, 9, 2.8), as: "ink" }] },
  { name: "Orbit", about: "A ring turns while SOVA works.", main: [{ d: SMALL, as: "ink" }, { d: "M20.5 15.5C20.5 18.3 18.3 20.5 15.5 20.5C12.7 20.5 10.5 18.3 10.5 15.5C10.5 14.6 10.7 13.7 11.2 13", as: "tint-line", w: 2.6, part: "spin" }], field: [{ d: bar(-12, 4), as: "line", w: 2.2 }, { d: "M4 10C4 12.2 2.2 14 0 14C-2.2 14 -4 12.2 -4 10C-4 7.8 -2.2 6 0 6", as: "tint-line", w: 2.4, part: "spin" }] },
  { name: "Corner", about: "One more corner, like the four around it, with a dot.", main: [{ d: "M1.6 17L1.6 1.6L17 1.6", as: "line", w: 3.4 }, { d: circle(9.4, 9.4, 3.2), as: "tint" }], field: [{ d: "M-5.5 -11L0 -11L0 11L5.5 11", as: "line", w: 2.6 }] },
  { name: "Pixel", about: "An old computer pointer, square by square.", main: [{ d: pixels(["#", "##", "###", "####", "#####", "######", "#######", "########", "#####", "##.##", "#..##", "....##", "....##"], 2), as: "ink" }], field: [{ d: pixels(["##.##", "..#..", "..#..", "..#..", "..#..", "..#..", "..#..", "..#..", "..#..", "..#..", "##.##"], 2.2, -5.5, -12.1), as: "ink" }] },
  { name: "Drop", about: "A drop of glass with a sharp tip.", main: [{ d: "M0 0C8 1 20 4 20 12C20 16.4 16.4 20 12 20C4 20 1 8 0 0Z", as: "glass" }], field: [{ d: bar(-12, 3), as: "line", w: 2.2 }, { d: "M0 1.5C3 5.5 4.8 7.4 4.8 10.2C4.8 13 2.7 15 0 15C-2.7 15 -4.8 13 -4.8 10.2C-4.8 7.4 -3 5.5 0 1.5Z", as: "glass" }] },
  { name: "Compass", about: "A compass needle, dark end first.", main: [{ d: "M0 0L9 14L14 9Z", as: "ink" }, { d: "M23 23L9 14L14 9Z", as: "paper" }], field: [{ d: "M0 -14L3 0L-3 0Z", as: "ink" }, { d: "M0 14L3 0L-3 0Z", as: "paper" }] },
  { name: "Echo", about: "A glass copy follows a moment later.", main: [{ d: "M4.5 4.5L10.7 25L14.7 15.9L23.9 12.1Z", as: "glass", part: "echo" }, { d: KITE, as: "ink" }], field: [{ d: box(2.2, -10, 3.6, 24, 1.8), as: "glass", part: "echo" }, { d: box(-1.6, -12, 3.2, 24, 1.6), as: "ink" }] },
  { name: "Name tag", about: "Says whose cursor it is, as in shared documents.", main: [{ d: SMALL, as: "ink" }, { d: box(10, 15, 42, 17, 5), as: "tint" }, { d: "M31 27.4", as: "word" }], field: [{ d: bar(-12), as: "line", w: 2.4 }, { d: box(-1.2, -29, 42, 17, 5), as: "tint" }, { d: "M19.8 -16.6", as: "word" }] },
  { name: "Hand", about: "A hand that points at the thing.", main: [{ d: "M-2.6 2.4C-2.6 0.9 -1.4 0 0 0C1.4 0 2.6 0.9 2.6 2.4L2.6 10C3.4 9 6.2 9.2 6.6 11C7.8 10 10 10.6 10.2 12.2C11.6 11.6 13.4 12.4 13.4 14.2L13.4 19C13.4 23.5 10.6 26 6.4 26L4 26C1 26 -0.8 24.8 -2.4 22.4L-7.4 15.6C-8.8 13.6 -6.4 11.6 -4.6 13.2L-2.6 15Z", as: "paper" }], field: [{ d: "M-5 -12L5 -12L5 -9L1.7 -9L1.7 9L5 9L5 12L-5 12L-5 9L-1.7 9L-1.7 -9L-5 -9Z", as: "paper" }] },
  { name: "Comet", about: "Three lines trail behind, longer in flight.", main: [{ d: "M9.5 18.5L13 22M13.5 14.5L20 21M18.5 11.5L22 15", as: "tint-line", w: 2.4, part: "tail" }, { d: SMALL, as: "ink" }], field: [{ d: "M-11 -6L-5 -6M-15 0L-5 0M-9 6L-5 6", as: "tint-line", w: 2.2, part: "tail" }, { d: bar(), as: "line", w: 2.4 }] },
  { name: "Outline", about: "White with a strong black line, like Windows' own.", main: [{ d: KITE, as: "paper", w: 2.4 }], field: [{ d: box(-3.2, -12, 6.4, 24, 3.2), as: "paper", w: 2.2 }] },
  { name: "Dart", about: "Swept wings, the fastest looking one.", main: [{ d: "M0 0L4.5 23C7 17 7.8 14 9.4 9.4C14 7.8 17 7 23 4.5Z", as: "ink" }], field: [{ d: "M-4.5 -8L0 -12.5L4.5 -8M-4.5 8L0 12.5L4.5 8", as: "line", w: 2.4 }, { d: bar(-5.5, 5.5), as: "tint-line", w: 2.4 }] },
]

export type Mood = { t: number; vx: number; vy: number; press: number; working: boolean; still: boolean }
/** How a part moves by itself, as an SVG transform. */
export function pose(part: Part | undefined, m: Mood, field: boolean) {
  const speed = Math.min(1, Math.hypot(m.vx, m.vy) / 900)
  if (!part || m.still) return undefined
  if (part === "spin") { const [x, y] = field ? [0, 10] : [15.5, 15.5]; return m.working ? `rotate(${(m.t * 300) % 360} ${x} ${y})` : undefined }
  if (part === "gap") return field ? `translate(${m.press * 2} 0)` : `translate(${m.press * 2.4} ${-m.press * 2.4})`
  if (part === "tail") return field ? `translate(${-speed * 4} 0)` : `translate(${speed * 6} ${speed * 6})`
  if (part === "echo") return `translate(${-Math.max(-7, Math.min(7, m.vx / 90))} ${-Math.max(-7, Math.min(7, m.vy / 90))})`
  const d = Math.hypot(m.vx, m.vy) || 1, go = Math.min(1.1, d / 200)
  return `translate(${(m.vx / d) * go} ${(m.vy / d) * go})`
}
