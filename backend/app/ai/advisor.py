"""Hardware detection and conservative model compatibility advisor.

Works across low-memory legacy PCs (e.g., i3-2100 / 12 GB RAM / GTX 660 2 GB),
iGPU-limited hosts (e.g., Ryzen 3 3200G / 5.9 GB usable), and future upgrades
without hardcoded hardware caps. All estimates are explicitly approximate.
"""

from dataclasses import dataclass, field
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
from typing import Literal

from app.ai.hardware import detect_host_memory_gb

CompatibilityVerdict = Literal["recommended", "tight_fit", "too_large", "unknown"]

ADVISOR_DISCLAIMER = (
    "Compatibility estimates are approximate based on parameter count, quantization, "
    "context window, and detected memory. Actual speed and memory usage vary by runtime, "
    "CPU instruction set (AVX/AVX2), and background apps."
)

_PARAM_RE = re.compile(r"(?<!\d)(\d+(?:\.\d+)?)\s*[bB](?![a-zA-Z0-9])")
_QUANT_RE = re.compile(
    r"(IQ[1-4]_[A-Z0-9]+|Q[2-8]_[A-Z0-9_]+|Q[48]_0|F16|BF16|F32|FP16)",
    re.IGNORECASE,
)

# Approximate bytes per parameter by quantization family (conservative).
_BYTES_PER_PARAM: dict[str, float] = {
    "Q2_K": 0.36,
    "IQ3_XXS": 0.42,
    "Q3_K_M": 0.48,
    "Q4_0": 0.56,
    "Q4_K_S": 0.56,
    "Q4_K_M": 0.62,
    "Q5_0": 0.68,
    "Q5_K_M": 0.74,
    "Q6_K": 0.85,
    "Q8_0": 1.08,
    "F16": 2.05,
    "FP16": 2.05,
    "BF16": 2.05,
    "F32": 4.05,
}


@dataclass(frozen=True)
class DetectedHardware:
    """Sanitized snapshot of host CPU, RAM, GPU, and VRAM."""

    cpu_name: str
    cpu_architecture: str
    logical_cores: int | None
    physical_cores: int | None
    ram_total_gb: float | None
    ram_available_gb: float | None
    gpu_name: str | None
    gpu_vram_gb: float | None
    os_name: str
    detection_notes: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class CompatibilityEstimate:
    """Approximate resource-fit estimate for a single model on host hardware."""

    model_name: str
    verdict: CompatibilityVerdict
    estimated_ram_gb: float | None
    weights_ram_gb: float | None
    kv_cache_gb: float | None
    overhead_gb: float
    usable_budget_gb: float | None
    headroom_gb: float | None
    parameter_hint: str | None
    quantization_hint: str | None
    context_length: int
    recommended_context_length: int
    recommended_gpu_layers: int
    summary: str
    reasons: list[str] = field(default_factory=list)
    disclaimer: str = ADVISOR_DISCLAIMER


@dataclass(frozen=True)
class RecommendedModelSpec:
    """Conservative model suggestion mapped to a hardware memory tier."""

    name: str
    provider: str
    parameter_size: str
    quantization: str
    approx_size_gb: float
    min_ram_gb: float
    recommended_context: int
    notes: str


RECOMMENDED_CATALOG: tuple[RecommendedModelSpec, ...] = (
    RecommendedModelSpec(
        name="deepseek-coder:1.3b",
        provider="ollama",
        parameter_size="1.3B",
        quantization="Q4_K_M",
        approx_size_gb=0.8,
        min_ram_gb=4.0,
        recommended_context=2048,
        notes="Very lightweight coding option for low-RAM hosts (6–8 GB usable).",
    ),
    RecommendedModelSpec(
        name="qwen2.5-coder:1.5b",
        provider="ollama",
        parameter_size="1.5B",
        quantization="Q4_K_M",
        approx_size_gb=1.0,
        min_ram_gb=5.0,
        recommended_context=2048,
        notes="Best conservative starter for Roblox Luau on i3-2100 or 6–8 GB usable RAM.",
    ),
    RecommendedModelSpec(
        name="qwen2.5-coder:3b",
        provider="ollama",
        parameter_size="3B",
        quantization="Q4_K_M",
        approx_size_gb=1.9,
        min_ram_gb=8.0,
        recommended_context=4096,
        notes="Balanced coding quality for 12 GB RAM CPU-first systems.",
    ),
    RecommendedModelSpec(
        name="qwen2.5-coder:7b",
        provider="ollama",
        parameter_size="7B",
        quantization="Q4_K_M",
        approx_size_gb=4.7,
        min_ram_gb=14.0,
        recommended_context=8192,
        notes="Suitable for upgraded 16 GB+ RAM laptops/desktops (e.g., Ryzen 5/7).",
    ),
    RecommendedModelSpec(
        name="qwen2.5-coder:14b",
        provider="ollama",
        parameter_size="14B",
        quantization="Q4_K_M",
        approx_size_gb=9.0,
        min_ram_gb=24.0,
        recommended_context=16384,
        notes="Only recommended for 32 GB+ RAM workstations or strong dedicated VRAM.",
    ),
)


def _detect_cpu_name_and_cores() -> tuple[str, int | None, int | None]:
    logical = os.cpu_count()
    physical: int | None = None
    cpu_name = platform.processor() or "Unknown CPU"

    if sys.platform == "win32":
        try:
            import winreg

            with winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"HARDWARE\DESCRIPTION\System\CentralProcessor\0",
            ) as key:
                reg_name, _ = winreg.QueryValueEx(key, "ProcessorNameString")
                if isinstance(reg_name, str) and reg_name.strip():
                    cpu_name = reg_name.strip()
        except OSError:
            pass
    elif Path("/proc/cpuinfo").exists():
        try:
            text = Path("/proc/cpuinfo").read_text(encoding="utf-8", errors="ignore")
            for line in text.splitlines():
                if line.lower().startswith("model name") and ":" in line:
                    cpu_name = line.split(":", 1)[1].strip()
                    break
        except OSError:
            pass

    return cpu_name, logical, physical


def _detect_gpu_info() -> tuple[str | None, float | None, list[str]]:
    notes: list[str] = []
    # Prefer nvidia-smi when available because it reports accurate VRAM.
    nvidia_smi = shutil.which("nvidia-smi")
    if nvidia_smi:
        try:
            proc = subprocess.run(
                [
                    nvidia_smi,
                    "--query-gpu=name,memory.total",
                    "--format=csv,noheader,nounits",
                ],
                capture_output=True,
                text=True,
                timeout=3,
                check=False,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                first = proc.stdout.strip().splitlines()[0]
                parts = [p.strip() for p in first.split(",")]
                if len(parts) >= 2:
                    vram_gb = round(float(parts[1]) / 1024.0, 2)
                    return parts[0], vram_gb, notes
        except (OSError, subprocess.SubprocessError, ValueError):
            notes.append("nvidia-smi query did not return usable VRAM data.")

    if sys.platform == "win32":
        try:
            proc = subprocess.run(
                [
                    "powershell",
                    "-NoProfile",
                    "-Command",
                    "Get-CimInstance Win32_VideoController | Select-Object -First 1 Name,AdapterRAM | ConvertTo-Json -Compress",
                ],
                capture_output=True,
                text=True,
                timeout=4,
                check=False,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                import json

                data = json.loads(proc.stdout.strip())
                if isinstance(data, list) and data:
                    data = data[0]
                if isinstance(data, dict):
                    name = str(data.get("Name") or "").strip() or None
                    raw_vram = data.get("AdapterRAM")
                    vram_gb: float | None = None
                    if isinstance(raw_vram, (int, float)) and raw_vram > 0:
                        vram_gb = round(float(raw_vram) / (1024**3), 2)
                    # Note: Win32_VideoController AdapterRAM caps at ~4 GB for some GPUs.
                    if vram_gb is not None and vram_gb >= 3.99:
                        notes.append(
                            "Windows WMI VRAM reporting can cap at 4 GB for some GPUs; verify actual VRAM if using a modern card."
                        )
                    return name, vram_gb, notes
        except Exception:
            notes.append("GPU detection via Windows CIM was unavailable.")

    return None, None, notes


def detect_hardware() -> DetectedHardware:
    """Detect host CPU, RAM, and GPU metadata with safe stdlib fallbacks."""
    notes: list[str] = []
    cpu_name, logical_cores, physical_cores = _detect_cpu_name_and_cores()
    total_gb, avail_gb = detect_host_memory_gb()
    if total_gb is None:
        notes.append("System RAM could not be detected automatically.")
    gpu_name, gpu_vram_gb, gpu_notes = _detect_gpu_info()
    notes.extend(gpu_notes)

    return DetectedHardware(
        cpu_name=cpu_name,
        cpu_architecture=platform.machine() or "unknown",
        logical_cores=logical_cores,
        physical_cores=physical_cores,
        ram_total_gb=total_gb,
        ram_available_gb=avail_gb,
        gpu_name=gpu_name,
        gpu_vram_gb=gpu_vram_gb,
        os_name=f"{platform.system()} {platform.release()}".strip(),
        detection_notes=notes,
    )


def _parse_params_b(raw: str | None, fallback_text: str) -> tuple[float | None, str | None]:
    for candidate in (raw, fallback_text):
        if not candidate:
            continue
        m = _PARAM_RE.search(candidate)
        if m:
            try:
                val = float(m.group(1))
                if 0.1 <= val <= 500:
                    return val, f"{m.group(1)}B"
            except ValueError:
                continue
    return None, None


def _parse_quant(raw: str | None, fallback_text: str) -> str | None:
    for candidate in (raw, fallback_text):
        if not candidate:
            continue
        m = _QUANT_RE.search(candidate)
        if m:
            return m.group(1).upper()
    return None


def _estimate_kv_cache_gb(params_b: float, context_length: int) -> float:
    """Conservative KV cache memory estimate scaled by parameter count & context."""
    # Scales gently for small 1.5B-7B models and grows with context window.
    if params_b <= 2.0:
        per_1k = 0.08
    elif params_b <= 4.0:
        per_1k = 0.13
    elif params_b <= 8.0:
        per_1k = 0.22
    elif params_b <= 15.0:
        per_1k = 0.36
    else:
        per_1k = 0.55
    return round((context_length / 1024.0) * per_1k, 2)


def estimate_model_compatibility(
    *,
    model_name: str,
    size_bytes: int | None = None,
    parameter_size: str | None = None,
    quantization: str | None = None,
    context_length: int = 4096,
    hardware: DetectedHardware | None = None,
    override_ram_total_gb: float | None = None,
    override_vram_gb: float | None = None,
) -> CompatibilityEstimate:
    """Estimate whether a model fits safely on current (or simulated) hardware."""
    hw = hardware or detect_hardware()
    total_ram = override_ram_total_gb if override_ram_total_gb is not None else hw.ram_total_gb
    vram_gb = override_vram_gb if override_vram_gb is not None else hw.gpu_vram_gb

    params_b, param_hint = _parse_params_b(parameter_size, model_name)
    quant_hint = _parse_quant(quantization, model_name)

    weights_gb: float | None = None
    reasons: list[str] = []

    if size_bytes is not None and size_bytes > 0:
        weights_gb = round((size_bytes / (1024**3)) * 1.05, 2)
        reasons.append(f"Weight footprint derived from file size ({size_bytes / (1024**3):.2f} GB).")
    elif params_b is not None:
        bpp = _BYTES_PER_PARAM.get(quant_hint or "Q4_K_M", 0.62)
        weights_gb = round(params_b * bpp, 2)
        reasons.append(
            f"Weight footprint estimated from ~{param_hint} at {quant_hint or 'Q4_K_M (assumed)'}."
        )

    overhead_gb = 0.9
    if weights_gb is None:
        return CompatibilityEstimate(
            model_name=model_name,
            verdict="unknown",
            estimated_ram_gb=None,
            weights_ram_gb=None,
            kv_cache_gb=None,
            overhead_gb=overhead_gb,
            usable_budget_gb=round(max(0.0, total_ram - 3.0), 2) if total_ram else None,
            headroom_gb=None,
            parameter_hint=param_hint,
            quantization_hint=quant_hint,
            context_length=context_length,
            recommended_context_length=2048,
            recommended_gpu_layers=0,
            summary="Cannot estimate memory fit without file size or parameter count.",
            reasons=["Model size and parameter count were not provided or recognized."],
        )

    effective_params = params_b if params_b is not None else max(1.0, weights_gb / 0.62)
    kv_cache_gb = _estimate_kv_cache_gb(effective_params, context_length)
    estimated_ram_gb = round(weights_gb + kv_cache_gb + overhead_gb, 2)

    # Conservative OS/browser/IDE reserve so Windows stays responsive.
    os_reserve_gb = 3.0 if (total_ram is not None and total_ram <= 12.5) else 4.0
    usable_budget_gb = (
        round(max(0.5, total_ram - os_reserve_gb), 2) if total_ram is not None else None
    )

    # GPU offload advice never hardcodes a model ban; uses detected VRAM.
    recommended_gpu_layers = 0
    if vram_gb is None:
        reasons.append("VRAM unknown; defaulting safely to CPU-only inference (0 GPU layers).")
    elif vram_gb < 4.0:
        reasons.append(
            f"Detected GPU VRAM ({vram_gb:.1f} GB) is below 4 GB; CPU-only mode is recommended."
        )
    elif weights_gb + kv_cache_gb <= vram_gb * 0.85:
        recommended_gpu_layers = 99
        reasons.append(
            f"GPU VRAM ({vram_gb:.1f} GB) appears large enough for full offload if supported by your runtime."
        )
    else:
        recommended_gpu_layers = 0
        reasons.append(
            f"GPU VRAM ({vram_gb:.1f} GB) is smaller than estimated weights+KV; keep CPU-first or test small partial offload manually."
        )

    if usable_budget_gb is None:
        return CompatibilityEstimate(
            model_name=model_name,
            verdict="unknown",
            estimated_ram_gb=estimated_ram_gb,
            weights_ram_gb=weights_gb,
            kv_cache_gb=kv_cache_gb,
            overhead_gb=overhead_gb,
            usable_budget_gb=None,
            headroom_gb=None,
            parameter_hint=param_hint,
            quantization_hint=quant_hint,
            context_length=context_length,
            recommended_context_length=min(context_length, 4096),
            recommended_gpu_layers=recommended_gpu_layers,
            summary=f"Estimated ~{estimated_ram_gb:.1f} GB RAM required (host RAM unavailable).",
            reasons=reasons,
        )

    headroom_gb = round(usable_budget_gb - estimated_ram_gb, 2)
    if total_ram is not None and total_ram <= 8.5:
        rec_ctx = 2048
    elif total_ram is not None and total_ram <= 12.5:
        rec_ctx = 4096
    elif total_ram is not None and total_ram <= 20.0:
        rec_ctx = 8192
    else:
        rec_ctx = 16384

    if headroom_gb >= 1.5:
        verdict: CompatibilityVerdict = "recommended"
        summary = (
            f"Likely fits comfortably (~{estimated_ram_gb:.1f} GB estimated vs "
            f"~{usable_budget_gb:.1f} GB budget after OS reserve)."
        )
    elif headroom_gb >= 0.0:
        verdict = "tight_fit"
        summary = (
            f"Tight fit (~{estimated_ram_gb:.1f} GB estimated vs ~{usable_budget_gb:.1f} GB budget). "
            "Close heavy apps and consider a lower context window."
        )
        reasons.append(f"Try reducing context length to {min(context_length, rec_ctx)} tokens.")
    else:
        verdict = "too_large"
        summary = (
            f"Exceeds safe RAM budget (~{estimated_ram_gb:.1f} GB estimated vs "
            f"~{usable_budget_gb:.1f} GB budget). Risk of heavy disk swapping or slow responses."
        )
        reasons.append(
            "Choose a smaller quantized model (e.g., 1.5B–3B Q4_K_M on 8–12 GB RAM systems)."
        )

    return CompatibilityEstimate(
        model_name=model_name,
        verdict=verdict,
        estimated_ram_gb=estimated_ram_gb,
        weights_ram_gb=weights_gb,
        kv_cache_gb=kv_cache_gb,
        overhead_gb=overhead_gb,
        usable_budget_gb=usable_budget_gb,
        headroom_gb=headroom_gb,
        parameter_hint=param_hint,
        quantization_hint=quant_hint,
        context_length=context_length,
        recommended_context_length=rec_ctx,
        recommended_gpu_layers=recommended_gpu_layers,
        summary=summary,
        reasons=reasons,
    )


def get_conservative_recommendations(hardware: DetectedHardware) -> list[RecommendedModelSpec]:
    """Return catalog models suitable for the host RAM without hardcoding caps."""
    if hardware.ram_total_gb is None:
        return [m for m in RECOMMENDED_CATALOG if m.min_ram_gb <= 8.0]
    if hardware.ram_total_gb <= 12.5:
        return [m for m in RECOMMENDED_CATALOG if m.min_ram_gb <= hardware.ram_total_gb - 2.0]
    return [m for m in RECOMMENDED_CATALOG if m.min_ram_gb <= hardware.ram_total_gb]
