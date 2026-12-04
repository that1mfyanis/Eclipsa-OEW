import csv
from collections import Counter, defaultdict

path = "data/derived/thermal/all_features.csv"

labels = Counter()
splits = defaultdict(Counter)
total = 0

print("Reading dataset...", flush=True)

with open(path, encoding="utf-8-sig", newline="") as f:
    reader = csv.DictReader(f)

    for row in reader:
        label = row["label"].strip() or "UNLABELED"
        split = row["split"]

        labels[label] += 1
        splits[split][label] += 1
        total += 1

        if total % 25000 == 0:
            print(f"Processed {total:,} rows...", flush=True)

print(f"\nTotal rows: {total:,}")

print("\nLabel distribution:")
for label, count in labels.items():
    print(f"{label}: {count:,}")

print("\nLabel distribution by split:")
for split, counts in splits.items():
    print(f"\n{split}:")
    for label, count in counts.items():
        print(f"  {label}: {count:,}")