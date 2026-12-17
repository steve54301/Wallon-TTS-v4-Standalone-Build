"""Command line: speak Walloon and print its Kelly Biers spelling.

  python speak.py "Il a skepyî cwand l' tchå ére bon mawjhe." -o skepyi.wav
  python speak.py "vatche" --voice female --speed 0.8 -o vatche.wav
  python speak.py "vatche" --no-audio          # spelling only
"""
import argparse

import engines

p = argparse.ArgumentParser(description="Walloon text-to-speech with Kelly Biers spelling")
p.add_argument("text")
p.add_argument("-o", "--out", default="out.wav")
p.add_argument("--voice", choices=["male", "female"], default="male")
p.add_argument("--speed", type=float, default=1.0, help="1.0 normal, 0.8 slower, 1.2 faster")
p.add_argument("--no-audio", action="store_true")
a = p.parse_args()

b = engines.Biers()
print("Kelly Biers:", b.sentence(a.text))
for wa, sampa, bi in b.words(a.text):
    print(f"  {wa:<20} {bi:<20} [{sampa}]")
if not a.no_audio:
    audio, sr, skipped = engines.WalloonTTS().synthesize(a.text, a.voice, a.speed)
    if skipped:
        print("Skipped unknown characters:", " ".join(skipped))
    engines.save_wav(a.out, audio, sr)
    print(f"Saved {a.out} ({len(audio) / sr:.1f} s)")
