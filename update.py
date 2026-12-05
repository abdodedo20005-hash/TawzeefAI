"""Optional one-shot cleanup after extracting this update over an older copy of the project.

The old Streamlit frontend lived in `ui/`, and the new frontend uses the same folder, so a plain extraction leaves the
old files behind (they are harmless, the app never imports them, but they are confusing). Run `python update.py` once
to remove them. Nothing else is touched, no database and no .env, and it is safe to run twice.

Exit code is always 0, whether or not anything was found.
"""
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LEGACY_FILES = ["ui/app.py", "ui/streamlit_app.py", "ui/api_client.py", "ui/__init__.py", "ui/streamlit_ui.py"]
LEGACY_DIRS = ["ui/__pycache__"]


def main() -> int:
    removed: list[str] = []
    for relative in LEGACY_FILES:
        path = ROOT / relative
        if path.is_file():
            path.unlink()
            removed.append(relative)
    for relative in LEGACY_DIRS:
        path = ROOT / relative
        if path.is_dir():
            shutil.rmtree(path)
            removed.append(relative + "/")
    for stray in sorted((ROOT / "ui").glob("*.pyc")) if (ROOT / "ui").is_dir() else []:
        stray.unlink()
        removed.append(f"ui/{stray.name}")
    if removed:
        print("Removed leftover Streamlit files from ui/:")
        for item in removed:
            print(f"  - {item}")
        print("Done. The new web UI in ui/ is untouched.")
    else:
        print("Nothing to clean: ui/ has no leftover Streamlit files.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
