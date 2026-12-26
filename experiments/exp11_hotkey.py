"""Is a global shortcut free? RegisterHotKey fails when another running program already holds it. Holds each one for a moment only."""
import ctypes
MODS, KEYS = {"alt": 1, "ctrl": 2, "shift": 4, "win": 8}, {"space": 0x20, "f8": 0x77, "f9": 0x78, "`": 0xC0, "/": 0xBF, ".": 0xBE, "enter": 0x0D}
for combo in ("ctrl+alt+space", "ctrl+shift+space", "alt+space", "win+space", "ctrl+space", "alt+`", "ctrl+alt+/", "ctrl+alt+.", "ctrl+alt+enter", "f8", "f9"):
    *mods, key = combo.split("+")
    ok = ctypes.windll.user32.RegisterHotKey(None, 1, sum(MODS[m] for m in mods) | 0x4000, KEYS[key])
    print(f"{combo:18}", "free" if ok else f"taken (error {ctypes.windll.kernel32.GetLastError()})")
    if ok: ctypes.windll.user32.UnregisterHotKey(None, 1)
