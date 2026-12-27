// node --test src/sova/pasted.test.ts
import assert from "node:assert/strict"
import { test } from "node:test"
import { addPlace, changed, movedPlaces, partsOf, type Place, placesOf } from "./pasted.ts"

/** A box: replace [from, to] with text, typed or pasted. */
function box(...edits: [number, number, string, boolean?][]) {
  let v = "", at: Place[] = []
  for (const [a, z, text, paste] of edits) {
    v = v.slice(0, a) + text + v.slice(z)
    at = movedPlaces(at, [a, z], text.length - (z - a))
    if (paste) at = addPlace(at, [a, a + text.length])
  }
  return partsOf(v, at)
}

test("typed and pasted text are told apart", () => {
  assert.deepEqual(box([0, 0, "note: "], [6, 6, "move all", true], [14, 14, " please"]), ["note: ", "move all", " please"])
  assert.deepEqual(box([0, 0, "abc", true], [0, 0, "say "]), ["say ", "abc", ""])
})
test("changed pasted text stays pasted", () => {
  assert.deepEqual(box([0, 0, "x "], [2, 2, "move all", true], [4, 4, "ZZ"]), ["x ", "moZZve all", ""])
  assert.deepEqual(box([0, 0, "x "], [2, 2, "move all", true], [1, 4, ""]), ["x", "ve all", ""])
})
test("typing over all of it makes it the user's own", () => {
  assert.deepEqual(box([0, 0, "move all", true], [0, 8, "m"], [1, 1, "ove"]), ["move"])
})
test("an undo is found by comparing, and parts go both ways", () => {
  assert.deepEqual(changed("abXc", "abc"), [2, 3])
  assert.deepEqual(changed("aa", "aaa"), [2, 2])
  assert.deepEqual(partsOf("a bc d", placesOf(["a ", "bc", " d"])), ["a ", "bc", " d"])
})
