
import os
import json
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen


def load_dotenv(dotenv_path=None):
    env_path = Path(dotenv_path) if dotenv_path else Path(__file__).resolve().parent.parent / ".env"
    if not env_path.is_file():
        return

    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key:
            os.environ.setdefault(key, value)


PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENV_PATH = PROJECT_ROOT / ".env"

load_dotenv(dotenv_path=ENV_PATH)

BASE_URL = os.getenv("SOONY_BASE_URL")
TOKEN = os.getenv("SOONY_API_TOKEN")

BASE_URL = BASE_URL.rstrip("/") if BASE_URL else None
HEADERS = {"Authorization": f"Bearer {TOKEN}"} if TOKEN else {}


def list_files():
    if not BASE_URL or not TOKEN:
        raise RuntimeError("Missing SOONY_BASE_URL or SOONY_API_TOKEN in the project .env file")
    request = Request(f"{BASE_URL}/api/v1/files", headers=HEADERS)
    with urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def download_file(path):
    if not BASE_URL or not TOKEN:
        raise RuntimeError("Missing SOONY_BASE_URL or SOONY_API_TOKEN in the project .env file")
    encoded_path = quote(path, safe="/")
    request = Request(f"{BASE_URL}/api/v1/files/{encoded_path}", headers=HEADERS)
    with urlopen(request, timeout=60) as response:
        return response.read()


if __name__ == "__main__":
    data = list_files()

    print("Files available:", data["count"])

    for file in data["files"][:10]:
        print(file["path"], file["sha256"])
