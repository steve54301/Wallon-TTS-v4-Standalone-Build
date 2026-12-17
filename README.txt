WALLON TTS v4 (standalone build)
===============================

A learning tool for how Walloon (Belgian) words should sound. Type Walloon in
Feller spelling: you hear it spoken by a Walloon voice and see it written in
Kelly Biers' English-like Wisconsin Walloon spelling, word by word.

BUILD THE STANDALONE APP (once, on any Windows PC with Python)
  1. Install Python 3.10-3.12 from https://www.python.org/downloads/
     and tick "Add python.exe to PATH".
  2. Double-click build.bat. It downloads about 1.5 GB (10-25 minutes)
     and tests the result at the end.
  3. The finished app is the folder dist\WallonTTS (about 1 GB).
     Copy that whole folder anywhere - another PC, a USB stick. It needs
     no Python and no internet. Run WallonTTS.exe inside it.

  No Python at all? Push this folder to a GitHub repository and run the
  "Build Windows app" action (.github/workflows); download the result
  from the run's "Artifacts".

  If the models folder is ever missing, the app offers to download the
  Walloon voice (about 450 MB) when it starts.

USE
  Double-click WallonTTS.exe in the WallonTTS folder. (Right-click it >
  "Send to" > "Desktop (create shortcut)" for a desktop icon.)
  - Type Walloon in the top box. The Kelly Biers spelling and the word table
    update as you type.
  - Speak (Ctrl+Enter) plays the whole text. Double-click a word in the table
    to hear just that word.
  - Voice: male or female. Speed: slow it down to hear each sound.
  - Save .wav... keeps the last thing spoken.
  The table also shows each word's sounds in X-SAMPA (a keyboard-friendly
  phonetic alphabet), useful for checking the converter.

COMMAND LINE (optional)
  wallon-speak.exe "vatche" -o vatche.wav
  wallon-speak.exe "Bondjoû!" --no-audio      (spelling only)
  tools\biers-x64.exe is the converter on its own; see tools\biers-README.txt.

NOTES
  - The voice was trained on the rfondou walon spelling, which shares most
    letters with Feller; a few regional spellings may be read differently.
  - Windows may say "Windows protected your PC" the first time, because
    the .exe isn't signed. Click "More info" > "Run anyway".
  - If Windows or your antivirus blocks tools\biers-x64.exe, the Biers
    spelling stays empty; allow the file and restart the app.

CREDITS
  Walloon voice:     Pipe1213/VITS_Walloon_Graphemes (Hugging Face; licence not
                     stated - ask the author before public use)
  Sound rules:       gp-wa grapheme-to-phoneme rules by Philippe Boula de Mareuil
  Biers spelling:    Kelly Biers & Ellen Osterhaus, "Notes from the Field:
                     Wisconsin Walloon Documentation and Orthography" (2021)
