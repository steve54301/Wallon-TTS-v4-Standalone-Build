"""Wallon TTS v4: hear how Walloon words sound, and see them in Kelly Biers spelling.

Type Walloon in Feller spelling. The Kelly Biers spelling and the sounds of each
word update as you type. Speak plays the whole text; double-click a word to hear it alone.
"""
import os
import queue
import re
import sys
import tempfile
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

# A windowed .exe has no console: give libraries somewhere harmless to print to.
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w")

import engines
import setup_models

EXAMPLES = [
    "Bondjoû!",
    "vatche",
    "L' après-plandjêre.",
    "Il a skepyî cwand l' tchå ére bon mawjhe.",
    "Kwè tski m' foye nô n' aprind-t-èle nén a kôzer l' walon ?",
    "Dëspièrtez-vos!",
]
PREVIEW = os.path.join(tempfile.gettempdir(), "wallon_tts_preview.wav")


def play(path):
    if sys.platform == "win32":
        import winsound
        winsound.PlaySound(path, winsound.SND_FILENAME | winsound.SND_ASYNC)
    elif sys.platform == "darwin":
        os.system(f'afplay "{path}" &')
    else:
        os.system(f'(aplay -q "{path}" || paplay "{path}") >/dev/null 2>&1 &')


def stop():
    if sys.platform == "win32":
        import winsound
        winsound.PlaySound(None, 0)


class App:
    def __init__(self, root):
        self.root = root
        self.tts = None
        self.biers = None
        self.last = None
        self.busy = False
        self.q = queue.Queue()
        self._convert_job = None

        root.title("Wallon TTS")
        root.minsize(680, 600)
        f = ttk.Frame(root, padding=12)
        f.pack(fill="both", expand=True)
        big = ("Segoe UI", 13)

        # input
        ttk.Label(f, text="Wallon (Feller spelling):").pack(anchor="w")
        self.text = tk.Text(f, height=3, wrap="word", font=big, undo=True)
        self.text.pack(fill="x", pady=(2, 4))
        self.text.insert("1.0", EXAMPLES[3])
        self.text.bind("<<Modified>>", self.on_edit)

        r = ttk.Frame(f); r.pack(fill="x")
        ttk.Label(r, text="Examples:", width=10).pack(side="left")
        self.example = ttk.Combobox(r, values=EXAMPLES, state="readonly")
        self.example.pack(side="left", fill="x", expand=True)
        self.example.bind("<<ComboboxSelected>>", self.use_example)

        # Kelly Biers result
        ttk.Label(f, text="Kelly Biers spelling (say it like English):").pack(anchor="w", pady=(12, 0))
        self.biers_text = tk.Text(f, height=3, wrap="word", font=("Segoe UI", 15, "bold"),
                                  background="#eef6ee", relief="flat", state="disabled")
        self.biers_text.pack(fill="x", pady=(2, 0))

        # word table
        ttk.Label(f, text="Word by word (double-click a word to hear it):").pack(anchor="w", pady=(12, 0))
        tf = ttk.Frame(f); tf.pack(fill="both", expand=True, pady=(2, 0))
        self.table = ttk.Treeview(tf, columns=("wa", "biers", "sampa"), show="headings", height=7)
        for col, title, w in (("wa", "Wallon (Feller)", 200), ("biers", "Kelly Biers", 200),
                              ("sampa", "Sounds (X-SAMPA)", 180)):
            self.table.heading(col, text=title)
            self.table.column(col, width=w, anchor="w")
        sb = ttk.Scrollbar(tf, orient="vertical", command=self.table.yview)
        self.table.configure(yscrollcommand=sb.set)
        self.table.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.table.bind("<Double-1>", self.speak_word)
        self.table.bind("<Return>", self.speak_word)

        # controls
        r = ttk.Frame(f); r.pack(fill="x", pady=(12, 0))
        ttk.Label(r, text="Voice:").pack(side="left")
        self.voice = tk.StringVar(value="male")
        ttk.Radiobutton(r, text="Male", variable=self.voice, value="male").pack(side="left")
        ttk.Radiobutton(r, text="Female", variable=self.voice, value="female").pack(side="left", padx=(0, 16))
        ttk.Label(r, text="Speed:").pack(side="left")
        self.speed = tk.DoubleVar(value=1.0)
        ttk.Scale(r, from_=0.6, to=1.3, variable=self.speed, length=150).pack(side="left")
        ttk.Label(r, text="slower ← → faster").pack(side="left", padx=6)
        ttk.Button(r, text="Reset", command=lambda: self.speed.set(1.0)).pack(side="left")

        r = ttk.Frame(f); r.pack(fill="x", pady=(10, 0))
        self.speak_btn = ttk.Button(r, text="▶  Speak", command=self.speak)
        self.speak_btn.pack(side="left")
        ttk.Button(r, text="■  Stop", command=stop).pack(side="left", padx=6)
        self.save_btn = ttk.Button(r, text="Save .wav…", command=self.save, state="disabled")
        self.save_btn.pack(side="left")

        self.status = tk.StringVar(value="Loading the Walloon voice…")
        ttk.Label(f, textvariable=self.status, foreground="#555", wraplength=640).pack(anchor="w", pady=(10, 0))

        root.bind("<Control-Return>", lambda e: self.speak())
        self.poll()
        try:
            self.biers = engines.Biers()
        except Exception as e:
            self.status.set(f"Kelly Biers converter unavailable: {e}")
        self.convert_now()
        if setup_models.missing():
            self.root.after(300, self.first_run)
        else:
            threading.Thread(target=self.load_voice, daemon=True).start()

    def first_run(self):
        if not messagebox.askyesno(
                "Download the Walloon voice",
                "Wallon TTS needs to download its Walloon voice once (about 450 MB). "
                "After that it works offline.\n\nDownload now?"):
            self.status.set("Voice not downloaded. Spellings still work; restart the app to download it.")
            return

        def work():
            try:
                self.set_status("Downloading the Walloon voice (about 450 MB)…")
                setup_models.download()
                self.load_voice()
            except Exception as e:
                self.set_status(f"Download failed: {e}. Restart the app to try again.")
        threading.Thread(target=work, daemon=True).start()

    # ---------------------------------------------------------------- plumbing
    def ui(self, fn):
        self.q.put(fn)

    def poll(self):
        try:
            while True:
                self.q.get_nowait()()
        except queue.Empty:
            pass
        self.root.after(100, self.poll)

    def set_status(self, msg):
        self.ui(lambda: self.status.set(msg))

    def set_busy(self, busy):
        self.busy = busy
        self.ui(lambda: self.speak_btn.config(state="disabled" if busy else "normal"))

    def load_voice(self):
        try:
            self.tts = engines.WalloonTTS()
            self.set_status("Ready. Type Walloon, then press Speak (Ctrl+Enter).")
        except Exception as e:
            self.set_status(f"Could not load the Walloon voice: {e}")

    # ---------------------------------------------------------------- conversion
    def on_edit(self, _):
        if not self.text.edit_modified():
            return
        self.text.edit_modified(False)
        if self._convert_job:
            self.root.after_cancel(self._convert_job)
        self._convert_job = self.root.after(350, self.convert_now)   # update after typing pauses

    def use_example(self, _):
        self.text.delete("1.0", "end")
        self.text.insert("1.0", self.example.get())

    def convert_now(self):
        self._convert_job = None
        if not self.biers:
            return
        text = self.text.get("1.0", "end").strip()
        try:
            spelled = self.biers.sentence(text) if text else ""
            rows = self.biers.words(text) if text else []
        except Exception as e:
            self.status.set(f"Converter error: {e}")
            return
        self.biers_text.config(state="normal")
        self.biers_text.delete("1.0", "end")
        self.biers_text.insert("1.0", spelled)
        self.biers_text.config(state="disabled")
        self.table.delete(*self.table.get_children())
        for wa, sampa, bi in rows:
            self.table.insert("", "end", values=(wa, bi, sampa))

    # ---------------------------------------------------------------- speech
    def speak(self, text=None):
        if self.busy:
            return
        if self.tts is None:
            self.status.set("The Walloon voice is still loading…")
            return
        text = text or self.text.get("1.0", "end").strip()
        if not text:
            self.status.set("Type some Walloon first.")
            return
        self.set_busy(True)
        args = (text, self.voice.get(), self.speed.get())
        threading.Thread(target=self._speak, args=args, daemon=True).start()

    def speak_word(self, _=None):
        sel = self.table.selection() or self.table.focus()
        if not sel:
            return
        item = sel[0] if isinstance(sel, tuple) else sel
        word = self.table.item(item, "values")[0]
        self.speak(word)

    def _speak(self, text, voice, speed):
        try:
            self.set_status("Speaking…")
            audio, sr, skipped = self.tts.synthesize(text, voice, speed)
            engines.save_wav(PREVIEW, audio, sr)
            self.last = (audio, sr, text)
            play(PREVIEW)
            note = f"  (skipped unknown characters: {' '.join(skipped)})" if skipped else ""
            self.set_status(f"“{text}”: {len(audio) / sr:.1f} s.{note}")
            self.ui(lambda: self.save_btn.config(state="normal"))
        except Exception as e:
            self.set_status(f"Error: {e}")
        finally:
            self.set_busy(False)

    def save(self):
        if not self.last:
            return
        audio, sr, text = self.last
        name = "-".join(re.findall(r"\w+", text)[:3]) or "wallon"
        path = filedialog.asksaveasfilename(defaultextension=".wav", initialfile=f"{name}.wav",
                                            filetypes=[("WAV audio", "*.wav")])
        if path:
            engines.save_wav(path, audio, sr)
            self.status.set(f"Saved {path}")


if __name__ == "__main__":
    try:
        from ctypes import windll
        windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    root = tk.Tk()
    App(root)
    root.mainloop()
