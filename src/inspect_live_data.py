
from pathlib import Path
import csv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "Data" / "live"

print("LIVE DATA DIRECTORY:", DATA_DIR)
print("Directory exists:", DATA_DIR.exists())

csv_files = sorted(DATA_DIR.rglob("*.csv"))

print(f"\nTotal CSV files found: {len(csv_files)}")

for file_path in csv_files:
    try:
        with file_path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            columns = reader.fieldnames or []
            rows = list(reader)

        relative_path = file_path.relative_to(DATA_DIR)

        print("\n" + "=" * 65)
        print("FILE:", relative_path)
        print("ROWS:", len(rows))
        print("COLUMNS:", columns)

    except Exception as e:
        print("\nCould not read:", file_path.name)
        print("Reason:", e)
