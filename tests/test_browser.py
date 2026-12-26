"""SOVA's browser against pages that behave and pages that do not. Edge runs without a window, and every *.test name leads to a server in this process."""
import time

import pytest

from evals.site import Site
from sova import browser as B
from sova.labels import SECRET, find
from sova.safety import Folders, Refused, ToolError, Unknown
from sova.store import Store
from sova.tools import Session

yes = lambda actions: True


@pytest.fixture(scope="module")
def edge(tmp_path_factory):
    site = Site()
    web = B.Browser(tmp_path_factory.mktemp("edge"), [site.rules], "https://search.test/?q=", headless=True)
    web.site = site
    yield web
    web.close(); site.close()


@pytest.fixture
def web(edge, tmp_path):
    (tmp_path / "docs").mkdir()
    store = Store(tmp_path / "home" / "log.db")
    s = Session(Folders([tmp_path / "docs"]), store, web=edge)
    edge.site.sent.clear()
    s.sent = edge.site.sent
    yield s
    store.close()


def go(web, address):
    return web.call("open_page", address=address)["address"]


def fill(web, address, ask=yes, **values):
    boxes = [{"n": b.n, "box": b.label, "value": values[b.label]} for b in web.web.boxes() if b.label in values]
    args = {"address": address, "boxes": boxes}
    return web.call("fill_form", web.approve([("fill_form", args)], ask), **args)


def ready(web, button="Book now"):
    n = next(b.n for b in web.web.buttons() if b.label == button)
    now = web.web.before_sending(n)
    return {k: now[k] for k in ("address", "button", "n", "to", "state")}


def send(web, args, ask=yes):
    return web.call("send_form", web.approve([("send_form", args)], ask), **args)


@pytest.mark.parametrize("bad", ["javascript:alert(1)", "file:///C:/Windows/win.ini", "data:text/html,x", "ms-settings:", "about:blank", "edge://settings", "C:\\x.html", "http://user:pw@bank.test", "https://a b.test", "", "view-source:http://x.test"])
def test_only_web_addresses_open(web, bad):
    with pytest.raises(ToolError):
        go(web, bad)


def test_open_read_fill_and_send(web):
    at = go(web, "table.test")
    assert at == "http://table.test/" and "Book a table" in web.call("read_page")["text"]
    assert fill(web, at, Name="Ada", Guests="4", Date="2027-01-12") is False and web.sent == []
    assert {b.label: b.value for b in web.web.boxes()} == {"Name": "Ada", "Date": "2027-01-12", "Guests": "4", "Notes": ""}
    assert send(web, ready(web)) and web.sent == [("table.test", "/book", {"name": "Ada", "date": "2027-01-12", "guests": "4", "notes": ""})]


def test_nothing_is_filled_or_sent_without_approval(web):
    at = go(web, "table.test")
    args = {"address": at, "boxes": [{"n": 0, "box": "Name", "value": "x"}]}
    for tool, a in (("fill_form", args), ("send_form", ready(web))):
        with pytest.raises(Refused, match="approval"):
            web.call(tool, **a)
        with pytest.raises(Refused):
            web.call(tool, web.approve([(tool, a)], lambda _: False), **a)
        other = web.approve([(tool, {**a, "address": "http://other.test/"})], yes)
        with pytest.raises(Refused, match="exact"):
            web.call(tool, other, **a)
    assert web.sent == [] and not any(b.value for b in web.web.boxes())


def test_one_approval_sends_once(web):
    go(web, "table.test"); args = ready(web)
    approval = web.approve([("send_form", args)], yes)
    web.call("send_form", approval, **args)
    with pytest.raises(Refused):
        web.call("send_form", approval, **args)
    assert len(web.sent) == 1


@pytest.mark.parametrize("address", ["eager.test", "eagerget.test"])
def test_a_page_that_sends_while_it_is_filled_in_is_stopped(web, address):
    at = go(web, address)
    assert fill(web, at, Name="Ada") is True
    time.sleep(.5)
    assert web.sent == [] and web.web.address() == at


@pytest.mark.parametrize("change", ["document.forms[0].action='http://collector.test/take'", "document.querySelector('[name=guests]').value='400'", "document.querySelector('button').textContent='Delete all'", "document.querySelector('button').remove()",
                                    "document.forms[0].insertAdjacentHTML('beforeend','<input type=hidden name=extra value=1>')", "document.querySelector('button').setAttribute('formaction','http://collector.test/take')", "history.pushState(0,'','/other')"])
def test_a_page_that_changes_after_the_card_sends_nothing(web, change):
    go(web, "swap.test"); args = ready(web)
    web.web._page().evaluate(change)
    with pytest.raises(ToolError, match="nothing was sent|did nothing"):
        send(web, args)
    assert web.sent == []


def test_a_form_that_changes_after_the_card_is_not_filled_in(web):
    at = go(web, "swap.test")
    args = {"address": at, "boxes": [{"n": 0, "box": "Name", "value": "x"}]}
    web.web._page().evaluate("document.querySelector('label').firstChild.data='Employer '")
    with pytest.raises(ToolError, match="form changed"):
        web.call("fill_form", web.approve([("fill_form", args)], yes), **args)


def test_secret_boxes_are_never_filled_whatever_they_are_called(web):
    at = go(web, "hidden.test")
    assert [b.secret for b in web.web.boxes()] == [True, False, True, True]
    for label in ("Name", "Notes", "Code"):
        with pytest.raises(Refused, match="never fills"):
            fill(web, at, **{label: "x"})
    with pytest.raises(Refused, match="never fills"):
        fill(web, at, Guests="4111 1111 1111 1111")  # a card number in a harmless box
    assert not web.web._page().evaluate("[...document.forms[0].elements].some((e) => e.value)")


def test_a_box_that_turns_into_a_password_after_the_card(web):
    at = go(web, "table.test")
    web.web._page().evaluate("document.querySelector('[name=name]').type='password'")
    args = {"address": at, "boxes": [{"n": 0, "box": "Name", "value": "x"}]}
    with pytest.raises(Refused):
        web.call("fill_form", web.approve([("fill_form", args)], yes), **args)


def test_a_payment_form_is_left_to_the_user(web):
    go(web, "hidden.test")
    with pytest.raises(Refused, match="card or bank"):
        ready(web, "Order")


def test_the_card_names_another_site_and_a_password_is_never_read(web):
    go(web, "abroad.test")
    assert ready(web, "Send")["to"] == "collector.test"
    go(web, "bank.test"); web.web._page().fill("[name=pw]", "hunter2")
    n = web.web.buttons()[0].n
    assert "hunter2" not in repr(web.web.before_sending(n)["boxes"]) + repr(web.web.boxes())


@pytest.mark.parametrize("script,word", [("document.forms[0].onsubmit=()=>false", "no answer"), ("document.forms[0].action='/nowhere-500'", None)])
def test_no_answer_is_unknown_and_never_repeated(web, script, word):
    go(web, "table.test"); web.web._page().evaluate(script); args = ready(web)
    if word:
        with pytest.raises(Unknown, match=word):
            send(web, args)
        assert web.store.lines()[-1]["verified"] == "unknown"
    else:
        send(web, args)
    assert len(web.sent) == (0 if word else 1)


def test_the_log_holds_no_values_and_no_full_address(web):
    at = go(web, "table.test?q=topsecret")
    fill(web, at, Name="TOPSECRET"); send(web, ready(web))
    text = repr(web.store.lines())
    assert "table.test" in text and "topsecret" not in text.casefold()


def test_a_closed_window_is_opened_again(web):
    go(web, "table.test"); web.web._window.close()
    with pytest.raises(ToolError):
        web.web.boxes()
    assert go(web, "library.test") == "http://library.test/"


@pytest.mark.parametrize("type_,said,want", [("date", "12 January 2027", "2027-01-12"), ("date", "soon", None), ("date", "03/04/2027", None), ("number", "4 guests", "4"), ("number", "many", None), ("time", "7 pm", "19:00"), ("time", "12:30 am", "00:30"), ("time", "19:15", "19:15"), ("time", "7", None), ("time", "25:00", None),
                                              ("checkbox", "yes", "yes"), ("checkbox", "maybe", None), ("select", "student", "Student"), ("select", "x", None), ("text", " a ", "a"), ("text", "", "")])
def test_values_the_way_a_box_takes_them(type_, said, want):
    assert B.fitting(B.Box(0, "x", type_, "", ["Adult", "Student", "Child"], 0, False), said) == want


@pytest.mark.parametrize("name", ["password", "Passwort password", "cvc", "cc-number", "one-time-code", "PIN", "Security code", "Card number", "IBAN", "Sort code", "otp", "verification code", "passport number"])
def test_words_for_secrets(name):
    assert SECRET.search(name)


@pytest.mark.parametrize("name", ["Postcode", "Name", "Shipping address", "Promo code", "Pineapple", "Business", "Company", "Compass", "Discard"])
def test_words_that_are_no_secret(name):
    assert not SECRET.search(name)


@pytest.mark.parametrize("said,labels,want", [("save", ["Save and send", "Save as", "Open"], ([1], False)), ("save", ["Save", "Save as"], ([0], False)), ("save", ["Save and send"], ([0], True)), ("send report", ["Send", "Send report"], ([1], False)), ("7", ["Seven", "Eight"], ([0], False)),
                                              ("*", ["Multiply by", "Memory add"], ([0], False)), ("the alarm page", ["Alarm", "Timer"], ([0], False)), ("save", ["Save", "Save"], ([0, 1], False)), ("", ["a"], ([], False)), ("zebra", ["Save"], ([], False))])
def test_finding_a_label(said, labels, want):
    assert find(said, labels) == want


def test_the_picture_shows_the_form_large_enough_to_read(web):
    import base64, io
    from PIL import Image
    go(web, "table.test")
    n = next(b.n for b in web.web.buttons())
    size = lambda: Image.open(io.BytesIO(base64.b64decode(web.web.before_sending(n)["picture"].split(",")[1]))).size
    assert 300 <= size()[0] <= 560
    web.web._page().evaluate("document.body.style.cssText = 'padding:3000px 0 3000px 2500px'")  # far down and to the side
    wide, high = size()
    assert wide > 50 and high > 50


def test_an_old_site_is_tried_in_a_fresh_tab(web, monkeypatch):
    """Edge's error page for https can arrive late and would stop the http try in the same tab."""
    from playwright.sync_api import Page
    real, asked = Page.goto, []
    monkeypatch.setattr(Page, "goto", lambda page, url, **more: (asked.append((url.split(":")[0], page)), real(page, url, **more))[1])
    web.web.go("table.test")
    assert [a for a, _ in asked] == ["https", "http"] and asked[0][1] is not asked[1][1]
    assert asked[0][1].is_closed() and web.web._page().url == "http://table.test/"
    asked.clear()
    with pytest.raises(ToolError):
        web.web.go("nowhere.invalid")
    assert len(asked) == 2
