"""Run with Python 3.11+ and Node. No worker, model or network required."""
import ast
import csv
import hashlib
import json
from pathlib import Path
import subprocess

root = Path(__file__).resolve().parents[1]
source = root / "crystal-garden"
tracked = subprocess.check_output(
    ["git", "ls-files", "-z", "crystal-garden"], cwd=root
).decode().split("\0")
files = {root / rel for rel in tracked if rel}
for name in ("Studio/src/garden.css", "Studio/src/main.rs", "Studio/Cargo.lock",
             "Face/FACE_CONTRACT.py", "Model/MODEL_DISPATCHER.py",
             "Registry/MODEL_REGISTRY.py", "Studio/enhancement_adapter.py"):
    assert source / name in files, name

for p in sorted(files):
    assert p.suffix.lower() in {
        "", ".md", ".txt", ".csv", ".py", ".js", ".rs", ".rc", ".res",
        ".ico", ".html", ".css", ".toml", ".lock", ".json", ".cmd"
    } or p.parent == source / "Studio/notices", p
    assert not set(p.relative_to(source).parts) & {
        "Profile", "jobs", "gallery", "target", "state.json",
        "LOCAL_PATHS.json", "REGISTRY_CONFIG.json"
    }, p
    if p.suffix == ".py":
        ast.parse(p.read_text("utf-8-sig"), filename=str(p))
    elif p.suffix == ".json":
        json.loads(p.read_text("utf-8-sig"))
    elif p.suffix == ".js":
        subprocess.run(["node", "--check", str(p)], check=True)

freeze = source / "freeze/P11_20261215_015536"
with (freeze / "SHA256_MANIFEST.csv").open(encoding="utf-8-sig") as stream:
    pins = {row["path"].split("\\")[-1]: row["sha256"] for row in csv.DictReader(stream)}
for worker in ("p07_lowvram_v1.py", "p09_face_cpu.py"):
    path = freeze / "core" / worker
    assert path in files and hashlib.sha256(path.read_bytes()).hexdigest() == pins[worker].lower()
print(f"PASS snapshot checks across {len(files)} tracked files, including both P11 pins")
