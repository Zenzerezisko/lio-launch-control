"""Hash-verified Soony snapshot synchronization using the existing API."""
import hashlib
import json
from pathlib import Path, PurePosixPath

from portal_client import download_file, list_files

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "Data" / "live"
MANIFEST_PATH = PROJECT_ROOT / "Data" / "portal_manifest.json"


def load_manifest():
    try:
        value = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def sync_files():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    old_manifest, new_manifest = load_manifest(), {}
    response = list_files()
    files = response.get("files", [])
    downloaded = skipped = failed = 0
    print(f"Found {len(files)} files in the Soony portal.")
    for item in files:
        remote_path = item.get("path", "")
        relative = PurePosixPath(remote_path)
        if not remote_path or relative.is_absolute() or ".." in relative.parts or "\\" in remote_path:
            print(f"Unsafe path skipped: {remote_path!r}")
            failed += 1
            continue
        target = DATA_DIR.joinpath(*relative.parts)
        try:
            target.resolve().relative_to(DATA_DIR.resolve())
        except ValueError:
            print(f"Unsafe path skipped: {remote_path!r}")
            failed += 1
            continue
        expected = item.get("sha256", "")
        if old_manifest.get(remote_path) == expected and target.is_file():
            new_manifest[remote_path] = expected
            skipped += 1
            continue
        try:
            content = download_file(remote_path)
            if hashlib.sha256(content).hexdigest() != expected:
                print(f"Hash mismatch: {remote_path}")
                failed += 1
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
            new_manifest[remote_path] = expected
            downloaded += 1
        except (OSError, RuntimeError, ValueError) as exc:
            print(f"Download failed: {remote_path} - {exc}")
            failed += 1
    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.write_text(json.dumps(new_manifest, indent=2), encoding="utf-8")
    print(f"Sync complete · downloaded/updated {downloaded} · unchanged {skipped} · failed {failed}")


if __name__ == "__main__":
    sync_files()
