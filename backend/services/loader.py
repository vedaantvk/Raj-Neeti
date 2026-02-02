import csv
from pathlib import Path

DATA_PATH = Path(__file__).resolve().parents[1] / "data" / "politicians.csv"

def load_politicians():
    politicians = []
    with open(DATA_PATH, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            row["id"] = int(row["id"])
            row["birth_year"] = int(row["birth_year"])
            row["term_start"] = int(row["term_start"])
            row["term_end"] = int(row["term_end"]) if row["term_end"] else None
            politicians.append(row)
    return politicians
