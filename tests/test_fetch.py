"""The part that fetches Ollama and the models. Every download here is a pretend one, from this computer."""
import errno
import hashlib
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace

import pytest

from sova import fetch as M
from sova.planner import EYES, MODEL
from sova.safety import ToolError

SETUP = bytes(range(256)) * 400
SPEECH = M.speech


class Pretend(BaseHTTPRequestHandler):
    """Ollama and the site its setup comes from, in one."""
    def log_message(self, *a): pass

    def do_GET(self):
        s = self.server
        if self.path == "/api/tags":
            body = json.dumps({"models": [{"name": n} for n in s.models]}).encode()
            self.send_response(200)
        elif self.path == "/setup.exe":
            begin = int(self.headers.get("Range", "bytes=0-").removeprefix("bytes=").split("-")[0])
            s.begins.append(begin)
            body = SETUP[begin:]
            self.send_response(206 if begin else 200)
            if begin: self.send_header("Content-Range", f"bytes {begin}-{len(SETUP) - 1}/{len(SETUP)}")
        else:
            body = b""
            self.send_response(404)
        self.send_header("Content-Length", str(len(body))); self.end_headers()
        self.wfile.write(body[:s.cut] if self.path == "/setup.exe" else body)

    def do_POST(self):
        s, wanted = self.server, json.loads(self.rfile.read(int(self.headers["Content-Length"])))["model"]
        s.pulled.append(wanted)
        self.send_response(200); self.end_headers()
        for line in s.lines: self.wfile.write(json.dumps(line).encode() + b"\n")
        if s.lines[-1].get("status") == "success": s.models.append(wanted)


@pytest.fixture
def pc(tmp_path, monkeypatch):
    server = ThreadingHTTPServer(("127.0.0.1", 0), Pretend)
    server.models, server.begins, server.pulled, server.cut = [], [], [], None  # cut: the line breaks after so many bytes
    server.lines = [{"status": "pulling manifest"}, {"status": "pulling a", "digest": "a", "total": 200, "completed": 100}, {"status": "success"}]
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    port = server.server_address[1]
    monkeypatch.setattr(M, "HOST", ("127.0.0.1", port))
    monkeypatch.setattr(M, "OLLAMA", (f"http://127.0.0.1:{port}/setup.exe", len(SETUP), hashlib.sha256(SETUP).hexdigest()))
    monkeypatch.setattr(M, "PART", tmp_path / "part" / "OllamaSetup.exe")
    monkeypatch.setattr(M, "APP", tmp_path / "Ollama" / "ollama app.exe")
    monkeypatch.setattr(M, "START", 0.5)
    server.programs, server.speech, server.asked = [], [], []
    monkeypatch.setattr(M, "run", lambda *a: server.programs.append(a) or 0)
    monkeypatch.setattr(M, "speech", lambda fetch: server.speech.append(fetch) or fetch)
    server.say = "yes"
    monkeypatch.setattr("builtins.input", lambda text="": server.asked.append(text) or server.say)
    yield server
    server.shutdown(); server.server_close()


def off(monkeypatch):
    """Nobody answers. Quicker than a closed port, where Windows tries for two seconds. One test uses a real one."""
    monkeypatch.setattr(M, "models", lambda: None)


def test_a_closed_port_means_ollama_is_off(monkeypatch):
    monkeypatch.setattr(M, "HOST", ("127.0.0.1", 1))
    assert M.models() is None


# --- Ollama's setup ----------------------------------------------------------

def test_a_download_that_broke_off_goes_on_where_it_stopped(pc):
    M.PART.parent.mkdir(); M.PART.write_bytes(SETUP[:5000])
    M.download()
    assert pc.begins == [5000] and M.PART.read_bytes() == SETUP


def test_a_complete_download_is_not_fetched_again(pc):
    M.PART.parent.mkdir(); M.PART.write_bytes(SETUP)
    M.download()
    assert pc.begins == []


def test_a_file_with_a_wrong_fingerprint_is_deleted_and_never_started(pc, monkeypatch):
    off(monkeypatch)
    M.PART.parent.mkdir(); M.PART.write_bytes(b"x" * len(SETUP))
    with pytest.raises(ToolError, match="not the file"): M.install()
    assert not M.PART.exists() and pc.programs == []


def test_no_connection_is_a_plain_sentence_and_keeps_the_part(pc, monkeypatch):
    monkeypatch.setattr(M, "OLLAMA", ("http://127.0.0.1:1/setup.exe", *M.OLLAMA[1:]))
    monkeypatch.setattr(M, "RETRY", ())
    M.PART.parent.mkdir(); M.PART.write_bytes(SETUP[:5000])
    with pytest.raises(ToolError, match="broke off"): M.download()
    assert M.PART.stat().st_size == 5000


def test_a_line_that_breaks_again_and_again_still_gets_there(pc):
    pc.cut = 40_000
    M.download()
    assert pc.begins == [0, 40_000, 80_000] and M.PART.read_bytes() == SETUP


def test_a_line_that_brings_nothing_more_is_given_up(pc):
    pc.cut = 0
    with pytest.raises(ToolError, match="internet"): M.download()
    assert len(pc.begins) == 1


def test_a_file_that_cannot_be_written_is_not_blamed_on_the_internet(pc):
    M.PART.mkdir(parents=True)  # curl gives the same error for a full disk
    with pytest.raises(ToolError, match="could not be written"): M.download()


def test_the_setup_is_started_only_after_the_check_and_deleted_after_it(pc):
    M.install()
    assert [a[0] for a in pc.programs] == [M.PART] and not M.PART.exists()


def test_a_setup_that_fails_is_told(pc, monkeypatch):
    monkeypatch.setattr(M, "run", lambda *a: 5)
    with pytest.raises(ToolError, match="Ollama could not be installed"): M.install()


def test_ollama_that_never_starts_is_told(pc, monkeypatch):
    off(monkeypatch)
    M.APP.parent.mkdir(); M.APP.write_bytes(b"")
    opened = []; monkeypatch.setattr(M, "start", opened.append)
    with pytest.raises(ToolError, match="did not start"): M.wake()
    assert opened == [M.APP]


# --- models ------------------------------------------------------------------

def test_a_model_is_there_only_when_ollama_lists_it(pc):
    M.pull("some:model")
    assert M.models() == ["some:model"]
    pc.lines = [{"status": "success"}]; pc.models = Forgetful()
    with pytest.raises(ToolError, match="is not there"): M.pull("other:model")


class Forgetful(list):
    def append(self, x): pass


def test_an_error_inside_a_good_answer_counts_as_an_error(pc):
    pc.lines = [{"status": "pulling manifest"}, {"error": "no space left on device"}]
    with pytest.raises(ToolError, match="no space left"): M.pull("some:model")


def test_a_pull_that_ends_too_early_is_an_error(pc):
    pc.lines = [{"status": "pulling a", "digest": "a", "total": 200, "completed": 100}]
    with pytest.raises(ToolError, match="broke off"): M.pull("some:model")


def test_a_full_disk_is_named_when_the_speech_model_comes(monkeypatch):
    import huggingface_hub
    def full(*a, **k): raise OSError(errno.ENOSPC, "No space left on device")
    monkeypatch.setattr(huggingface_hub, "snapshot_download", full)
    with pytest.raises(ToolError, match="disk is full"): SPEECH(True)


# --- the whole thing -----------------------------------------------------------

ALL = ["--requests", "--speech", "--pictures"]


def test_without_a_choice_each_part_is_asked_for(pc, monkeypatch, capsys):
    answers = iter(["", "yes", "", "yes", ""])  # requests, speech, pictures, the download, the end
    monkeypatch.setattr("builtins.input", lambda text="": pc.asked.append(text) or next(answers))
    assert M.main([]) == 0
    assert pc.speech == [False, True] and pc.pulled == [] and "Understand requests" in pc.asked[0]


def test_nothing_chosen_is_no_fault_and_says_how_sova_works_then(pc, monkeypatch, capsys):
    pc.say = ""
    monkeypatch.setattr(M, "models", lambda: pytest.fail("Ollama was not asked for"))
    assert M.main([]) == 0
    assert pc.programs == pc.pulled == pc.speech == [] and "a key of your own" in capsys.readouterr().out


def test_speech_alone_leaves_ollama_alone(pc, monkeypatch, capsys):
    M.APP.parent.mkdir(); M.APP.write_bytes(b"")
    for name in ("models", "wake", "install"): monkeypatch.setattr(M, name, lambda: pytest.fail("Ollama was not asked for"))
    monkeypatch.setattr(M.shutil, "disk_usage", lambda p: SimpleNamespace(free=2 * 10**9))
    assert M.main(["--speech"]) == 0
    said = capsys.readouterr().out
    assert pc.speech == [False, True] and "too little" not in said and "a key of your own" in said


def test_pictures_alone_need_ollama_but_not_the_model_for_requests(pc, monkeypatch, capsys):
    there = M.models; off(monkeypatch)
    monkeypatch.setattr(M, "run", lambda *a: monkeypatch.setattr(M, "models", there) or pc.programs.append(a) or 0)
    assert M.main(["--pictures"]) == 0
    assert len(pc.programs) == 1 and pc.pulled == [EYES]


def test_nothing_is_fetched_without_a_yes(pc, capsys):
    pc.say = ""
    assert M.main(ALL) == 1
    assert pc.pulled == [] and pc.speech == [False] and pc.programs == []
    said = capsys.readouterr().out
    assert all(size in said for size in ("2.5 GB", "0.7 GB", "3.3 GB", "6.5 GB"))


def test_only_what_was_ticked_is_fetched(pc):
    assert M.main(["--requests"]) == 0
    assert pc.pulled == [MODEL] and pc.speech == []


def test_everything_that_was_ticked_is_fetched(pc):
    assert M.main(ALL) == 0
    assert pc.pulled == [MODEL, EYES] and pc.speech == [False, True]


def test_what_is_there_is_not_fetched_again(pc, monkeypatch):
    pc.models += [MODEL, EYES]
    monkeypatch.setattr(M, "speech", lambda fetch: True)
    assert M.main(ALL) == 0
    assert pc.pulled == [] and len(pc.asked) == 1  # only the last "press Enter"


def test_a_missing_ollama_is_on_the_list_and_installed_first(pc, monkeypatch, capsys):
    there = M.models; off(monkeypatch)
    monkeypatch.setattr(M, "run", lambda *a: monkeypatch.setattr(M, "models", there) or pc.programs.append(a) or 0)
    assert M.main(["--requests"]) == 0
    assert len(pc.programs) == 1 and pc.pulled == [MODEL]
    assert "Ollama" in capsys.readouterr().out


def test_ollama_that_is_only_asleep_is_started_not_installed(pc, monkeypatch):
    there = M.models; off(monkeypatch)
    M.APP.parent.mkdir(); M.APP.write_bytes(b"")
    monkeypatch.setattr(M, "start", lambda app: monkeypatch.setattr(M, "models", there))
    assert M.main(["--requests"]) == 0
    assert pc.programs == [] and pc.pulled == [MODEL]


def test_ollama_of_another_account_is_told(pc, capsys):
    pc.say = ""; M.main(["--requests"])
    assert "another" in capsys.readouterr().out


def test_a_problem_is_a_plain_sentence_and_says_how_to_go_on(pc, capsys):
    pc.lines = [{"error": "no space left on device"}]
    assert M.main(["--requests"]) == 1
    said = capsys.readouterr().out
    assert "no space left" in said and "Finish setting up SOVA" in said


def test_too_little_room_is_told_before_the_question(pc, monkeypatch, capsys):
    monkeypatch.setattr(M.shutil, "disk_usage", lambda p: SimpleNamespace(free=2 * 10**9))
    pc.say = ""; M.main(["--requests"])
    assert "too little" in capsys.readouterr().out and pc.pulled == []


def test_enough_room_is_not_a_warning(pc, monkeypatch, capsys):
    monkeypatch.setattr(M.shutil, "disk_usage", lambda p: SimpleNamespace(free=10**12))
    M.main(["--requests"])
    assert "too little" not in capsys.readouterr().out


def test_a_second_window_does_not_touch_the_download_of_the_first(pc, capsys):
    with M.only_one():
        assert M.main(["--requests"]) == 1
    assert "already open" in capsys.readouterr().out and pc.pulled == []
    assert M.main(["--requests"]) == 0  # the first one is closed


def test_any_other_fault_of_windows_can_be_read_before_the_window_closes(pc, monkeypatch, capsys):
    def refused(wanted): raise PermissionError(13, "Access is denied")
    monkeypatch.setattr(M, "work", refused)
    assert M.main(["--requests"]) == 1
    assert "Access is denied" in capsys.readouterr().out and len(pc.asked) == 1
