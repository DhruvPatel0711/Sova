/** Where pasted text stands in a box, as [start, end]. Kept while the user types, so that the parts can be told apart. */
export type Place = [number, number]

/** What was replaced, found by comparing. Used where the box does not say it, such as for an undo. */
export function changed(old: string, now: string): Place {
  const most = Math.min(old.length, now.length)
  let a = 0, z = 0
  while (a < most && old[a] === now[a]) a++
  while (z < most - a && old[old.length - 1 - z] === now[now.length - 1 - z]) z++
  return [a, old.length - z]
}

/** The places after old[a..z] was replaced and the text grew by `grown`. Pasted text that was only partly changed stays pasted. */
export const movedPlaces = (at: Place[], [a, z]: Place, grown: number): Place[] =>
  at.flatMap(([s, e]): Place[] => e <= a ? [[s, e]] : s >= z ? [[s + grown, e + grown]] : a <= s && z >= e ? [] : [[Math.min(s, a), Math.max(e, z) + grown]])

/** Add a place. Places that touch or overlap become one. */
export function addPlace(at: Place[], place: Place): Place[] {
  const out: Place[] = []
  for (const [s, e] of [...at, place].sort((x, y) => x[0] - y[0])) {
    const last = out.at(-1)
    if (last && s <= last[1]) last[1] = Math.max(last[1], e)
    else if (s < e) out.push([s, e])
  }
  return out
}

export function partsOf(text: string, at: Place[]): string[] {
  const out: string[] = []
  let from = 0
  for (const [s, e] of at) { out.push(text.slice(from, s), text.slice(s, e)); from = e }
  return [...out, text.slice(from)]
}

export function placesOf(parts: string[]): Place[] {
  let at = 0
  return parts.flatMap((p, i): Place[] => { at += p.length; return i % 2 && p ? [[at - p.length, at]] : [] })
}
