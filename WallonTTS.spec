# PyInstaller recipe for Wallon TTS v4.  Build with:  pyinstaller WallonTTS.spec
# Produces dist/WallonTTS/ with WallonTTS.exe (window) and wallon-speak.exe (command line).
# build.bat then adds tools/ (the Biers converter) and models/ next to them.
from PyInstaller.utils.hooks import collect_data_files, copy_metadata

# The Walloon voice code is loaded from models/walloon at runtime, so
# PyInstaller can't see its imports. Declare them here.
hidden = [
    "unidecode", "phonemizer", "inflect",
    "scipy.io.wavfile", "scipy.signal",
    "torch.nn.functional", "torch.nn.utils", "torch.nn.utils.parametrizations",
    "huggingface_hub",
]
datas = collect_data_files("phonemizer") + collect_data_files("inflect")
for pkg in ("torch", "numpy", "tqdm", "huggingface-hub", "filelock", "packaging",
            "requests", "pyyaml", "inflect", "typeguard", "phonemizer"):
    try:
        datas += copy_metadata(pkg)
    except Exception:
        pass

a = Analysis(
    ["app.py", "speak.py"],
    pathex=["."],
    datas=datas,
    hiddenimports=hidden,
    excludes=["matplotlib", "pandas", "tensorboard", "torchvision", "torchaudio",
              "transformers", "IPython", "jupyter", "notebook", "pytest", "gradio", "librosa"],
)
pyz = PYZ(a.pure)
app_script = [s for s in a.scripts if s[0] == "app"]
cli_script = [s for s in a.scripts if s[0] == "speak"]
common = [s for s in a.scripts if s[0] not in ("app", "speak")]
exe = EXE(pyz, common + app_script, [], exclude_binaries=True,
          name="WallonTTS", console=False)          # window app, no console
cli = EXE(pyz, common + cli_script, [], exclude_binaries=True,
          name="wallon-speak", console=True)        # command-line tool
coll = COLLECT(exe, cli, a.binaries, a.datas, name="WallonTTS")
