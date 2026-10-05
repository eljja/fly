"""One authorized network step: official connections + optional runtime packages.

Never requests the large full-synapses file. Uses inherited proxy/CA settings.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import urllib.request


ROOT = Path(__file__).resolve().parents[1]
NAME = "proofread_connections_783.feather"


def checksum(path, algorithm):
    h = hashlib.new(algorithm)
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def get_connections():
    data = ROOT / "data"
    data.mkdir(exist_ok=True)
    record_path = data / "zenodo_record_10676866.json"
    if record_path.exists():
        record = json.loads(record_path.read_text(encoding="utf-8"))
    else:
        with urllib.request.urlopen("https://zenodo.org/api/records/10676866", timeout=30) as r:
            record = json.load(r)
        record_path.write_text(json.dumps(record, indent=2), encoding="utf-8")
    files = [f for f in record["files"] if f["key"] == NAME]
    if len(files) != 1:
        raise RuntimeError("Official record is missing the exact connections file")
    meta = files[0]
    if meta["size"] > 1_000_000_000:
        raise RuntimeError("Connections download exceeds guard")
    target = data / NAME
    algorithm, expected = meta["checksum"].split(":", 1)
    if not target.exists() or checksum(target, algorithm) != expected:
        partial = data / (NAME + ".partial")
        url = meta["links"].get("content") or meta["links"]["self"]
        offset = partial.stat().st_size if partial.exists() else 0
        if offset >= meta["size"]:
            if offset == meta["size"] and checksum(partial, algorithm) == expected:
                os.replace(partial, target)
                return get_connections()
            offset = 0
        request = urllib.request.Request(url)
        if offset:
            request.add_header("Range", f"bytes={offset}-")
        print(f"Downloading only {NAME}: {meta['size']} bytes; existing partial {offset} bytes", flush=True)
        with urllib.request.urlopen(request, timeout=60) as response:
            if offset and response.status == 206:
                if not response.headers.get("Content-Range", "").startswith(f"bytes {offset}-"):
                    raise RuntimeError("Server returned an unexpected partial range")
                mode = "ab"
                print("Resuming verified byte offset " + str(offset), flush=True)
            else:
                mode, offset = "wb", 0
            with partial.open(mode) as out:
                total = offset
                next_report = offset + (32 << 20)
                for block in iter(lambda: response.read(1 << 20), b""):
                    total += len(block)
                    if total > meta["size"]:
                        raise RuntimeError("Download exceeds published size")
                    out.write(block)
                    if total >= next_report:
                        print(f"Connections download: {total / meta['size']:.0%}", flush=True)
                        next_report += 32 << 20
        if total != meta["size"] or checksum(partial, algorithm) != expected:
            raise RuntimeError("Official size/checksum verification failed; partial retained for inspection")
        os.replace(partial, target)
    provenance = {"doi": "10.5281/zenodo.10676866", "record_doi": record.get("doi"),
                  "record_url": "https://zenodo.org/api/records/10676866",
                  "filename": NAME, "version": 783, "file_metadata": meta,
                  "license": record.get("metadata", {}).get("license"),
                  "sha256": checksum(target, "sha256"), "official_checksum_verified": True}
    target.with_suffix(".provenance.json").write_text(json.dumps(provenance, indent=2), encoding="utf-8")
    print("Official connections checksum VERIFIED: " + expected, flush=True)
    return str(target)


def install_runtime(torch_cpu):
    venv = ROOT / ".venv"
    subprocess.run([sys.executable, "-m", "venv", "--system-site-packages", str(venv)], check=True)
    python = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    command = [str(python), "-m", "pip", "install", "--no-cache-dir", "--index-url", "https://pypi.org/simple",
               "pyarrow>=16,<24", "optuna>=4,<5"]
    subprocess.run(command, cwd=ROOT, check=True, timeout=600)
    if torch_cpu:
        subprocess.run([str(python), "-m", "pip", "install", "--no-cache-dir", "--index-url",
                        "https://download.pytorch.org/whl/cpu", "torch>=2.3,<3"],
                       cwd=ROOT, check=True, timeout=900)
    print("Runtime packages ready: " + str(python), flush=True)
    return str(python)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--torch-cpu", action="store_true")
    args = parser.parse_args()
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        jobs = [pool.submit(get_connections), pool.submit(install_runtime, args.torch_cpu)]
        for job in jobs:
            print(job.result(), flush=True)
