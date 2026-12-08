
from pathlib import Path
import csv
import sys
from collections import Counter

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# Project directory
BASE_DIR = Path(__file__).resolve().parent.parent

# The canonical sync target is Data/live, containing soony/ and suppliers/.
DATA_DIR = BASE_DIR / "Data" / "live"

if not (DATA_DIR / "soony").is_dir():
    print("Data folder not found:", DATA_DIR)
    raise SystemExit(1)

# 1. Count files by extension
files = [f for f in DATA_DIR.rglob("*") if f.is_file()]

extensions = Counter(
    f.suffix.lower() for f in files
)

print("\n========== DATA INVENTORY ==========")
print("Total files:", len(files))

for extension, count in extensions.items():
    print(extension or "No extension", ":", count)


# 2. Inspect important CSV files
important_files = [
    "soony/erp/open_shipments.csv",
    "soony/erp/stock_snapshot.csv",
    "soony/erp/packout_log.csv",
    "soony/erp/goods_receipts.csv",
    "soony/master/products.csv",
    "soony/master/components.csv",
    "soony/master/bom.csv",
    "soony/master/sites.csv",
]

print("\n========== CSV INSPECTION ==========")

for relative_path in important_files:

    file_path = DATA_DIR / relative_path

    print("\n-----------------------------------")
    print("FILE:", relative_path)

    if not file_path.exists():
        print("File missing!")
        continue

    with open(
        file_path,
        "r",
        encoding="utf-8-sig",
        newline=""
    ) as file:

        sample = file.read(4096)
        file.seek(0)

        try:
            dialect = csv.Sniffer().sniff(
                sample,
                delimiters=",;\t"
            )
        except csv.Error:
            dialect = csv.excel

        reader = csv.DictReader(
            file,
            dialect=dialect
        )

        print("Columns:", reader.fieldnames)

        rows = list(reader)
        print("Total records:", len(rows))

        print("Sample records:")

        for row in rows[:3]:
            print(row)

print("\n========== INSPECTION COMPLETE ==========")
