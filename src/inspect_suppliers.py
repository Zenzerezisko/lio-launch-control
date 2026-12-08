
from pathlib import Path
import csv
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
SUPPLIER_DIR = ROOT / "Data" / "live" / "suppliers"

for file in sorted(SUPPLIER_DIR.rglob("*.csv")):
    try:
        with file.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            columns = reader.fieldnames or []
            rows = list(reader)

        print("\n" + "=" * 70)
        print("FILE:", file.relative_to(SUPPLIER_DIR))
        print("ROWS:", len(rows))
        print("COLUMNS:", columns)

        if rows:
            print("SAMPLE:")
            for row in rows[:2]:
                print(row)

    except Exception as error:
        print("Could not read:", file.name, error)
