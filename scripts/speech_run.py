"""Read the prepared texts with a synthetic voice and transcribe them with Whisper.

Runs outside the project environment, because its packages clash with PyTorch:

    uv run --no-project --python 3.12 --with piper-tts --with faster-whisper \
        scripts/speech_run.py data/speech/dev

Everything runs on this computer; only the models are downloaded, on first use. It can be
stopped at any time: finished recordings are kept and skipped on the next run.
"""

from __future__ import annotations

import argparse
import json
import time
import wave
from pathlib import Path
from typing import Any

import numpy as np

VOICE_FOLDER = Path("models/piper")
VOICE = "tr_TR-dfki-medium"  # the only Turkish voice Piper offers today
# Playing the recording faster raises the pitch; speaking slower keeps the pace natural.
PITCH = {"normal": 1.0, "tiz": 1.15, "kalın": 0.88}


def telephone(wav: Path, seed: int) -> None:
    """Make a recording sound like a phone call: 300-3400 Hz and some noise (20 dB)."""
    with wave.open(str(wav), "rb") as f:
        params, data = f.getparams(), f.readframes(f.getnframes())
    x = np.frombuffer(data, dtype=np.int16).astype(np.float64)
    spectrum = np.fft.rfft(x)
    hz = np.fft.rfftfreq(len(x), 1 / params.framerate)
    spectrum[(hz < 300) | (hz > 3400)] = 0
    y = np.fft.irfft(spectrum, len(x))
    noise = np.random.default_rng(seed).normal(0, np.sqrt(np.mean(y**2)) / 10, len(y))
    y = np.clip(y + noise, -32768, 32767).astype(np.int16)
    with wave.open(str(wav), "wb") as f:
        f.setparams(params)
        f.writeframes(y.tobytes())


def load_16k(wav: Path) -> np.ndarray:
    """The recording as Whisper wants it: 16 kHz, -1..1.

    Done here because faster-whisper 1.2 cannot open files with PyAV 19.
    """
    with wave.open(str(wav), "rb") as f:
        rate, data = f.getframerate(), f.readframes(f.getnframes())
    x = np.frombuffer(data, dtype=np.int16).astype(np.float64) / 32768
    n = round(len(x) * 16000 / rate)
    spectrum = np.fft.rfft(x)[: n // 2 + 1]  # dropping the top frequencies avoids aliasing
    return (np.fft.irfft(spectrum, n) * (n / len(x))).astype(np.float32)


def speak(items: list[dict[str, Any]], folder: Path) -> None:
    from piper_tts import PiperVoice, SynthesisConfig
    from piper_tts.download_voices import download_voice

    VOICE_FOLDER.mkdir(parents=True, exist_ok=True)
    todo = [(i, x) for i, x in enumerate(items) if not (folder / f"{i:04}.wav").exists()]
    if not todo:
        return
    path = VOICE_FOLDER / f"{VOICE}.onnx"
    if not path.exists():
        print(f"ses indiriliyor: {VOICE}", flush=True)
        download_voice(VOICE, VOICE_FOLDER)
    voice = PiperVoice.load(path)
    for k, (i, x) in enumerate(todo, 1):
        pitch = PITCH[x["voice"]]
        part = folder / f"{i:04}.part"
        with wave.open(str(part), "wb") as f:
            voice.synthesize_wav(x["text"], f, SynthesisConfig(length_scale=pitch))
        with wave.open(str(part), "rb") as f:
            params, data = f.getparams(), f.readframes(f.getnframes())
        with wave.open(str(part), "wb") as f:
            f.setparams(params._replace(framerate=round(params.framerate * pitch)))
            f.writeframes(data)
        if x["line"] == "telefon":
            telephone(part, seed=i)
        part.replace(folder / f"{i:04}.wav")
        if k % 50 == 0 or k == len(todo):
            print(f"{k}/{len(todo)} seslendirildi", flush=True)


def transcribe(items: list[dict[str, Any]], folder: Path, model: str, device: str) -> None:
    from faster_whisper import WhisperModel

    out = folder.parent / "transcripts.jsonl"
    done = set()
    if out.exists():
        lines = out.read_text(encoding="utf-8").split("\n")
        done = {json.loads(line)["id"] for line in lines if line.strip()}
    todo = [(i, x) for i, x in enumerate(items) if x["id"] not in done]
    if not todo:
        return
    print(f"Whisper yükleniyor: {model}", flush=True)
    whisper = WhisperModel(model, device=device, compute_type="int8")
    start = time.time()
    with out.open("a", encoding="utf-8", newline="\n") as f:
        for k, (i, x) in enumerate(todo, 1):
            segments, _ = whisper.transcribe(
                load_16k(folder / f"{i:04}.wav"), language="tr", condition_on_previous_text=False
            )
            text = " ".join(s.text.strip() for s in segments)
            f.write(json.dumps({"id": x["id"], "text": text}, ensure_ascii=False) + "\n")
            f.flush()
            if k % 10 == 0 or k == len(todo):
                left = (time.time() - start) / k * (len(todo) - k) / 60
                print(f"{k}/{len(todo)} yazıya döküldü, kalan yaklaşık {left:.0f} dk", flush=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("folder", type=Path)
    ap.add_argument("--whisper", default="large-v3-turbo")
    ap.add_argument("--device", default="cpu", choices=["cpu", "cuda"])
    ap.add_argument("--limit", type=int, help="yalnız ilk N kayıt")
    a = ap.parse_args()
    lines = (a.folder / "items.jsonl").read_text(encoding="utf-8").split("\n")
    items = [json.loads(line) for line in lines if line.strip()][: a.limit]
    audio = a.folder / "wav"
    audio.mkdir(exist_ok=True)
    speak(items, audio)
    transcribe(items, audio, a.whisper, a.device)
    print("bitti")


if __name__ == "__main__":
    main()
