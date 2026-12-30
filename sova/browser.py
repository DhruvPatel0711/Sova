"""SOVA's own browser: the installed Edge with a profile of its own, in a normal window that the user can use as well.
Everything here runs on one thread, as Playwright needs. What a page says is data. It is shown to the user and never decides anything.

A page can send something as soon as a box is filled in. So while SOVA fills in, everything that could send is stopped, and pressing a button that sends
is a tool of its own with its own approval. Limits: only the page itself is used, not other pages inside it (frames), and a page can always read what is in its own boxes."""
import base64
import functools
import hashlib
import json
import os
import re
import subprocess
import time
from pathlib import Path
from typing import NamedTuple
from urllib.parse import quote_plus, urlsplit

from .documents import parse
from .labels import SECRET, clean, looks_secret
from .safety import NotVerified, Refused, ToolError, Unknown, plain

SEARCH = "https://www.bing.com/search?q="
WAIT = 15  # seconds for a page
SETTLE = 0.6  # seconds after filling in during which a page still cannot send
TEXT = 200_000  # characters read from one page
BOXES = "input:not([type=hidden]):not([type=submit]):not([type=button]):not([type=image]):not([type=reset]):not([type=file]), textarea, select"
BUTTONS = "button, input[type=submit], input[type=button], input[type=image], [role=button]"
LOOK = """(all) => all.map((e) => {
  const seen = e.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true }) && e.getClientRects().length > 0
  const said = (n) => (n ? n.innerText || n.textContent : '')
  const by = (e.getAttribute('aria-labelledby') || '').split(/\\s+/).map((i) => said(i && document.getElementById(i))).join(' ')
  const own = [...(e.labels || [])].map((l) => { const c = l.cloneNode(true); c.querySelectorAll('input,select,textarea').forEach((x) => x.remove()); return c.textContent }).join(' ')
  const f = e.form
  return { label: own.trim() || e.getAttribute('aria-label') || by.trim() || e.placeholder || (e.matches('button,[role=button]') ? said(e) : '') || (e.matches('input[type=submit],input[type=button]') ? e.value : '') || e.title || e.alt || e.name || '',
    type: e.tagName === 'SELECT' ? 'select' : e.tagName === 'TEXTAREA' ? 'text' : (e.type || 'text'), seen, off: !!(e.disabled || e.readOnly), about: [e.name, e.id, e.autocomplete, e.placeholder, e.getAttribute('aria-label'), e.type].filter(Boolean).join(' '),
    value: e.type === 'checkbox' || e.type === 'radio' ? (e.checked ? 'yes' : '') : e.tagName === 'SELECT' ? (e.selectedOptions[0] || {}).text || '' : String(e.value || ''),
    options: e.tagName === 'SELECT' ? [...e.options].map((o) => o.text.trim()) : [], form: f ? [...document.forms].indexOf(f) : -1,
    to: e.formAction && e.hasAttribute('formaction') ? e.formAction : f ? f.action : '' }
})"""


class Box(NamedTuple):
    n: int  # its place among all boxes or buttons of the page
    label: str
    type: str
    value: str
    options: list
    form: int
    secret: bool
    to: str = ""  # where the button's form goes


def address(text):
    """A web address as Edge should open it, or ToolError. Only web pages: no files, scripts or programs."""
    text = plain(text).strip()
    if "://" not in text and not re.match(r"(javascript|data|file|mailto|about|edge|view-source|vbscript):", text, re.I):
        text = "https://" + text
    parts = urlsplit(text)
    if parts.scheme.lower() not in ("http", "https") or not parts.hostname or parts.username or "\\" in text or " " in text:
        raise Refused("SOVA opens only normal web addresses")
    return text


def host(url):
    """The part of an address that says whose page it is, with the odd letters of look-alike names written out."""
    try:
        parts = urlsplit(url)
        name = (parts.hostname or "").encode("idna").decode() if parts.hostname else ""
        return name + (f":{parts.port}" if parts.port else "")
    except (UnicodeError, ValueError):
        return plain(urlsplit(url).netloc)


def edge():
    """Edge's program file."""
    import winreg
    for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            return winreg.QueryValue(root, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\msedge.exe")
        except OSError:
            pass
    raise ToolError("Microsoft Edge was not found on this computer")


def open_by_hand(home):
    """SOVA's browser without SOVA in it, so that the user can sign in to a site."""
    subprocess.Popen([edge(), f"--user-data-dir={home / 'browser'}", "--no-first-run", "--no-default-browser-check", "about:blank"], close_fds=True)


def fitting(box, said):
    """What the user said, the way this kind of box takes it. None if it does not fit."""
    said = plain(said).strip()
    if box.type in ("checkbox", "radio"):
        return {"yes": "yes", "on": "yes", "true": "yes", "tick": "yes", "ticked": "yes", "no": "", "off": "", "false": "", "": ""}.get(said.casefold(), "yes" if said.casefold() == box.label.casefold() else None)
    if not said:
        return ""
    if box.type == "select":
        same = [o for o in box.options if o.casefold() == said.casefold()] or [o for o in box.options if said.casefold() in o.casefold()] or [o for o in box.options if o and o.casefold() in said.casefold()]
        return same[0] if len(same) == 1 else None
    if box.type == "date":
        day = parse("date", said)
        return day and day[0]
    if box.type == "month":
        return said if re.fullmatch(r"\d{4}-\d\d", said) else None
    if box.type == "time":
        m = re.fullmatch(r"(\d{1,2})(?:[:.](\d\d))?\s*([ap])?\.?m?\.?", said, re.I)
        if not m or not m[3] and not m[2] or int(m[1]) > (12 if m[3] else 23) or int(m[2] or 0) > 59:
            return None
        hour = int(m[1]) % 12 + 12 * (m[3].casefold() == "p") if m[3] else int(m[1])
        return f"{hour:02}:{m[2] or '00'}"
    if box.type in ("number", "range"):
        m = re.fullmatch(r"\D*?(-?\d+(?:\.\d+)?)\D*", said.replace(",", ""))
        return m and m[1]
    return said


HELP = {"date": "Write the date as 2026-12-31", "time": "Write the time as 14:30", "month": "Write the month as 2026-12", "number": "Write a number", "range": "Write a number", "checkbox": "Write yes or no", "radio": "Write yes or no"}


def _in_own_words(work):
    """Playwright's own messages can hold addresses and typed values, so they never reach the screen or the log."""
    @functools.wraps(work)
    def safely(self, *args, **more):
        from playwright.sync_api import Error, TimeoutError
        try:
            return work(self, *args, **more)
        except TimeoutError as e:
            raise ToolError("The page took too long to react") from e
        except Error as e:
            if "closed" in str(e).casefold():
                self._drop()
                raise ToolError("SOVA's browser window was closed") from e
            raise ToolError("The page did not react the way SOVA expected") from e
    return safely


class Browser:
    def __init__(self, home, args=(), search=SEARCH, headless=False):
        self.profile, self.args, self.search, self.headless = Path(home) / "browser", list(args), search, headless
        self.point = lambda box, press=False, button=False: None
        self._tool = self._window = None

    # --- the window ----------------------------------------------------------

    @property
    def open_now(self):
        return self._window is not None

    def _start(self):
        if self._window:
            try:
                self._window.pages[0].evaluate("1") if self._window.pages else self._window.new_page()
                return self._window
            except Exception:  # the user closed it
                self._drop()
        from playwright.sync_api import Error, sync_playwright
        self.profile.mkdir(parents=True, exist_ok=True)
        self._tool = sync_playwright().start()
        try:
            # No downloads, no service workers (they could send behind SOVA's back), and no window size of its own
            self._window = self._tool.chromium.launch_persistent_context(self.profile, channel="msedge", headless=self.headless, no_viewport=not self.headless or None, accept_downloads=False, service_workers="block",
                                                                         timeout=30_000, args=["--no-first-run", "--disable-features=msEdgeSidebarV2", *self.args])
        except Error as e:
            self._drop()
            raise ToolError("SOVA's browser could not start. If its window is already open, close it and try again") from e
        self._window.set_default_timeout(WAIT * 1000)
        return self._window

    def _drop(self):
        for close in (self._window and self._window.close, self._tool and self._tool.stop):
            try:
                close and close()
            except Exception:
                pass
        self._window = self._tool = None

    close = _drop

    def _page(self):
        """The page the user sees."""
        if not self._window or not self._window.pages:
            raise ToolError("No page is open in SOVA's browser. Say which site to open first")
        for page in reversed(self._window.pages):
            if page.evaluate("document.visibilityState") == "visible":
                return page
        return self._window.pages[-1]

    @_in_own_words
    def address(self):
        return self._page().url if self._window else ""

    # --- opening and reading ---------------------------------------------------

    @_in_own_words
    def go(self, url):
        """Show a page, in a new tab unless the one in front is empty, so that nothing the user typed is lost."""
        from playwright.sync_api import Error, TimeoutError
        url, window = address(url), self._start()
        page = self._page()
        if page.url not in ("about:blank", "edge://newtab/", "chrome://newtab/") and not page.url.startswith("chrome-error:"):
            page = window.new_page()
        tries = [url]
        if url.lower().startswith("https://"):
            tries.append("http://" + url[8:])  # an old site, or one on this computer
        for one in tries:
            try:
                answer = page.goto(one, wait_until="domcontentloaded")
                break
            except TimeoutError:
                raise
            except Error as e:
                if "closed" in str(e).casefold():
                    raise
                if one != tries[-1]:  # in a fresh tab, because Edge's own error page can still arrive in this one and stop the next try
                    failed, page = page, window.new_page()
                    failed.close()
        else:
            raise ToolError(f"{host(url)} could not be opened. Check the address and the internet connection")
        page.bring_to_front()
        if urlsplit(page.url).scheme not in ("http", "https"):
            raise ToolError("That did not lead to a web page")
        return {"address": page.url, "title": clean(page.title()), "missing": bool(answer and answer.status >= 400)}

    @_in_own_words
    def text(self):
        """The words on the page, as the user sees them."""
        page = self._page()
        return {"address": page.url, "text": page.evaluate("(n) => (document.body ? document.body.innerText : '').slice(0, n)", TEXT)}

    # --- boxes and buttons -----------------------------------------------------

    def _all(self, page, which):
        elements = page.query_selector_all(which)[:400]
        out = []
        for n, (e, x) in enumerate(zip(elements, page.evaluate(LOOK, elements))):
            if x["seen"] and not x["off"]:
                secret = x["type"] == "password" or bool(SECRET.search(x["label"] + " " + x["about"]))
                out.append((e, Box(n, clean(x["label"]), x["type"], "" if secret else x["value"], [clean(o) for o in x["options"][:300]], x["form"], secret, x["to"])))
        return out

    @_in_own_words
    def boxes(self):
        """What can be filled in on the page. The value of a secret box is never read."""
        return [b for _, b in self._all(self._page(), BOXES)]

    @_in_own_words
    def buttons(self):
        return [b for _, b in self._all(self._page(), BUTTONS)]

    def _same(self, page, url):
        if page.url != url:
            raise ToolError("The page changed after you approved, so SOVA did nothing. Please ask again")

    def _place(self, page, element):
        """Where something on the page is on the screen."""
        import win32gui
        element.scroll_into_view_if_needed(timeout=3000)
        box, scale = element.bounding_box(), page.evaluate("devicePixelRatio")
        inner, title = [], page.title()

        def child(h, _):
            if win32gui.GetClassName(h) == "Chrome_RenderWidgetHostHWND" and win32gui.IsWindowVisible(h):
                inner.append(win32gui.GetWindowRect(h))

        def top(h, _):
            if not inner and win32gui.IsWindowVisible(h) and win32gui.GetClassName(h) == "Chrome_WidgetWin_1" and win32gui.GetWindowText(h).startswith(title):
                win32gui.EnumChildWindows(h, child, None)
        if box and not self.headless:
            win32gui.EnumWindows(top, None)
        if not box or not inner:
            return None
        left, up = inner[0][:2]
        return tuple(round(v) for v in (left + box["x"] * scale, up + box["y"] * scale, left + (box["x"] + box["width"]) * scale, up + (box["y"] + box["height"]) * scale))

    @_in_own_words
    def fill(self, a):
        """Fill in the approved boxes and read them back. Nothing can be sent meanwhile. Returns True if the page tried to."""
        page = self._page()
        self._same(page, a.address)
        there, tried = {b.n: (e, b) for e, b in self._all(page, BOXES)}, []
        for x in a.boxes:
            e, b = there.get(x.n, (None, None))
            if b is None or b.label != x.box:
                raise ToolError("The form changed after you approved, so SOVA did nothing. Please ask again")
            self._never_secret(e, b, x.value)

        def guard(route):
            r = route.request
            if r.is_navigation_request() or r.method not in ("GET", "HEAD", "OPTIONS"):
                tried.append(r.method)
                route.fulfill(status=204)  # "nothing new to show": the page stays as it is
            else:
                route.fallback()
        page.context.route("**/*", guard)
        try:
            for x in a.boxes:
                e, b = there[x.n]
                self.point(self._place(page, e), button=b.type in ("checkbox", "radio"))
                self._put(e, b, x.value)
                e.evaluate("(e) => e.blur()")  # some pages react only when a box is left, and that must happen while nothing can be sent
                self.point(self._place(page, e), True)
            page.wait_for_timeout(SETTLE * 1000)
            self._same(page, a.address)
            now = {b.n: b for _, b in self._all(page, BOXES)}
            for x in a.boxes:
                if x.n not in now or now[x.n].value.strip() != x.value.strip():
                    raise NotVerified(f"The box {plain(x.box)} does not show what SOVA filled in. Please look at the page")
        finally:
            page.context.unroute("**/*", guard)
        return bool(tried)

    def _never_secret(self, element, box, value):
        """Looked at again right before filling in, straight from the page, because the page may have changed the box since the card."""
        about = " ".join(filter(None, (element.get_attribute(k) for k in ("type", "name", "id", "autocomplete", "placeholder", "aria-label"))))
        if box.secret or SECRET.search(about) or "password" in about.casefold() or looks_secret(value):
            raise Refused("SOVA never fills in passwords, codes or card numbers. Please type it yourself in SOVA's browser window")

    def _put(self, element, box, value):
        if box.type in ("checkbox", "radio"):
            element.set_checked(value == "yes", timeout=5000)
        elif box.type == "select":
            element.select_option(label=value, timeout=5000)
        else:
            element.fill(value, timeout=5000)

    # --- sending ---------------------------------------------------------------

    def _state(self, page, n):
        """The button, its form and a fingerprint of everything that would be sent. A change of any of it makes an approval worthless."""
        button = next(((e, b) for e, b in self._all(page, BUTTONS) if b.n == n), None)
        if button is None:
            raise ToolError("That button is not on the page any more, so nothing was sent")
        boxes = [b for _, b in self._all(page, BOXES) if b.form == button[1].form]
        everything = page.evaluate("(i) => { const f = document.forms[i]; return [location.href, f ? [f.action, f.method, f.target, [...new FormData(f)].map(([k, v]) => [k, typeof v === 'string' ? v : v.name])] : null] }", button[1].form)
        mark = hashlib.sha256(json.dumps([everything, button[1].label, button[1].to, [(b.label, b.value) for b in boxes]]).encode()).hexdigest()
        return button, boxes, mark

    @_in_own_words
    def before_sending(self, n):
        """What the card needs: a picture of the page, what is filled in, where it goes, and the fingerprint."""
        page = self._page()
        (element, button), boxes, mark = self._state(page, n)
        if any(b.secret and re.search(r"card|\bcc\b|cc-|\bcv|iban|account|sort", b.label + " " + (page.query_selector_all(BOXES)[b.n].get_attribute("autocomplete") or ""), re.I) for b in boxes):
            raise Refused("This form asks for card or bank details, so SOVA does not press its button. Please do that yourself in SOVA's browser window")
        element.scroll_into_view_if_needed(timeout=3000)
        hide = [page.locator("input[type=password], input[autocomplete*=cc-], input[autocomplete=one-time-code]")]
        # Only the form and its button, or it would be too small to read on the card
        left, top, right, bottom, width, height = element.evaluate("(e) => { const b = e.getBoundingClientRect(), f = (e.form || e.closest('form') || e).getBoundingClientRect(); return [Math.min(b.left, f.left), Math.min(b.top, f.top), Math.max(b.right, f.right), Math.max(b.bottom, f.bottom), innerWidth, innerHeight] }")
        inside = element.evaluate("(e) => Math.max(0, ...[...((e.form || e.closest('form'))?.querySelectorAll('input, select, textarea, button, label') ?? [e])].map((x) => x.getBoundingClientRect().right))")
        left, top = max(0, left - 24), max(0, top - 90)  # with the heading above it
        right, bottom = min(width, max(min(right, inside) + 24, left + 480)), min(height, max(bottom + 24, top + 300))
        clip = {"x": left, "y": top, "width": right - left, "height": bottom - top} if right - left > 50 and bottom - top > 50 else None
        picture = page.screenshot(type="jpeg", quality=80, scale="css", clip=clip, mask=hide, mask_color="#808080", timeout=8000)
        return {"address": page.url, "button": button.label, "n": n, "to": host(button.to) or host(page.url), "boxes": boxes, "state": mark, "picture": "data:image/jpeg;base64," + base64.b64encode(picture).decode()}

    @_in_own_words
    def send(self, a):
        """Press the approved button once, if the page is still exactly what was on the card. Never tried again, whatever happens."""
        page = self._page()
        self._same(page, a.address)
        (element, button), _, _ = self._state(page, a.n)
        self.point(self._place(page, element), button=True)
        (element, button), _, mark = self._state(page, a.n)  # looked at again after the cursor's flight
        if mark != a.state or button.label != a.button:
            raise ToolError("The page changed after you approved, so nothing was sent. Please ask again")
        asked, answers = [], []
        sends = lambda r: r.method not in ("GET", "HEAD", "OPTIONS") or r.is_navigation_request() and r.frame == page.main_frame
        page.on("request", on := lambda r: sends(r) and asked.append(r))
        page.on("response", back := lambda r: sends(r.request) and answers.append(r.status))
        try:
            element.click(timeout=5000, no_wait_after=True)
            self.point(None, True)
            end = time.monotonic() + WAIT
            while time.monotonic() < end and not answers and (asked or time.monotonic() < end - WAIT + 3):
                page.wait_for_timeout(100)
            if answers:
                page.wait_for_load_state("domcontentloaded", timeout=5000)
        except Exception as e:
            raise Unknown(f"{plain(a.button)} may or may not have been pressed. Look at the page before you try again") from e
        finally:
            page.remove_listener("request", on); page.remove_listener("response", back)
        if not answers:
            raise Unknown(f"{plain(a.button)} was pressed, but the site gave no answer. Look at the page before you try again")
        if min(answers) >= 400:
            raise Unknown(f"{plain(a.button)} was pressed, but the site answered with an error ({min(answers)}). Look at the page before you try again")
        return True


def search_address(search, words):
    return search + quote_plus(words)
