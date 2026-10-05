"""Export reviewable run evidence without the large source dataset or private engines."""
import argparse
import json
from pathlib import Path
import shutil

parser = argparse.ArgumentParser()
parser.add_argument("--run", required=True)
parser.add_argument("--destination", required=True)
args = parser.parse_args()
root, destination = Path(args.run), Path(args.destination)
destination.mkdir(parents=True, exist_ok=True)
for name in ["comparison.csv", "run_status.json", "manifest.json", "config.json", "oracle_schema.json", "report.md"]:
    shutil.copy2(root / name, destination / name)
summaries = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((root / "arms").glob("graph_*/seed_*/*/summary.json"))]
(destination / "best_candidates.json").write_text(json.dumps(summaries, indent=2), encoding="utf-8")
for p in (root / "interpretation").glob("*"):
    if p.is_file() and p.suffix in [".csv", ".json", ".png"]:
        shutil.copy2(p, destination / p.name)
for folder in (root / "graphs").iterdir():
    if folder.is_dir():
        shutil.copytree(folder, destination / "graphs" / folder.name, dirs_exist_ok=True)
print(f"Exported {len(summaries)} arm summaries; full model/evaluation records remain in {root}")
