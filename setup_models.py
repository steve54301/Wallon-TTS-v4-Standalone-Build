"""Downloads the Walloon voice model (~450 MB) into the "models" folder."""
import os
import shutil
import sys

if getattr(sys, "frozen", False):          # packaged .exe: models sit next to it
    HERE = os.path.dirname(sys.executable)
else:
    HERE = os.path.dirname(os.path.abspath(__file__))
MODELS = os.environ.get("WALLOON_MODELS") or os.path.join(HERE, "models")
WA = os.path.join(MODELS, "walloon")


def missing():
    return not os.path.exists(os.path.join(WA, "wa_ft_v3", "G_213000.pth"))


def download():
    from huggingface_hub import snapshot_download
    snapshot_download(
        "Pipe1213/VITS_Walloon_Graphemes", repo_type="space", local_dir=WA,
        allow_patterns=["*.py", "configs/*", "text/*", "wa_ft_v3/*", "wa_ft_graphemes_v2/symbols.py"],
    )
    # training-only module that needs a C compiler -> stub
    with open(os.path.join(WA, "monotonic_align", "__init__.py"), "w") as f:
        f.write("def maximum_path(*a, **k):\n    raise NotImplementedError\n")
    # the v3 checkpoint uses the v2 symbol set
    shutil.copy(os.path.join(WA, "wa_ft_graphemes_v2", "symbols.py"),
                os.path.join(WA, "wa_ft_v3", "symbols.py"))


if __name__ == "__main__":
    print("Downloading the Walloon voice model (about 450 MB)...")
    download()
    print("Model ready.")
