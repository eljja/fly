"""Exact FlyWire filename selection, connected subgraphs, and directed degree controls."""
from __future__ import annotations

import hashlib
import json
import os
from collections import deque
from pathlib import Path
from urllib.request import urlopen

import numpy as np
import pandas as pd
from scipy import sparse
from scipy.sparse.csgraph import connected_components

from .util import digest, read_json, write_json

DOI = "10.5281/zenodo.10676866"
RECORD = "https://zenodo.org/api/records/10676866"
FILENAME = "proofread_connections_783.feather"
COLUMNS = ["pre_pt_root_id", "post_pt_root_id", "syn_count"]


def download(destination):
    """Download only the connections file; use inherited proxy and TLS verification."""
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    with urlopen(RECORD, timeout=30) as r:
        record = json.load(r)
    files = [f for f in record.get("files", []) if f["key"] == FILENAME]
    if len(files) != 1:
        raise RuntimeError("Official record does not contain the exact requested filename")
    meta = files[0]
    if int(meta["size"]) > 1_000_000_000:
        raise RuntimeError("Connections file exceeds the 1 GB download guard")
    target = destination / FILENAME
    url = meta["links"].get("content") or meta["links"]["self"]
    if not target.exists():
        partial = target.with_suffix(".feather.partial")
        try:
            with urlopen(url, timeout=60) as r, partial.open("wb") as f:
                total = 0
                for block in iter(lambda: r.read(1 << 20), b""):
                    total += len(block)
                    if total > int(meta["size"]) + 1024:
                        raise RuntimeError("Downloaded content exceeds published size")
                    f.write(block)
            if total != int(meta["size"]):
                raise RuntimeError("Downloaded size differs from official metadata")
            algorithm, expected = meta["checksum"].split(":", 1)
            if digest(partial, algorithm) != expected:
                raise RuntimeError("Official checksum mismatch")
            os.replace(partial, target)
        finally:
            if partial.exists():
                partial.unlink()
    algorithm, expected = meta["checksum"].split(":", 1)
    if digest(target, algorithm) != expected:
        raise RuntimeError("Existing connections file checksum mismatch")
    write_json(target.with_suffix(".provenance.json"),
               {"doi": DOI, "record_url": RECORD, "filename": FILENAME,
                "version": 783, "file_metadata": meta, "record_doi": record.get("doi"),
                "license": record.get("metadata", {}).get("license"),
                "sha256": digest(target), "official_checksum_verified": True})
    return target


def normalized_adjacency(n, src, dst, counts):
    values = np.log1p(np.asarray(counts, dtype=np.float64))
    if not np.all(np.isfinite(values)) or np.any(values <= 0):
        raise ValueError("Synapse counts must be finite and positive")
    # Incoming weighted averages have row sums <= 1 and cannot amplify constants.
    rowsum = np.bincount(dst, weights=values, minlength=n)
    values = values / np.maximum(rowsum[dst], np.finfo(float).tiny)
    return sparse.csr_matrix((values, (dst, src)), shape=(n, n))


def save_graph(directory, ids, src, dst, counts, provenance):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    a = normalized_adjacency(len(ids), src, dst, counts)
    sparse.save_npz(directory / "adjacency.npz", a)
    pd.DataFrame({"source_index": src, "target_index": dst,
                  "source_id": [str(ids[i]) for i in src],
                  "target_id": [str(ids[i]) for i in dst], "syn_count": counts,
                  "normalized_log1p_weight": np.asarray(a[dst, src]).ravel()}).to_csv(
                      directory / "edges.csv", index=False)
    provenance.update(neuron_ids=[str(i) for i in ids], nodes=len(ids), edges=len(src),
                      normalization="log1p(syn_count), incoming-row weighted mean",
                      physical_interpretation="NONE: synapse counts are graph weights only",
                      adjacency_sha256=digest(directory / "adjacency.npz"))
    write_json(directory / "provenance.json", provenance)
    return a


def prepare(path, directory, n=256, seed=0):
    if not 256 <= n <= 512:
        raise ValueError("Initial FlyWire subgraph must have 256 to 512 neurons")
    path = Path(path)
    if path.name != FILENAME:
        raise ValueError("Expected proofread_connections_783.feather, never the full synapse file")
    try:
        frame = pd.read_feather(path, columns=COLUMNS)
    except ImportError as e:
        raise RuntimeError("Install pyarrow to read FlyWire; pass --connections a local file") from e
    if frame[COLUMNS].isna().any().any():
        raise ValueError("Null endpoints/counts in connections data")
    for c in COLUMNS[:2]:
        if not pd.api.types.is_integer_dtype(frame[c].dtype):
            raise ValueError("Root IDs must be integer typed; float conversion loses precision")
    if not np.all(np.isfinite(frame.syn_count)) or np.any(frame.syn_count <= 0):
        raise ValueError("Synapse counts must be finite and positive")
    original_rows = len(frame)
    frame = frame.loc[frame[COLUMNS[0]] != frame[COLUMNS[1]]].copy()
    frame = frame.groupby(COLUMNS[:2], sort=True, as_index=False).syn_count.sum()
    ids = np.unique(np.concatenate([frame[COLUMNS[0]].to_numpy(), frame[COLUMNS[1]].to_numpy()]))
    src = np.searchsorted(ids, frame[COLUMNS[0]].to_numpy())
    dst = np.searchsorted(ids, frame[COLUMNS[1]].to_numpy())
    weak = sparse.csr_matrix((np.ones(len(src)), (src, dst)), shape=(len(ids), len(ids)))
    weak = (weak + weak.T).tocsr()
    _, labels = connected_components(weak, directed=False)
    largest = np.flatnonzero(labels == np.argmax(np.bincount(labels)))
    if len(largest) < n:
        raise ValueError("Largest weak component smaller than requested graph")
    rng = np.random.default_rng(seed)
    root = int(rng.choice(largest))
    selected, seen, queue = [], {root}, deque([root])
    while queue and len(selected) < n:
        v = queue.popleft()
        selected.append(v)
        neighbors = weak.indices[weak.indptr[v]:weak.indptr[v + 1]].copy()
        rng.shuffle(neighbors)
        for u in neighbors:
            if int(u) not in seen:
                seen.add(int(u))
                queue.append(int(u))
    selected = np.sort(selected)
    keep = np.isin(src, selected) & np.isin(dst, selected)
    subsrc, subdst = np.searchsorted(selected, src[keep]), np.searchsorted(selected, dst[keep])
    sidecar = path.with_suffix(".provenance.json")
    provenance = read_json(sidecar) if sidecar.exists() else {
        "doi": DOI, "version": 783, "filename": FILENAME,
        "official_checksum_verified": False,
        "warning": "Local filename alone does not prove official source; checksum not verified"}
    if provenance.get("sha256") and provenance["sha256"] != digest(path):
        raise ValueError("Local file changed since provenance was recorded")
    provenance.update(source_path=str(path.resolve()), source_sha256=digest(path),
                      graph_kind="flywire", seed=seed, original_rows=original_rows,
                      preprocessing=["reject null/noninteger IDs or nonpositive counts",
                                     "drop self edges", "sum duplicate directed pairs",
                                     "seeded BFS in largest weak component; induced edges retained"],
                      selected_root_id=str(ids[root]))
    return save_graph(directory, ids[selected], subsrc, subdst,
                      frame.syn_count.to_numpy()[keep], provenance)


def fixture(directory, n=256, seed=0):
    """Connected non-FlyWire graph for offline integration testing only."""
    rng = np.random.default_rng(seed)
    pairs = {(i, (i + 1) % n) for i in range(n)}
    pairs.update((i, int(j)) for i in range(n) for j in rng.choice(n, 5, replace=False) if i != j)
    pairs = sorted(pairs)
    src, dst = np.array(pairs).T
    return save_graph(directory, ["fixture_" + str(i) for i in range(n)], src, dst,
                      rng.integers(1, 50, size=len(src)),
                      {"graph_kind": "SYNTHETIC_TEST_ONLY", "seed": seed,
                       "doi": None, "official_checksum_verified": False,
                       "preprocessing": ["directed ring plus seeded random shortcuts"]})


def rewire(directory, destination, seed):
    f = pd.read_csv(Path(directory) / "edges.csv", dtype={"source_id": str, "target_id": str})
    provenance = read_json(Path(directory) / "provenance.json")
    ids = provenance["neuron_ids"]
    src, dst = f.source_index.to_numpy().copy(), f.target_index.to_numpy().copy()
    original_src, original_dst = src.copy(), dst.copy()
    rng = np.random.default_rng(seed)
    edges = set(zip(src, dst))
    swaps, attempts = 0, 0
    target = 10 * len(src)
    while swaps < target and attempts < 100 * len(src):
        attempts += 1
        i, j = rng.choice(len(src), 2, replace=False)
        a, b, c, d = int(src[i]), int(dst[i]), int(src[j]), int(dst[j])
        if a == c or b == d or a == d or c == b or (a, d) in edges or (c, b) in edges:
            continue
        edges.remove((a, b)); edges.remove((c, d))
        edges.update([(a, d), (c, b)])
        dst[i], dst[j] = d, b
        swaps += 1
    if not swaps:
        raise ValueError("Graph cannot be rewired under directed degree constraints")
    for before, after in [(original_src, src), (original_dst, dst)]:
        if not np.array_equal(np.bincount(before, minlength=len(ids)),
                              np.bincount(after, minlength=len(ids))):
            raise AssertionError("Rewiring changed directed degrees")
    weak = sparse.csr_matrix((np.ones(len(src)), (src, dst)), shape=(len(ids), len(ids)))
    components, _ = connected_components(weak, directed=False)
    counts = rng.permutation(f.syn_count.to_numpy())
    return save_graph(destination, ids, src, dst, counts,
                      {"graph_kind": "degree_preserving_random_rewire", "seed": seed,
                       "parent_graph_sha256": provenance["adjacency_sha256"],
                       "parent_graph_kind": provenance["graph_kind"],
                       "swap_count": swaps, "attempt_count": attempts,
                       "weak_components": components,
                       "preserved": ["exact node-wise in degree", "exact node-wise out degree",
                                     "edge count", "syn_count multiset"],
                       "not_preserved": ["node-wise weighted strengths"],
                       "preprocessing": ["directed double edge swaps; reject loops and duplicates",
                                         "permute raw counts; recompute incoming normalization"]})
