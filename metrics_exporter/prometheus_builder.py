"""
Prometheus metrics builder.

Queries SLURM and Cassandra to produce Prometheus exposition format text.
Optionally enriches with BCM real power data or falls back to TDP estimation.
"""

import subprocess
from collections import defaultdict
from datetime import datetime

from config import settings
from metrics_exporter.bcm_client import BCMClient
from metrics_exporter.power_estimator import estimate_job_power, estimate_node_power


_bcm = BCMClient()


def build_prometheus_metrics(jobDB) -> str:
    """Build full Prometheus exposition text from SLURM + Cassandra + BCM."""
    lines = []
    job_node_map = {}

    # ── Active SLURM jobs from squeue ────────────────────────────────────
    try:
        out = subprocess.check_output(
            ["squeue", "-h", "--format=%i %T %N %u %j %C %m"]
        ).decode()
        running = pending = 0
        for row in out.strip().split("\n"):
            if not row.strip():
                continue
            parts = row.strip().split()
            if len(parts) < 5:
                continue
            jid, state, node, user, name = parts[0], parts[1], parts[2], parts[3], parts[4]
            cpus = parts[5] if len(parts) > 5 else "0"
            mem = parts[6] if len(parts) > 6 else "0"
            if state == "RUNNING":
                running += 1
                job_node_map[jid] = node
            elif state == "PENDING":
                pending += 1
            lines.append(
                f'deeplm_job_info{{job_id="{jid}",state="{state}",'
                f'node="{node}",user="{user}",name="{name}",'
                f'cpus="{cpus}",mem="{mem}"}} 1'
            )
        lines.insert(0, "# HELP deeplm_job_info SLURM job metadata (1 = present)")
        lines.insert(1, "# TYPE deeplm_job_info gauge")
        lines.append("# HELP deeplm_jobs_running Number of RUNNING jobs")
        lines.append("# TYPE deeplm_jobs_running gauge")
        lines.append(f"deeplm_jobs_running {running}")
        lines.append("# HELP deeplm_jobs_pending Number of PENDING jobs")
        lines.append("# TYPE deeplm_jobs_pending gauge")
        lines.append(f"deeplm_jobs_pending {pending}")
    except Exception as e:
        lines.append(f"# squeue error: {e}")

    # ── Per-job utilisation from Cassandra ────────────────────────────────
    try:
        rows = jobDB.get_all_latest_job_metrics()
        lines.append("# HELP deeplm_job_cpu_util CPU utilisation percent per job")
        lines.append("# TYPE deeplm_job_cpu_util gauge")
        lines.append("# HELP deeplm_job_gpu_util GPU utilisation percent per job")
        lines.append("# TYPE deeplm_job_gpu_util gauge")
        lines.append("# HELP deeplm_job_cpu_mem_util CPU memory utilisation percent per job")
        lines.append("# TYPE deeplm_job_cpu_mem_util gauge")
        lines.append("# HELP deeplm_job_gpu_mem_util GPU memory utilisation percent per job")
        lines.append("# TYPE deeplm_job_gpu_mem_util gauge")
        lines.append("# HELP deeplm_job_priority Job priority value")
        lines.append("# TYPE deeplm_job_priority gauge")
        for r in rows:
            jid = r.slurm_job_id
            cpu = r.cpu_util if r.cpu_util is not None else 0
            gpu = r.gpu_util if r.gpu_util is not None else 0
            cmem = r.cpu_mem_util if r.cpu_mem_util is not None else 0
            gmem = r.gpu_mem_util if r.gpu_mem_util is not None else 0
            pri = r.job_priority if r.job_priority is not None else 0
            lines.append(f'deeplm_job_cpu_util{{job_id="{jid}"}} {cpu}')
            lines.append(f'deeplm_job_gpu_util{{job_id="{jid}"}} {gpu}')
            lines.append(f'deeplm_job_cpu_mem_util{{job_id="{jid}"}} {cmem}')
            lines.append(f'deeplm_job_gpu_mem_util{{job_id="{jid}"}} {gmem}')
            lines.append(f'deeplm_job_priority{{job_id="{jid}"}} {pri}')
        lines.append("# HELP deeplm_tracked_jobs_total Jobs with metrics in Cassandra")
        lines.append("# TYPE deeplm_tracked_jobs_total gauge")
        lines.append(f"deeplm_tracked_jobs_total {len(rows)}")
    except Exception as e:
        lines.append(f"# cassandra job_metrics error: {e}")

    # ── Static job info from Cassandra ───────────────────────────────────
    try:
        infos = jobDB.get_all_job_info()
        lines.append("# HELP deeplm_job_static Static job resource allocation")
        lines.append("# TYPE deeplm_job_static gauge")
        for info in infos:
            jid = info.slurm_job_id
            cpu_alloc = info.slurm_job_mincpu if info.slurm_job_mincpu else 0
            mem_alloc = info.slurm_job_minmem if info.slurm_job_minmem else 0
            acct = info.slurm_account or "unknown"
            qos = info.slurm_job_qos or "normal"
            lines.append(
                f'deeplm_job_static{{job_id="{jid}",account="{acct}",'
                f'qos="{qos}",allocated_cpus="{cpu_alloc}",'
                f'allocated_mem="{mem_alloc}"}} 1'
            )
    except Exception as e:
        lines.append(f"# cassandra job_info error: {e}")

    # ── System CPU metrics from Cassandra ────────────────────────────────
    try:
        sys_rows = list(jobDB.session.execute(
            "SELECT node_id, core_id, user_util, system_util, idle, iowait "
            "FROM system_cpu_metrics PER PARTITION LIMIT 1"
        ))
        if sys_rows:
            lines.append("# HELP deeplm_node_cpu_user_util Per-core user CPU percent")
            lines.append("# TYPE deeplm_node_cpu_user_util gauge")
            lines.append("# HELP deeplm_node_cpu_system_util Per-core system CPU percent")
            lines.append("# TYPE deeplm_node_cpu_system_util gauge")
            lines.append("# HELP deeplm_node_cpu_idle Per-core CPU idle percent")
            lines.append("# TYPE deeplm_node_cpu_idle gauge")
            lines.append("# HELP deeplm_node_cpu_iowait Per-core CPU iowait percent")
            lines.append("# TYPE deeplm_node_cpu_iowait gauge")
            for sr in sys_rows:
                nid, cid = sr.node_id, sr.core_id
                lines.append(f'deeplm_node_cpu_user_util{{node="{nid}",core="{cid}"}} {sr.user_util or 0}')
                lines.append(f'deeplm_node_cpu_system_util{{node="{nid}",core="{cid}"}} {sr.system_util or 0}')
                lines.append(f'deeplm_node_cpu_idle{{node="{nid}",core="{cid}"}} {sr.idle or 0}')
                lines.append(f'deeplm_node_cpu_iowait{{node="{nid}",core="{cid}"}} {sr.iowait or 0}')
    except Exception:
        pass

    # ── System GPU metrics from Cassandra ────────────────────────────────
    try:
        gpu_rows = list(jobDB.session.execute(
            "SELECT node_id, gpu_id, gpu_util, memory_util, memory_used, memory_total "
            "FROM system_gpu_metrics PER PARTITION LIMIT 1"
        ))
        if gpu_rows:
            lines.append("# HELP deeplm_node_gpu_util Per-GPU utilisation percent")
            lines.append("# TYPE deeplm_node_gpu_util gauge")
            lines.append("# HELP deeplm_node_gpu_mem_used Per-GPU memory used MB")
            lines.append("# TYPE deeplm_node_gpu_mem_used gauge")
            lines.append("# HELP deeplm_node_gpu_mem_total Per-GPU memory total MB")
            lines.append("# TYPE deeplm_node_gpu_mem_total gauge")
            for gr in gpu_rows:
                nid, gid = gr.node_id, gr.gpu_id
                lines.append(f'deeplm_node_gpu_util{{node="{nid}",gpu="{gid}"}} {gr.gpu_util or 0}')
                lines.append(f'deeplm_node_gpu_mem_used{{node="{nid}",gpu="{gid}"}} {gr.memory_used or 0}')
                lines.append(f'deeplm_node_gpu_mem_total{{node="{nid}",gpu="{gid}"}} {gr.memory_total or 0}')
    except Exception:
        pass

    # ── BCM power metrics (real data) ────────────────────────────────────
    bcm_node_data = _bcm.fetch_all_nodes()

    if bcm_node_data:
        _build_bcm_metrics(lines, bcm_node_data, jobDB, job_node_map)
    else:
        _build_estimated_metrics(lines, jobDB, job_node_map)

    return "\n".join(lines) + "\n"


def _build_bcm_metrics(lines, bcm_node_data, jobDB, job_node_map):
    """Append real BCM power metrics."""
    for name, mtype in [
        ("deeplm_bcm_node_power_watts", "gauge"),
        ("deeplm_bcm_gpu_power_node_watts", "gauge"),
        ("deeplm_bcm_cpu_power_node_watts", "gauge"),
        ("deeplm_bcm_gpu_temperature_celsius", "gauge"),
        ("deeplm_bcm_gpu_utilization_pct", "gauge"),
        ("deeplm_bcm_gpu_mem_used_bytes", "gauge"),
        ("deeplm_bcm_gpu_mem_total_bytes", "gauge"),
        ("deeplm_bcm_gpu_fan_speed_pct", "gauge"),
        ("deeplm_node_cpu_util_pct", "gauge"),
        ("deeplm_node_mem_util_pct", "gauge"),
    ]:
        lines.append(f"# HELP {name} BCM real metric")
        lines.append(f"# TYPE {name} {mtype}")

    cluster_gpu_power = cluster_cpu_power = 0.0

    for node, raw in bcm_node_data.items():
        gpu_power = raw.get("gpu_power_usage:gpu0", 0.0) or 0.0
        cpu_power = raw.get("cpu_power_usage:total", 0.0) or 0.0
        gpu_temp = raw.get("gpu_temperature:gpu0", 0.0) or 0.0
        gpu_util = (raw.get("gpu_utilization:gpu0", 0.0) or 0.0) * 100
        gpu_mem = raw.get("gpu_mem_used:gpu0", 0.0) or 0.0
        gpu_fan = raw.get("gpu_fan_speed:gpu0", 0.0) or 0.0
        gpu_mem_total = raw.get("gpu_mem_total:gpu0", 0.0) or 0.0
        cpu_util_pct = (raw.get("CPUUsage", 0.0) or 0.0) * 100
        mem_util_pct = (raw.get("MemoryUtilization", 0.0) or 0.0) * 100
        total_pow = gpu_power + cpu_power
        cluster_gpu_power += gpu_power
        cluster_cpu_power += cpu_power

        lines.append(f'deeplm_bcm_node_power_watts{{node="{node}"}} {total_pow:.3f}')
        lines.append(f'deeplm_bcm_gpu_power_node_watts{{node="{node}"}} {gpu_power:.3f}')
        lines.append(f'deeplm_bcm_cpu_power_node_watts{{node="{node}"}} {cpu_power:.3f}')
        lines.append(f'deeplm_bcm_gpu_temperature_celsius{{node="{node}"}} {gpu_temp:.1f}')
        lines.append(f'deeplm_bcm_gpu_utilization_pct{{node="{node}"}} {gpu_util:.2f}')
        lines.append(f'deeplm_bcm_gpu_mem_used_bytes{{node="{node}"}} {gpu_mem:.0f}')
        lines.append(f'deeplm_bcm_gpu_mem_total_bytes{{node="{node}"}} {gpu_mem_total:.0f}')
        lines.append(f'deeplm_bcm_gpu_fan_speed_pct{{node="{node}"}} {gpu_fan:.1f}')
        lines.append(f'deeplm_node_cpu_util_pct{{node="{node}"}} {cpu_util_pct:.2f}')
        lines.append(f'deeplm_node_mem_util_pct{{node="{node}"}} {mem_util_pct:.2f}')

        # Write to Cassandra for LP solver
        try:
            cpu_frac = raw.get("CPUUsage", 0.0) or 0.0
            mem_frac = raw.get("MemoryUtilization", 0.0) or 0.0
            now = datetime.utcnow()
            jobDB.session.execute("""
                INSERT INTO node_metrics (
                    node_id, ts, cpu_idle, mem_free, mem_used,
                    gpu_util_pct, gpu_mem_used_mb, gpu_mem_total_mb,
                    gpu_power_watts, gpu_power_limit_watts,
                    gpu_temperature_c, gpu_fan_speed_pct,
                    cpu_power_watts, cpu_util_pct, mem_util_pct, updated_at
                ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            """, (
                node, now,
                settings.NODE_TOTAL_CPU_CORES * (1.0 - cpu_frac),
                int(settings.NODE_TOTAL_MEM_MB * (1.0 - mem_frac)),
                int(settings.NODE_TOTAL_MEM_MB * mem_frac),
                gpu_util, gpu_mem / 1048576.0, gpu_mem_total / 1048576.0,
                gpu_power, settings.GPU_POWER_LIMIT_WATTS,
                gpu_temp, gpu_fan, cpu_power,
                cpu_frac * 100.0, mem_frac * 100.0, now,
            ))
        except Exception:
            pass

    # Cluster totals
    lines.append("# HELP deeplm_bcm_cluster_gpu_power_watts BCM total cluster GPU power (W)")
    lines.append("# TYPE deeplm_bcm_cluster_gpu_power_watts gauge")
    lines.append(f'deeplm_bcm_cluster_gpu_power_watts{{cluster="deeplm"}} {cluster_gpu_power:.3f}')
    lines.append("# HELP deeplm_bcm_cluster_total_power_watts BCM total cluster power (W)")
    lines.append("# TYPE deeplm_bcm_cluster_total_power_watts gauge")
    lines.append(f'deeplm_bcm_cluster_total_power_watts{{cluster="deeplm"}} {cluster_gpu_power + cluster_cpu_power:.3f}')

    # Per-job power distribution
    _build_job_power_lines(lines, bcm_node_data, jobDB, job_node_map, real=True)


def _build_estimated_metrics(lines, jobDB, job_node_map):
    """Append TDP-estimated power metrics when BCM is unavailable."""
    try:
        est_rows = jobDB.get_all_latest_job_metrics()
        node_power_map = {}

        if est_rows:
            lines.append("# HELP deeplm_bcm_job_power_watts Job power consumption (estimated)")
            lines.append("# TYPE deeplm_bcm_job_power_watts gauge")
            lines.append("# HELP deeplm_bcm_gpu_power_watts GPU power consumption (estimated)")
            lines.append("# TYPE deeplm_bcm_gpu_power_watts gauge")
            lines.append("# HELP deeplm_bcm_cpu_power_watts CPU power consumption (estimated)")
            lines.append("# TYPE deeplm_bcm_cpu_power_watts gauge")

            for r in est_rows:
                jid = r.slurm_job_id
                est = estimate_job_power(float(r.cpu_util or 0), float(r.gpu_util or 0))
                lines.append(f'deeplm_bcm_job_power_watts{{job_id="{jid}"}} {est["total_watts"]:.1f}')
                lines.append(f'deeplm_bcm_gpu_power_watts{{job_id="{jid}"}} {est["gpu_watts"]:.1f}')
                lines.append(f'deeplm_bcm_cpu_power_watts{{job_id="{jid}"}} {est["cpu_watts"]:.1f}')

                node_name = job_node_map.get(str(jid), "idle")
                if node_name not in node_power_map:
                    node_power_map[node_name] = {"total": 0.0, "jobs": 0}
                node_power_map[node_name]["total"] += est["total_watts"]
                node_power_map[node_name]["jobs"] += 1

        if node_power_map:
            lines.append("# HELP deeplm_bcm_node_power_watts Node total power (estimated)")
            lines.append("# TYPE deeplm_bcm_node_power_watts gauge")
            lines.append("# HELP deeplm_bcm_node_temperature Node temperature C (estimated)")
            lines.append("# TYPE deeplm_bcm_node_temperature gauge")
            for node, info in node_power_map.items():
                est = estimate_node_power(info["total"])
                lines.append(f'deeplm_bcm_node_power_watts{{node="{node}"}} {est["power_watts"]:.1f}')
                lines.append(f'deeplm_bcm_node_temperature{{node="{node}"}} {est["temperature_c"]:.1f}')
    except Exception:
        pass


def _build_job_power_lines(lines, bcm_node_data, jobDB, job_node_map, real=False):
    """Distribute node power proportionally across jobs."""
    all_job_metrics = jobDB.get_all_latest_job_metrics()
    if not all_job_metrics:
        return

    jobs_by_node = defaultdict(list)
    for r in all_job_metrics:
        node_name = job_node_map.get(str(r.slurm_job_id), "unknown")
        jobs_by_node[node_name].append(r)

    lines.append("# HELP deeplm_bcm_job_power_watts BCM job power share (W)")
    lines.append("# TYPE deeplm_bcm_job_power_watts gauge")
    lines.append("# HELP deeplm_bcm_gpu_power_watts BCM GPU power share per job (W)")
    lines.append("# TYPE deeplm_bcm_gpu_power_watts gauge")
    lines.append("# HELP deeplm_bcm_cpu_power_watts BCM CPU power share per job (W)")
    lines.append("# TYPE deeplm_bcm_cpu_power_watts gauge")

    for node, jobs in jobs_by_node.items():
        raw = bcm_node_data.get(node, {})
        gpu_pw = raw.get("gpu_power_usage:gpu0", 0.0) or 0.0
        cpu_pw = raw.get("cpu_power_usage:total", 0.0) or 0.0
        tot_gpu = sum(float(r.gpu_util or 0) for r in jobs) or 1.0
        tot_cpu = sum(float(r.cpu_util or 0) for r in jobs) or 1.0
        for r in jobs:
            jid = r.slurm_job_id
            gpu_share = gpu_pw * (float(r.gpu_util or 0) / tot_gpu)
            cpu_share = cpu_pw * (float(r.cpu_util or 0) / tot_cpu)
            lines.append(f'deeplm_bcm_job_power_watts{{job_id="{jid}",node="{node}"}} {gpu_share + cpu_share:.3f}')
            lines.append(f'deeplm_bcm_gpu_power_watts{{job_id="{jid}",node="{node}"}} {gpu_share:.3f}')
            lines.append(f'deeplm_bcm_cpu_power_watts{{job_id="{jid}",node="{node}"}} {cpu_share:.3f}')
