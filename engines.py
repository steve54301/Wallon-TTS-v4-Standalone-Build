"""Engines for Wallon TTS v4 (a learning tool for how Walloon words sound).

- WalloonTTS : Walloon VITS voice (Pipe1213/VITS_Walloon_Graphemes)
- Biers      : Feller -> X-SAMPA -> Kelly Biers spelling, using the "biers" converter
               (gp-wa rules by Philippe Boula de Mareuil; spelling by Kelly Biers
               and Ellen Osterhaus, Wisconsin Walloon, 2021)
"""
import importlib.util
import os
import re
import subprocess
import sys
import unicodedata

import numpy as np

# Packaged .exe: models and tools sit next to the .exe.
if getattr(sys, "frozen", False):
    HERE = os.path.dirname(sys.executable)
else:
    HERE = os.path.dirname(os.path.abspath(__file__))
MODELS = os.path.join(HERE, "models")
WALLOON_DIR = os.path.join(MODELS, "walloon")
BIERS_EXE = os.path.join(HERE, "tools", "biers-x64.exe" if sys.platform == "win32" else "biers")


# ---------------------------------------------------------------- audio utils
def normalize(audio, target_rms=0.08, peak=0.95):
    rms = float(np.sqrt(np.mean(audio ** 2))) if len(audio) else 0.0
    if rms > 1e-6:
        audio = audio * (target_rms / rms)
    m = float(np.max(np.abs(audio))) if len(audio) else 0.0
    if m > peak:
        audio = audio * (peak / m)
    return audio.astype(np.float32)


def save_wav(path, audio, sr):
    from scipy.io.wavfile import write
    write(path, sr, (np.clip(audio, -1, 1) * 32767).astype(np.int16))


def split_sentences(text):
    parts = re.split(r"(?<=[.!?…;])\s+|\n+", text.strip())
    return [p.strip() for p in parts if p.strip()]


def join_with_pauses(chunks, sr, pause=0.25):
    gap = np.zeros(int(sr * pause), dtype=np.float32)
    out = []
    for i, c in enumerate(chunks):
        if i:
            out.append(gap)
        out.append(c)
    return np.concatenate(out) if out else np.zeros(1, np.float32)


# ---------------------------------------------------------------- Kelly Biers spelling
class Biers:
    """Runs the biers converter. Text goes in through stdin as UTF-8."""

    def __init__(self, exe=BIERS_EXE):
        if not os.path.exists(exe):
            raise FileNotFoundError(f"Converter not found: {exe}")
        self.exe = exe

    def _run(self, args, text):
        flags = 0x08000000 if sys.platform == "win32" else 0   # CREATE_NO_WINDOW
        r = subprocess.run([self.exe] + args, input=text.encode("utf-8"),
                           capture_output=True, timeout=30, creationflags=flags)
        if r.returncode != 0:
            raise RuntimeError(r.stderr.decode("utf-8", "replace").strip() or "converter failed")
        return r.stdout.decode("utf-8", "replace")

    def sentence(self, text):
        """Whole text in Kelly Biers spelling (line breaks kept)."""
        return self._run([], text.strip() + "\n").rstrip("\n")

    def words(self, text):
        """[(wallon word, X-SAMPA, Kelly Biers)] for each word in the text."""
        toks = []
        for t in text.split():
            t = t.strip(".,;:!?«»\"()[]…").replace("’", "'")
            if t and t not in toks:
                toks.append(t)
        if not toks:
            return []
        rows = []
        for line in self._run(["-i"], "\n".join(toks) + "\n").splitlines():
            if " | " not in line or line.startswith("Feller Word"):
                continue
            cells = [c.strip() for c in line.split("|")]
            if len(cells) == 3:
                rows.append(tuple(cells))
        return rows


# ---------------------------------------------------------------- Walloon voice
APOSTROPHES = {"’": "'", "‘": "'", "ʼ": "'", "`": "'"}


class WalloonTTS:
    def __init__(self, model_dir=WALLOON_DIR):
        sys.path.insert(0, model_dir)
        import torch
        # Some PyTorch builds (notably inside a packaged .exe) lack torch.jit.script.
        # The voice code only uses it as a speed-up, so fall back to plain Python.
        try:
            torch.jit.script
        except AttributeError:
            torch.jit.script = lambda fn=None, *a, **k: fn
        import commons
        import utils
        from models import SynthesizerTrn
        from text import cleaners
        sys.path.remove(model_dir)

        self.torch, self.commons, self.cleaners = torch, commons, cleaners
        spec = importlib.util.spec_from_file_location(
            "wa_symbols", os.path.join(model_dir, "wa_ft_v3", "symbols.py"))
        sym = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sym)
        self.ids = {s: i for i, s in enumerate(sym.symbols)}
        self.hps = utils.get_hparams_from_file(os.path.join(model_dir, "configs", "vctk_base.json"))
        self.net = SynthesizerTrn(
            len(sym.symbols),
            self.hps.data.filter_length // 2 + 1,
            self.hps.train.segment_size // self.hps.data.hop_length,
            n_speakers=self.hps.data.n_speakers,
            **self.hps.model,
        ).eval()
        utils.load_checkpoint(os.path.join(model_dir, "wa_ft_v3", "G_213000.pth"), self.net, None)
        self.sample_rate = self.hps.data.sampling_rate

    def _one(self, text, speaker, length_scale):
        torch = self.torch
        clean = self.cleaners.basic_cleaners(text)
        skipped = {c for c in clean if c not in self.ids}
        seq = [self.ids[c] for c in clean if c in self.ids]
        if not seq:
            return None, skipped
        if self.hps.data.add_blank:
            seq = self.commons.intersperse(seq, 0)
        x = torch.LongTensor(seq).unsqueeze(0)
        with torch.no_grad():
            a = self.net.infer(x, torch.LongTensor([x.size(1)]), sid=torch.LongTensor([speaker]),
                               noise_scale=0.667, noise_scale_w=0.8,
                               length_scale=length_scale)[0][0, 0].numpy()
        return a, skipped

    def synthesize(self, text, voice="male", speed=1.0):
        """Return (audio, sample_rate, skipped characters). speed >1 faster, <1 slower."""
        text = unicodedata.normalize("NFC", text)
        for a, b in APOSTROPHES.items():
            text = text.replace(a, b)
        speaker = 0 if voice == "male" else 1
        chunks, skipped = [], set()
        for s in split_sentences(text):
            a, sk = self._one(s, speaker, 1.1 / speed)
            skipped |= sk
            if a is not None:
                chunks.append(a)
        if not chunks:
            raise ValueError("Nothing to say.")
        return normalize(join_with_pauses(chunks, self.sample_rate)), self.sample_rate, sorted(skipped)
