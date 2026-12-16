"""Build a windowed one-folder distribution with the current Python runtime."""
from pathlib import Path
import ssl
import subprocess
import sys


def main():
    args = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
            "--windowed", "--name", "VocabDesk", "--exclude-module", "tkinter",
            "--hidden-import", "PySide6.QtSvg", "--hidden-import", "keyring.backends.Windows",
            "--collect-submodules", "win32ctypes", "--copy-metadata", "keyring"]
    # Some Python builds load this distrust list alongside ssl.py
    # whenever an SSLContext is created. Stock CPython does not need it.
    distrust = Path(ssl.__file__).with_name("codex-rejected-cas.pem")
    if distrust.is_file():
        args.extend(["--add-data", f"{distrust}:."])
    subprocess.run([*args, "run_app.py"], check=True, cwd=Path(__file__).parent)


if __name__ == "__main__":
    main()
