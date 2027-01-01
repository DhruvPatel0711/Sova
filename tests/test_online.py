"""The way out to an online model. No network: every call here is a fake, and conftest.py refuses any other address than this computer."""
import json
import socket
import threading
import time

import pytest

from sova import online as G
from sova.safety import ToolError

MODEL, SAY = "openai/gpt-oss-120b", [{"role": "user", "content": "hello"}]


class Net:
    def __init__(self, tmp_path, *replies):
        self.now, self.sent, self.replies, self.path = 1000.0, [], list(replies), tmp_path / "calls.db"

    def open(self, **more):
        def send(provider, body):
            self.sent.append(body)
            r = self.replies.pop(0) if self.replies else 200
            if isinstance(r, Exception): raise r
            status, headers = r if isinstance(r, tuple) else (r, {})
            return status, headers, json.dumps({"choices": [{"message": {"content": "hi"}}], "usage": {"total_tokens": 100}})
        return G.Gate(self.path, send, lambda: self.now, lambda s: setattr(self, "now", self.now + s), **more)


def ask(gate, n, model=MODEL):
    return gate.ask(model, [{"role": "user", "content": f"hello {n}"}])


def test_experiments_send_the_same_question_once_also_after_a_restart(tmp_path):
    net = Net(tmp_path)
    assert [net.open(answers=tmp_path / "answers.db").ask(MODEL, SAY) for _ in range(3)] == ["hi"] * 3 and len(net.sent) == 1


def test_sova_keeps_no_answer_and_no_request(tmp_path):
    net = Net(tmp_path)
    assert [net.open().ask(MODEL, [{"role": "user", "content": "my own words"}]) for _ in range(2)] == ["hi"] * 2 and len(net.sent) == 2
    assert b"my own words" not in net.path.read_bytes() and b"hi" not in net.path.read_bytes()


def test_only_free_models(tmp_path):
    net = Net(tmp_path)
    with pytest.raises(G.Stop): net.open().ask("gemini-4-carbon", SAY)
    assert net.sent == []


def test_a_task_has_a_limit(tmp_path):
    net = Net(tmp_path); gate = net.open()
    for n in range(G.TASK): ask(gate, n)
    with pytest.raises(G.Stop): ask(gate, "more")
    assert len(net.sent) == G.TASK
    gate.new_task(); ask(gate, "more")


def test_the_day_is_counted_across_restarts(tmp_path):
    net = Net(tmp_path); day = G.MODELS[MODEL][2]
    for n in range(day): ask(net.open(), n)
    with pytest.raises(G.Stop, match="today"): ask(net.open(), "more")
    net.now += 86401; ask(net.open(), "more")
    assert len(net.sent) == day + 1


def test_a_full_minute_waits(tmp_path):
    net = Net(tmp_path); gate = net.open(); begin = net.now
    for n in range(G.MODELS[MODEL][1] + 1): ask(gate, n)
    assert net.now - begin >= 60


def test_a_question_that_cannot_fit_is_not_sent(tmp_path):
    net = Net(tmp_path)
    with pytest.raises(G.Stop): net.open().ask(MODEL, [{"role": "user", "content": "x" * 20000}])
    assert net.sent == []


def test_too_many_requests_is_tried_once_more_then_stops(tmp_path):
    net = Net(tmp_path, (429, {"retry-after": "5"})); assert ask(net.open(), 1) == "hi" and len(net.sent) == 2
    net = Net(tmp_path / "..", *[(429, {"retry-after": "5"})] * 9); net.path = tmp_path / "b.db"
    for _ in range(3):
        with pytest.raises(G.Stop): ask(net.open(), 1)
    assert len(net.sent) == 2
    net = Net(tmp_path, (429, {})); net.path = tmp_path / "c.db"
    with pytest.raises(G.Stop): ask(net.open(), 1)
    assert len(net.sent) == 1


@pytest.mark.parametrize("error", [400, 401, 500, OSError("secret-key")])
def test_an_error_is_never_sent_again(tmp_path, error):
    net = Net(tmp_path, error)
    with pytest.raises(G.Stop) as e: ask(net.open(), 1)
    assert len(net.sent) == 1 and "secret" not in str(e.value) and net.open().used(MODEL, 60)[0] == 1


def test_a_crash_while_sending_still_counts(tmp_path):
    net = Net(tmp_path, RuntimeError())
    with pytest.raises(RuntimeError): ask(net.open(), 1)
    assert net.open().used(MODEL, 60)[0] == 1


@pytest.mark.parametrize("error", [503, OSError()])
def test_a_provider_that_is_down_gets_no_new_questions(tmp_path, error):
    net = Net(tmp_path, *[error] * 9)
    for n in range(5):
        with pytest.raises(G.Stop): ask(net.open(), n)
    assert len(net.sent) == G.FAILS
    net.now += G.DOWN + 1; net.replies = []
    assert ask(net.open(), "later") == "hi"


def test_sova_does_not_wait_for_a_free_minute(tmp_path):
    net = Net(tmp_path); gate = net.open(wait=0); begin = net.now
    for n in range(G.MODELS[MODEL][1]): ask(gate, n)
    with pytest.raises(G.Stop): ask(gate, "more")
    assert net.now == begin
    net = Net(tmp_path, (429, {"retry-after": "5"})); net.path = tmp_path / "b.db"
    with pytest.raises(G.Stop): ask(net.open(wait=0), 1)
    assert len(net.sent) == 1 and net.now == begin


@pytest.mark.parametrize("answer", ["no json", "[]", "{}", '{"choices": []}'])
def test_an_answer_that_cannot_be_read_is_no_crash(tmp_path, answer):
    gate = G.Gate(tmp_path / "calls.db", lambda provider, body: (200, {}, answer))
    with pytest.raises(G.Stop): ask(gate, 1)


@pytest.fixture
def silent(monkeypatch):
    """A provider that takes the call and never answers."""
    server = socket.create_server(("127.0.0.1", 0))
    monkeypatch.setitem(G.HOSTS, "groq", (f"127.0.0.1:{server.getsockname()[1]}", "/"))
    monkeypatch.setattr(G.http.client, "HTTPSConnection", G.http.client.HTTPConnection)
    monkeypatch.setattr(G, "key", lambda provider: "made-up")
    yield
    server.close()


def test_a_call_ends_in_time(silent):
    begin = time.monotonic()
    with pytest.raises(OSError): G.send("groq", {}, seconds=0.5)
    assert time.monotonic() - begin < 3


def test_stop_ends_the_call_and_is_no_failure_of_the_provider(silent, tmp_path):
    gate = G.for_sova(tmp_path / "calls.db")
    for n in range(3):
        gate.new_task(); begin = time.monotonic()
        threading.Timer(0.4, gate.cancel).start()
        with pytest.raises(G.Stop, match="Stopped"): ask(gate, n)
        assert time.monotonic() - begin < 3
    assert gate.used(MODEL, 60)[0] == 3


@pytest.fixture
def slow(monkeypatch):
    """A network where connecting takes 2 seconds. Notes what is sent."""
    class Slow(G.http.client.HTTPConnection):
        sent = []
        def connect(self): time.sleep(2)
        def request(self, *a): self.sent.append(a)
    monkeypatch.setattr(G.http.client, "HTTPSConnection", Slow)
    monkeypatch.setattr(G, "key", lambda provider: "made-up")
    return Slow.sent


def test_slow_connecting_counts_in_the_time_too(slow):
    begin = time.monotonic()
    with pytest.raises(OSError): G.send("groq", {}, seconds=0.3)
    assert time.monotonic() - begin < 1.5
    time.sleep(2)
    assert not slow  # nothing goes out after SOVA gave up


def test_stop_does_not_wait_for_the_connection(slow, tmp_path):
    gate = G.for_sova(tmp_path / "calls.db"); begin = time.monotonic()
    threading.Timer(0.3, gate.cancel).start()
    with pytest.raises(G.Stop, match="Stopped"): ask(gate, 1)
    assert time.monotonic() - begin < 1.5 and not slow


def test_a_stop_while_it_connects_is_not_lost(tmp_path):
    gate = G.for_sova(tmp_path / "calls.db"); gate.cancel()
    with pytest.raises(OSError): gate._opened(None)


def test_no_key_is_no_crash(tmp_path, monkeypatch):
    monkeypatch.setattr(G, "ROOT", tmp_path)
    with pytest.raises(G.Stop): G.key("gemini")


def test_tests_cannot_reach_the_network():
    with pytest.raises(AssertionError, match="network"): socket.create_connection(("192.0.2.1", 443), 1)


def test_an_error_of_the_provider_can_be_told_apart(tmp_path):
    with pytest.raises(G.Busy): ask(Net(tmp_path, 503).open(), 1)


def test_the_loop_waits_for_a_free_minute_and_stop_ends_the_wait(tmp_path):
    net = Net(tmp_path); gate = net.open(wait=60)
    for n in range(4): ask(gate, n, G.MODEL)
    before = net.now
    ask(gate, 4, G.MODEL)
    assert 50 < net.now - before <= 62 and len(net.sent) == 5
    for n in range(5, 8): ask(gate, n, G.MODEL)
    gate.sleep = lambda s: gate.cancel()
    with pytest.raises(G.Stop, match="Stopped"): ask(gate, 9, G.MODEL)
    assert len(net.sent) == 8


def test_stop_ends_the_wait_after_too_many_requests(tmp_path):
    net = Net(tmp_path, (429, {"retry-after": "55"})); gate, naps = net.open(), []
    gate.sleep = lambda s: (naps.append(s), gate.cancel())
    with pytest.raises(G.Stop, match="Stopped"): ask(gate, 1)
    assert sum(naps) <= 2 and len(net.sent) == 1


def test_a_question_waits_only_as_long_as_it_may(tmp_path):
    net = Net(tmp_path); gate = net.open()
    for n in range(4): ask(gate, n, G.MODEL)
    before = net.now
    with pytest.raises(G.Stop, match="minute"): gate.ask(G.MODEL, SAY, wait=10)
    assert net.now - before <= 12 and len(net.sent) == 4 and "wait" not in net.sent[0]
    net.replies = [(429, {"retry-after": "30"})]
    with pytest.raises(G.Stop, match="too many"): gate.ask(MODEL, SAY, wait=10)


def test_the_app_waits_only_in_the_loop(tmp_path):
    assert G.for_sova(tmp_path / "a.db").wait == 0 and G.for_sova(tmp_path / "b.db", wait=60).wait == 60


def test_the_loop_gives_an_answer_more_time(tmp_path, monkeypatch):
    times = []
    monkeypatch.setattr(G, "send", lambda provider, body, seconds, opened: times.append(seconds) or (200, {}, '{"choices": [{"message": {"content": "hi"}}]}'))
    ask(G.for_sova(tmp_path / "a.db"), 1); ask(G.for_sova(tmp_path / "a.db", wait=60, seconds=30), 1)
    assert times == [10, 30]


# --- a company the user chose ------------------------------------------------

from sova import keys
from sova.keys import COMPANIES
from sova.online import Service

GROQ = Service(COMPANIES["Groq"], "some-model", key="My Groq")


class Company:
    """Answers in place of the internet. Keeps where each call went and with which key."""
    def __init__(self, *replies): self.got, self.replies = [], list(replies)

    def __call__(self, address, secret, path, headers, body):
        self.got.append((address, secret, path, headers, body))
        r = self.replies.pop(0) if self.replies else 200
        if isinstance(r, Exception): raise r
        status, headers, answer = r if isinstance(r, tuple) else (r, {}, b'{"usage": {"total_tokens": 50}}')
        return status, headers, answer


@pytest.fixture
def company(tmp_path):
    keys.put("My Groq", COMPANIES["Groq"], "made-up")
    def opened(*replies, what="requests", clock=lambda: 1000.0):
        gate = G.Gate(tmp_path / "calls.db", clock=clock, wait=0, what=what)
        gate.post = Company(*replies)
        return gate
    return opened


def call(gate, service=GROQ, body=b"{}"):
    return gate.call(service, "/chat/completions", {}, body)


def test_a_call_goes_to_the_address_saved_with_the_key_and_sound_stays_whole(company):
    gate = company((200, {"content-type": "audio/wav"}, b"RIFF\xff\x00"))
    assert call(gate) == ({"content-type": "audio/wav"}, b"RIFF\xff\x00")
    assert gate.post.got[0][:3] == (COMPANIES["Groq"], "made-up", "/chat/completions")


@pytest.mark.parametrize("service", [Service("https://evil.example/v1", "m", key="My Groq"), Service(COMPANIES["Groq"], "m", key="gone")])
def test_a_key_never_goes_to_another_address(company, service):
    gate = company()
    with pytest.raises(G.Stop, match="key"): call(gate, service)
    assert not gate.post.got and gate.used("My Groq | ", 60)[0] == 0


def test_the_limit_belongs_to_the_key_whatever_the_model_or_the_need(company):
    first, second = company(), company(what="speech")
    small = lambda model: Service(COMPANIES["Groq"], model, key="My Groq", limits=(None, 3, None, None))
    call(first, small("a")); call(second, small("b")); call(first, small("c"))
    with pytest.raises(G.Stop, match="today"): call(second, small("a"))
    keys.put("My Groq 2", COMPANIES["Groq"], "other")  # another name that begins the same way counts for itself
    call(first, Service(COMPANIES["Groq"], "a", key="My Groq 2", limits=(None, 3, None, None)))


def test_no_limit_is_possible_but_a_task_still_has_one(company):
    gate = company(); free = Service(COMPANIES["Groq"], "m", key="My Groq", limits=(None,) * 4)
    for _ in range(3):
        gate.new_task()
        for _ in range(G.TASK): call(gate, free, b"x" * 500_000)
        with pytest.raises(G.Stop, match="all its calls"): call(gate, free)
    assert gate.used("My Groq | ", 60)[0] == 3 * G.TASK


@pytest.mark.parametrize("status,said", [(401, "key"), (403, "key"), (404, "some-model"), (400, "400"), (413, "413"), (302, "302")])
def test_a_refused_call_says_why_and_pauses_only_its_own_need(company, status, said):
    gate, other = company((status, {}, b"made-up")), company(what="pictures")
    with pytest.raises(G.Stop, match=said) as e: call(gate)
    assert "made-up" not in str(e.value)
    if status != 302:
        with pytest.raises(G.Stop, match=said): call(gate)
        assert len(gate.post.got) == 1
    call(other)


def refused_form(**error):
    return 400, {}, json.dumps({"error": {"message": "does not match", "code": "json_validate_failed"} | error}).encode()


@pytest.mark.parametrize("outer", [False, True])
def test_an_answer_groq_refuses_for_its_form_goes_to_sovas_own_check(company, outer):
    """gpt-oss-120b left out the outer field in 11 of 38 answers, and each one paused Groq for 10 minutes (2027-01-01)."""
    from sova import planner, services
    said = {"because": "", "choice": "set_volume", "details": {"how": "to a number", "percent": 60}}
    gate = company(refused_form(failed_generation=json.dumps({"answer": said} if outer else said)))
    written = services.write(gate.call, GROQ, [{"role": "system", "content": "a"}, {"role": "user", "content": "b"}], planner.ONLINE["json_schema"]["schema"], 700)
    assert json.loads(written) == said
    call(gate)  # no pause
    assert gate.used("My Groq | ", 60)[0] == 2  # both count


@pytest.mark.parametrize("wrote", ["", '{"because": "cut o', "[]", "5"])
def test_a_refused_answer_that_is_no_form_is_an_error_without_a_pause(company, wrote):
    from sova import planner, services
    gate = company(refused_form(failed_generation=wrote))
    with pytest.raises(ToolError): services.write(gate.call, GROQ, [{"role": "system", "content": "a"}], planner.ONLINE["json_schema"]["schema"], 700)
    call(gate)


@pytest.mark.parametrize("reply", [refused_form(), refused_form(failed_generation=None), refused_form(failed_generation="{}", code="other"), (400, {}, b'{"error": "no"}'), (400, {}, b"[]"), (400, {}, b"\xff")])
def test_any_other_error_400_still_pauses(company, reply):
    gate = company(reply)
    for _ in range(2):
        with pytest.raises(G.Stop, match="400"): call(gate)
    assert len(gate.post.got) == 1


def test_a_new_key_ends_the_pause(company, tmp_path):
    from sova import traces
    gate = company(401)
    with pytest.raises(G.Stop): call(gate)
    with pytest.raises(G.Stop): call(gate)
    traces.end_pause(tmp_path, "My Groq", False)  # no file yet is no crash
    (tmp_path / "home").mkdir(); there = G.Gate(tmp_path / "home" / "online.db", clock=lambda: 1000.0, wait=0); there.post = Company(401)
    with pytest.raises(G.Stop): call(there)
    traces.end_pause(tmp_path / "home", "My Groq", False)
    call(there)
    with pytest.raises(G.Stop): there._block(G.MODEL, 600, "refused")
    traces.end_pause(tmp_path / "home", "Google", True)
    assert not there.db.execute("select * from blocked").fetchall()


def test_stop_ends_only_the_task_it_was_said_in(company):
    gate = company(); gate.new_task(); gate.cancel()
    with pytest.raises(G.Stopped): call(gate)
    assert not gate.post.got
    gate.new_task(); call(gate)


def test_an_address_on_this_computer_works_without_https():
    import http.server
    class Here(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            sent = self.rfile.read(int(self.headers["Content-Length"])); self.send_response(200); self.end_headers()
            self.wfile.write(self.path.encode() + b"|" + self.headers["Authorization"].encode() + b"|" + sent)
        def log_message(self, *a): pass
    server = http.server.HTTPServer(("127.0.0.1", 0), Here); threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        assert G.post(f"http://127.0.0.1:{server.server_port}/v1", "k", "/x", {}, b"\xff\x00")[2] == b"/v1/x|Bearer k|\xff\x00"
    finally:
        server.shutdown(); server.server_close()
