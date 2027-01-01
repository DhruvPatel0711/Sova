"""Speech, spoken replies and pictures in the OpenAI format, for any company that speaks it. This file only writes the question and reads the answer.
`ask(service, path, headers, body)` sends it and gives (headers, answer): it holds the key, the count and the limits, and raises online.Stop if there is no answer.
Read in the companies' documents on 2026-12-31 and tried with pretend answers only. Design: docs/superpowers/specs/2026-12-31-own-keys-plan.md, section 2."""
import base64
import io
import json
import secrets
import textwrap
import wave
from email.message import Message

import numpy as np

from .keys import COMPANIES
from .online import Service, strict  # noqa: F401 (the Service is used through this module)
from .safety import ToolError

PART = {COMPANIES["Groq"]: 200}  # characters a company takes at once for speech. SOVA's replies have up to 400
ORDERS = str.maketrans("[]<>{}", "      ")  # some voices obey words in brackets, and a file name may hold them
JSON = {"Content-Type": "application/json"}


def _read(answer):
    try:
        data = json.loads(answer)
    except ValueError:
        data = None
    if not isinstance(data, dict):
        raise ToolError("The online model gave an answer SOVA cannot read")
    return data


def hear(ask, service, audio):
    """What was said in a recording, as SOVA's microphone gives it."""
    from .voice import RATE
    sound = io.BytesIO()
    with wave.open(sound, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes((np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes())
    line = secrets.token_hex(16)
    body = "".join(f'--{line}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n' for k, v in (("model", service.model), ("response_format", "json"))).encode()
    body += f'--{line}\r\nContent-Disposition: form-data; name="file"; filename="speech.wav"\r\nContent-Type: audio/wav\r\n\r\n'.encode() + sound.getvalue() + f"\r\n--{line}--\r\n".encode()
    _, answer = ask(service, "/audio/transcriptions", {"Content-Type": f"multipart/form-data; boundary={line}"}, body)
    text = _read(answer).get("text")
    if not isinstance(text, str):
        raise ToolError("The online model gave an answer SOVA cannot read")
    return " ".join(text.split())


def speak(ask, service, text):
    """(samples, rate) of a reply read aloud."""
    mistral, openrouter = service.address == COMPANIES["Mistral"], service.address == COMPANIES["OpenRouter"]
    parts, rate = [], None
    for part in textwrap.wrap(text.translate(ORDERS), PART.get(service.address, 4000), break_on_hyphens=False):
        # shortcut: some of OpenRouter's models give only MP3, which SOVA cannot play, so the Windows voice speaks. Add a decoder if a user needs one
        body = {"model": service.model, "input": part, "voice_id" if mistral else "voice": service.voice, "response_format": "pcm" if openrouter else "wav"}
        headers, sound = ask(service, "/audio/speech", JSON, json.dumps(body).encode())
        try:
            samples, now = _samples(headers, base64.b64decode(_read(sound)["audio_data"]) if mistral else sound)
        except (ValueError, KeyError, TypeError, EOFError, wave.Error):
            raise ToolError("The online voice gave a sound SOVA cannot play") from None
        if not len(samples) or rate not in (None, now):
            raise ToolError("The online voice gave a sound SOVA cannot play")
        parts.append(samples)
        rate = now
    if not parts:
        raise ToolError("There is nothing to say")
    return np.concatenate(parts), rate


def _samples(headers, sound):
    if sound[:4] == b"RIFF":
        with wave.open(io.BytesIO(sound)) as w:
            if w.getsampwidth() != 2:
                raise ValueError
            rate, channels, sound = w.getframerate(), w.getnchannels(), w.readframes(w.getnframes())
    else:
        kind = Message()
        kind["Content-Type"] = headers.get("content-type", "")
        if kind.get_content_type() != "audio/pcm":
            raise ValueError
        rate, channels = int(kind.get_param("rate", 24000)), int(kind.get_param("channels", 1))
    if not 8000 <= rate <= 192000 or channels not in (1, 2):
        raise ValueError
    return np.frombuffer(sound, "<i2").reshape(-1, channels).mean(axis=1).astype(np.int16), rate


def see(ask, service, system, question, picture, form):
    """What a model writes about a PNG picture, in the given form."""
    return _chat(ask, service, [{"role": "system", "content": system}, {"role": "user", "content": [
        {"type": "text", "text": question}, {"type": "image_url", "image_url": {"url": "data:image/png;base64," + base64.b64encode(picture).decode()}}]}], form, 600 + _thinking(service))


def write(ask, service, messages, form, most):
    """What a model writes for a request, in the given form. Gemini gets exactly what it was tested with."""
    if service.address == COMPANIES["Google Gemini"]:
        return _chat(ask, service, messages, form, most, temperature=0)
    most += _thinking(service)
    if "anyOf" not in form:
        return _chat(ask, service, messages, form, most)
    # some companies refuse a form that starts with a list of choices, so it stands one level deeper
    deeper = {"type": "object", "additionalProperties": False, "required": ["answer"], "properties": {"answer": _filled(form)}}
    system = messages[0] | {"content": messages[0]["content"] + '\nPut this JSON into the field "answer" of an object.'}
    written = _chat(ask, service, [system, *messages[1:]], deeper, most)
    try:
        said = json.loads(written, object_hook=lambda x: {} if x == NOTHING else x)
        return json.dumps(said.get("answer", said))  # some models leave out the outer field. The caller checks the rest
    except (AttributeError, ValueError):
        raise ToolError("The online model gave an answer SOVA cannot read") from None


NOTHING = {"nothing": ""}


def _filled(form):
    """Groq takes an object without fields for a mistake and refuses the whole form. So a tool without fields gets one that is always empty, and `write` takes it out again."""
    if isinstance(form, list):
        return [_filled(x) for x in form]
    if not isinstance(form, dict):
        return form
    if form.get("properties") == {}:
        return form | {"properties": {"nothing": {"type": "string", "enum": [""]}}, "required": ["nothing"]}
    return {k: _filled(v) for k, v in form.items()}


def _thinking(service):
    """More tokens for an answer: some models count what they think as well. Gemini keeps what it was tested with."""
    return 0 if service.address == COMPANIES["Google Gemini"] else 1500


def _chat(ask, service, messages, form, most, **more):
    body = {"model": service.model, "max_tokens" if service.address == COMPANIES["Mistral"] else "max_completion_tokens": most, **more,  # no temperature for most: newer models refuse it
            "response_format": {"type": "json_schema", "json_schema": {"name": "answer", "strict": True, "schema": strict(form)}}, "messages": messages}
    _, answer = ask(service, "/chat/completions", JSON, json.dumps(body).encode())
    try:
        first = _read(answer)["choices"][0]
        text = first["message"]["content"]
    except (KeyError, IndexError, TypeError):
        text = None
    if not isinstance(text, str) or first.get("finish_reason") == "length":
        raise ToolError("The online model gave no whole answer")
    return text
