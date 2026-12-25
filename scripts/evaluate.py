"""Compare my hand labels with the tool's scores. Prints no player tags."""

import pandas as pd

LABELS = ["likely bot", "unsure", "clear human"]

sample = pd.read_csv("data/label_sample.csv")
labels = pd.read_csv("data/labels.csv")
data = sample.merge(labels, on="tag")
if len(data) < len(sample):
    raise SystemExit(f"Only {len(data)} of {len(sample)} accounts are labeled.")


def percent(part, whole):
    """Show a share as a percentage, or say so when it can't be measured."""
    return f"{part / whole:.0%} ({part} of {whole})" if whole else "can't be measured"


print("My labels in each group")
for group in ("top", "random"):
    counts = data[data["group"] == group]["label"].value_counts()
    summary = ", ".join(f"{label}: {counts.get(label, 0)}" for label in LABELS)
    print(f"  {group:<7} {summary}")

top = data[data["group"] == "top"]
bots = int((top["label"] == "likely bot").sum())
decided = int((top["label"] != "unsure").sum())
print("\nPrecision on the tool's top 20")
print("  leaving unsure out:       ", percent(bots, decided))
print("  counting unsure as misses:", percent(bots, len(top)))

print("\nAverage score by label")
for label in LABELS:
    scores = data[data["label"] == label]["score"]
    print(f"  {label:<12}", round(scores.mean(), 1) if len(scores) else "none")

print("\nWhy the tool picked its top 20")
reasons = top["reasons"].str.split("; ").explode().value_counts()
for reason, count in reasons.items():
    print(f"  {count:>2}  {reason}")