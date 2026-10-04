from __future__ import annotations

import hashlib
import importlib.util
import importlib.metadata
import json
import os
import platform
import subprocess
from pathlib import Path

import numpy as np


def json_default(x):
    if isinstance(x, np.ndarray):
        return x.tolist()
    if isinstance(x, np.generic):
        return x.item()
    if isinstance(x, Path):
        return str(x)
    raise TypeError(type(x).__name__)


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(value, indent=2, ensure_ascii=False,
                              default=json_default, allow_nan=False), encoding="utf-8")
    os.replace(tmp, path)


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def digest(path, algorithm="sha256"):
    h = hashlib.new(algorithm)
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=json_default,
                                    allow_nan=False).encode()).hexdigest()


def runtime():
    result = {"platform": platform.platform(), "python": platform.python_version(),
              "cpu_count": os.cpu_count(), "torch_installed": False,
              "cuda_available": False, "gpus": []}
    result["package_versions"] = {}
    for name in ["numpy", "scipy", "pandas", "torch", "pyarrow", "optuna", "matplotlib"]:
        try:
            result["package_versions"][name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            result["package_versions"][name] = None
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total,driver_version",
                            "--format=csv,noheader"], capture_output=True, text=True, timeout=10)
        result["nvidia_smi"] = r.stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        result["nvidia_smi"] = "unavailable"
    if importlib.util.find_spec("torch"):
        try:
            import torch
            result.update(torch_installed=True, torch_version=torch.__version__,
                          cuda_available=torch.cuda.is_available())
            if torch.cuda.is_available():
                result["gpus"] = [{"name": torch.cuda.get_device_properties(i).name,
                                   "vram_bytes": torch.cuda.get_device_properties(i).total_memory}
                                  for i in range(torch.cuda.device_count())]
        except (ImportError, OSError) as e:
            result["torch_error"] = str(e)
    try:
        result["ram_bytes"] = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
    except (AttributeError, ValueError):
        result["ram_bytes"] = None
    for name, path in [("effective_ram_limit", "/sys/fs/cgroup/memory.max"),
                       ("cpu_quota", "/sys/fs/cgroup/cpu.max")]:
        if Path(path).exists():
            result[name] = Path(path).read_text().strip()
    if os.name == "nt":
        import ctypes
        class MemoryStatus(ctypes.Structure):
            _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
                (n, ctypes.c_ulonglong) for n in ["total_phys", "avail_phys", "total_page", "avail_page", "total_virt", "avail_virt", "avail_extended"]]
        status = MemoryStatus()
        status.length = ctypes.sizeof(status)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            result["ram_bytes"] = status.total_phys
    return result
