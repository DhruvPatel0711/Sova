"""Hold to talk: the microphone runs only between start() and stop(). Speech becomes text on the CPU, on this computer, or online if the user chose that."""
import threading

import numpy as np
import sounddevice as sd

from .online import Stop, Stopped
from .safety import ToolError

RATE = 16000
LONGEST = 30  # seconds in one recording
SHORTEST = 0.3
MODEL = "istupakov/parakeet-tdt-0.6b-v2-onnx"  # NVIDIA Parakeet, English, CC-BY-4.0
MODEL_FILES = ["*.int8.onnx", "nemo128.onnx", "config.json", "vocab.txt"]


def microphones():
    """Names of the microphones Windows offers. The list is made once, when SOVA opens."""
    for api in sd.query_hostapis():
        if "WASAPI" in api["name"]:
            return [d["name"] for d in map(sd.query_devices, api["devices"]) if d["max_input_channels"]]
    return []


class Microphone:
    """The stream is prepared once and left stopped, because preparing takes 0.4 s and starting takes 0.05 s."""

    def __init__(self, name=""):
        """`name` is part of the name of a microphone. Without it, the one Windows uses."""
        self.name = name
        self._stream, self._parts, self._lock = None, [], threading.Lock()
        self.level = 0.0
        self.on = False

    def _take(self, data, frames, time, status):
        with self._lock:
            if not self.on or len(self._parts) * frames > LONGEST * RATE:
                return
            part = np.frombuffer(data, np.int16).copy()  # Windows uses this memory again for the next part
            self._parts.append(part)
        self.level = min(1.0, float(np.sqrt(np.mean((part / 32768) ** 2))) * 8)

    def prepare(self):
        # shortcut: the microphone chosen when SOVA starts is kept until it fails, reopen on device change if people switch headsets
        for api in sd.query_hostapis():
            if "WASAPI" not in api["name"]:
                continue
            found = [i for i in [api["default_input_device"], *api["devices"]] if i >= 0 and sd.query_devices(i)["max_input_channels"] and self.name.casefold() in sd.query_devices(i)["name"].casefold()]
            if found:
                self.device = sd.query_devices(found[0])["name"]
                raw = sd.WasapiSettings(auto_convert=True)
                raw._streaminfo.streamOption = 1  # raw: noise filters in some audio drivers mute the first seconds after every start
                for settings in (raw, sd.WasapiSettings(auto_convert=True)):
                    try:
                        self._stream = sd.RawInputStream(RATE, 320, found[0], 1, "int16", callback=self._take, extra_settings=settings)
                        break
                    except sd.PortAudioError:  # a microphone without raw mode
                        if settings is not raw:
                            raise
                return
        raise ToolError(f"No microphone called {self.name} was found" if self.name else "No microphone was found")

    def start(self):
        with self._lock:
            self._parts, self.level, self.on = [], 0.0, True
        try:
            if self._stream is None:
                self.prepare()
            try:
                self._stream.start()
            except sd.PortAudioError:  # unplugged since: look at the devices again
                self.close()
                sd._terminate(), sd._initialize()
                self.prepare()
                self._stream.start()
        except (sd.PortAudioError, ToolError):
            self.on = False
            self.close()
            raise ToolError("The microphone could not be used. Check it in Windows Settings, or type instead") from None

    def stop(self):
        with self._lock:
            parts, self._parts, self.on = self._parts, [], False
        if self._stream:
            try:
                self._stream.stop()
            except sd.PortAudioError:
                self.close()
        self.level = 0.0
        return np.concatenate(parts).astype(np.float32) / 32768 if parts else np.zeros(0, np.float32)

    def close(self):
        stream, self._stream = self._stream, None
        if stream:
            stream.close(ignore_errors=True)


def dead(audio):
    """Almost pure zeros: nobody spoke, or the microphone is muted or not plugged in. The two look the same."""
    return len(audio) and np.abs(audio).max() < 0.0002


def loud(audio):
    """The recording as a speech model wants it, or None for silence."""
    if len(audio) < SHORTEST * RATE:
        return None
    peak = float(np.abs(audio).max())
    return None if peak < 0.003 else audio * min(0.5 / peak, 20)


class OnlineRecognizer:
    """`hear` sends a recording and gives the text. `local`, the model on this computer, takes over if there is one. The other way round never happens."""

    def __init__(self, hear, local=None):
        self.hear, self.local = hear, local

    def text(self, audio, quick=False):
        """`quick`: the user may be saying stop, which must not wait for the internet if this computer can hear it."""
        ready = loud(audio)
        if ready is None:
            return ""
        if not (quick and self.local):
            try:
                return self.hear(ready)
            except Stopped:
                raise
            except (Stop, ToolError) as e:
                if not self.local:
                    raise ToolError(f"{str(e).removesuffix('.')}. Try again, or tap the shortcut and type") from None
        return self.local.text(audio)


class Recognizer:
    def __init__(self):
        import onnx_asr  # takes a second to import
        import onnxruntime
        from huggingface_hub import snapshot_download
        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = 6
        try:
            folder = snapshot_download(MODEL, allow_patterns=MODEL_FILES, local_files_only=True)  # never from the network
            self._model = onnx_asr.load_model("nemo-parakeet-tdt-0.6b-v2", folder, quantization="int8", sess_options=options, providers=["CPUExecutionProvider"])
        except Exception as e:
            raise ToolError("The speech model is not on this computer. See README.md") from e
        self.text(np.full(RATE, 0.01, np.float32))  # the first use is slower

    def text(self, audio):
        """What was said, or "" for silence."""
        ready = loud(audio)
        return "" if ready is None else self._model.recognize(ready, sample_rate=RATE).strip()
