"""
TDP-based power estimation fallback.

Used when BCM is not available. Estimates power consumption from
CPU and GPU utilization using a linear TDP model.
"""

from config import settings


# Idle baselines (watts)
CPU_IDLE_WATTS = 15.0
GPU_IDLE_WATTS = 25.0
NODE_IDLE_WATTS = 80.0

# Temperature estimation
TEMP_IDLE_C = 35.0
TEMP_PER_WATT = 0.15
TEMP_MAX_C = 95.0


def estimate_job_power(cpu_pct: float, gpu_pct: float) -> dict:
    """Estimate power for a single job based on utilization."""
    cpu_w = CPU_IDLE_WATTS + (cpu_pct / 100.0) * (settings.CPU_POWER_TDP_WATTS - CPU_IDLE_WATTS)
    gpu_w = GPU_IDLE_WATTS + (gpu_pct / 100.0) * (settings.GPU_POWER_LIMIT_WATTS - GPU_IDLE_WATTS)
    return {"cpu_watts": cpu_w, "gpu_watts": gpu_w, "total_watts": cpu_w + gpu_w}


def estimate_node_power(total_job_watts: float) -> dict:
    """Estimate node-level power and temperature."""
    node_w = NODE_IDLE_WATTS + total_job_watts
    temp_c = min(TEMP_IDLE_C + total_job_watts * TEMP_PER_WATT, TEMP_MAX_C)
    return {"power_watts": node_w, "temperature_c": temp_c}
