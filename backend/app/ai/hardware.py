"""Hardware-aware inference profiles for modest CPUs and future Ryzen upgrades."""

from dataclasses import dataclass
from pathlib import Path
import sys
from typing import Literal

HardwareProfileId = Literal[
    "low_ram_cpu",
    "legacy_cpu",
    "modern_cpu",
    "workstation_high",
    "custom",
]


@dataclass(frozen=True)
class HardwareProfile:
    """Safe default inference limits tuned for a class of local hardware."""

    id: HardwareProfileId
    label: str
    description: str
    device: Literal["cpu", "gpu"]
    default_threads: int
    default_context_length: int
    max_context_length: int
    default_max_tokens: int
    max_output_tokens: int
    default_gpu_layers: int
    recommended_model_range: str
    recommended_examples: tuple[str, ...]
    estimated_ram_budget_gb: float
    avx2_assumed: bool


HARDWARE_PROFILES: dict[str, HardwareProfile] = {
    "low_ram_cpu": HardwareProfile(
        id="low_ram_cpu",
        label="Low-RAM CPU (6–8 GB usable)",
        description=(
            "Ultra-conservative defaults for hosts with ~6–8 GB usable RAM "
            "(such as 8 GB systems with integrated graphics reservation)."
        ),
        device="cpu",
        default_threads=4,
        default_context_length=2048,
        max_context_length=4096,
        default_max_tokens=512,
        max_output_tokens=1024,
        default_gpu_layers=0,
        recommended_model_range="1.5B–2B quantized (Q4_K_M / Q4_0)",
        recommended_examples=("qwen2.5-coder:1.5b", "deepseek-coder:1.3b"),
        estimated_ram_budget_gb=2.0,
        avx2_assumed=False,
    ),
    "legacy_cpu": HardwareProfile(
        id="legacy_cpu",
        label="Legacy CPU (i3-2100 / 12 GB RAM)",
        description=(
            "Conservative CPU-first defaults for dual-core/4-thread Sandy Bridge systems "
            "without AVX2 and legacy GPUs (GTX 660 2 GB). No GPU offload required."
        ),
        device="cpu",
        default_threads=4,
        default_context_length=4096,
        max_context_length=8192,
        default_max_tokens=1024,
        max_output_tokens=2048,
        default_gpu_layers=0,
        recommended_model_range="1.5B–3B quantized (Q4_K_M / Q4_0)",
        recommended_examples=("qwen2.5-coder:1.5b", "qwen2.5-coder:3b"),
        estimated_ram_budget_gb=3.2,
        avx2_assumed=False,
    ),
    "modern_cpu": HardwareProfile(
        id="modern_cpu",
        label="Modern Laptop CPU (Ryzen 5 / 16 GB RAM)",
        description=(
            "Balanced defaults for Ryzen 5-class systems with AVX2 and 16 GB RAM. "
            "Supports larger context windows and 3B–7B quantized coding models."
        ),
        device="cpu",
        default_threads=8,
        default_context_length=8192,
        max_context_length=16384,
        default_max_tokens=2048,
        max_output_tokens=4096,
        default_gpu_layers=0,
        recommended_model_range="3B–7B quantized (Q4_K_M)",
        recommended_examples=("qwen2.5-coder:3b", "qwen2.5-coder:7b"),
        estimated_ram_budget_gb=6.0,
        avx2_assumed=True,
    ),
    "workstation_high": HardwareProfile(
        id="workstation_high",
        label="High-Memory Upgrade (Ryzen 7 / 32 GB+ RAM)",
        description=(
            "Expanded limits for Ryzen 7-class laptops/desktops with 32 GB+ RAM "
            "or optional verified GPU offload configured manually."
        ),
        device="cpu",
        default_threads=12,
        default_context_length=16384,
        max_context_length=32768,
        default_max_tokens=4096,
        max_output_tokens=8192,
        default_gpu_layers=0,
        recommended_model_range="7B–14B quantized (Q4_K_M / Q5_K_M)",
        recommended_examples=("qwen2.5-coder:7b", "qwen2.5-coder:14b"),
        estimated_ram_budget_gb=12.0,
        avx2_assumed=True,
    ),
    "custom": HardwareProfile(
        id="custom",
        label="Custom Manual Profile",
        description=(
            "Uses explicit user-configured thread count, context length, output limit, "
            "and GPU layer settings within safe backend validation bounds."
        ),
        device="cpu",
        default_threads=4,
        default_context_length=4096,
        max_context_length=32768,
        default_max_tokens=1024,
        max_output_tokens=8192,
        default_gpu_layers=0,
        recommended_model_range="User-selected based on available RAM/VRAM",
        recommended_examples=(),
        estimated_ram_budget_gb=0.0,
        avx2_assumed=False,
    ),
}


def get_hardware_profile(profile_id: str | None) -> HardwareProfile:
    """Return a matching HardwareProfile, falling back to conservative legacy_cpu."""
    if profile_id and profile_id in HARDWARE_PROFILES:
        return HARDWARE_PROFILES[profile_id]
    return HARDWARE_PROFILES["legacy_cpu"]


def detect_host_memory_gb() -> tuple[float | None, float | None]:
    """Return (total_gb, available_gb) using stdlib only, or (None, None) if unavailable."""
    try:
        if sys.platform == "win32":
            import ctypes

            class _MemoryStatusEx(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            stat = _MemoryStatusEx()
            stat.dwLength = ctypes.sizeof(_MemoryStatusEx)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
                gib = 1024**3
                return (
                    round(stat.ullTotalPhys / gib, 1),
                    round(stat.ullAvailPhys / gib, 1),
                )
        elif Path("/proc/meminfo").exists():
            total_kb = avail_kb = None
            for line in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
                if line.startswith("MemTotal:"):
                    total_kb = int(line.split()[1])
                elif line.startswith("MemAvailable:"):
                    avail_kb = int(line.split()[1])
            if total_kb is not None and avail_kb is not None:
                return (round(total_kb / (1024**2), 1), round(avail_kb / (1024**2), 1))
    except Exception:
        return (None, None)
    return (None, None)
