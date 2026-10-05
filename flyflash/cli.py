from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .util import runtime


def main(argv=None):
    p = argparse.ArgumentParser(description="FlyWire-guided flash candidate selection; external physics oracle required")
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("doctor", help="Detect CPU, GPU, PyTorch, and CUDA without requiring them")
    dl = sub.add_parser("download", help="Only proofread_connections_783.feather from official Zenodo record")
    dl.add_argument("--directory", default="data")
    graph = sub.add_parser("prepare-graph", help="Extract a connected official FlyWire subgraph without evaluating any physics")
    graph.add_argument("--connections", required=True)
    graph.add_argument("--output", required=True)
    graph.add_argument("--nodes", type=int, default=256)
    graph.add_argument("--seed", type=int, default=11)
    run = sub.add_parser("run")
    run.add_argument("--config", required=True)
    run.add_argument("--connections", help="Local path to proofread_connections_783.feather")
    run.add_argument("--resume", action="store_true")
    run.add_argument("--stop-after", type=int, help="Pause each arm at this total charged evaluation count")
    ex = sub.add_parser("explain")
    ex.add_argument("--run", required=True)
    ex.add_argument("--ig-steps", type=int, default=64)
    ex.add_argument("--physical-budget", type=int)
    rep = sub.add_parser("report")
    rep.add_argument("--run", required=True)
    vis = sub.add_parser("visualize", help="Export interpretation maps as standalone PNG research figures")
    vis.add_argument("--run", required=True)
    args = p.parse_args(argv)
    try:
        if args.command == "doctor":
            print(json.dumps(runtime(), indent=2))
        elif args.command == "download":
            from .graph import download
            try:
                print(download(args.directory))
            except Exception as e:
                raise RuntimeError(f"Download unavailable: {e}. Copy the official connections file and pass --connections LOCAL_PATH. No synapses file is needed.") from e
        elif args.command == "prepare-graph":
            from .graph import prepare
            from .util import read_json
            output = Path(args.output)
            if (output / "provenance.json").exists():
                raise RuntimeError("Graph output already exists; choose a new directory")
            prepare(args.connections, output, args.nodes, args.seed)
            prov = read_json(output / "provenance.json")
            print(json.dumps({k: prov.get(k) for k in ["nodes", "edges", "doi", "version", "official_checksum_verified", "adjacency_sha256"]}, indent=2))
        elif args.command == "run":
            from .search import run
            print(run(args.config, args.connections, args.resume, args.stop_after))
        elif args.command == "explain":
            if args.ig_steps < 2 or (args.physical_budget is not None and args.physical_budget < 0):
                raise ValueError("Use at least two IG steps and nonnegative interpretation budget")
            from .explain import explain
            print(explain(args.run, args.ig_steps, args.physical_budget))
        elif args.command == "report":
            from .report import report
            print(report(args.run))
        elif args.command == "visualize":
            from .visualize import visualize
            print(visualize(args.run))
    except (RuntimeError, ValueError, OSError, ImportError) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
