// SOVA's own list to choose from, in place of the one Windows draws. Radix gives the keys, the typing to find an entry and the screen reader; the look is all here.
import { Select } from "radix-ui"
import "./menu.css"

export type Option = { value: string; text: string; note?: string }
const Path = ({ d }: { d: string }) => <svg className="desk-icon" viewBox="0 0 24 24" aria-hidden="true"><path d={d} /></svg>

/** `value` may be one that is not in the list, such as "": then `empty` stands on the button. */
export function Menu({ name, options, value, empty = "Choose", disabled, onChange }: { name: string; options: Option[]; value: string; empty?: string; disabled?: boolean; onChange: (value: string) => void }) {
  // Radix keeps "" for "nothing chosen", so every value gets a sign in front.
  const known = options.some((o) => o.value === value)
  return (
    <Select.Root value={known ? `=${value}` : ""} disabled={disabled} onValueChange={(v) => v && onChange(v.slice(1))}>
      <Select.Trigger className="menu-button" aria-label={name}><Select.Value placeholder={empty} /><Select.Icon asChild><span><Path d="M8 10l4-4 4 4M8 14l4 4 4-4" /></span></Select.Icon></Select.Trigger>
      <Select.Portal>
        <Select.Content className="menu-list" position="popper" sideOffset={6} collisionPadding={12}>
          <Select.Viewport className="menu-view">
            {options.length === 0 && <p className="menu-none">Nothing to choose here.</p>}
            {options.map((o) => (
              <Select.Item key={o.value} value={`=${o.value}`} className="menu-item" textValue={o.text}>
                <span className="menu-text"><Select.ItemText>{o.text}</Select.ItemText>{o.note && <small>{o.note}</small>}</span>
                <Select.ItemIndicator className="menu-tick"><Path d="M5 12.5l4.5 4.5L19 7" /></Select.ItemIndicator>
              </Select.Item>))}
          </Select.Viewport>
        </Select.Content>
      </Select.Portal>
    </Select.Root>
  )
}
