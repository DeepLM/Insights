"""
DeepLM Dashboards — Main Flask Application

Combines the Prometheus metrics exporter and REST API into a single
Flask app. Run with gunicorn or `python -m metrics_exporter.app`.
"""

import time
import subprocess
import json
from datetime import datetime, timedelta
from pathlib import Path

from flask import Flask, Response, request, jsonify

from config import settings
from database.models import JobModel
from database.utils import hasher
from metrics_exporter.prometheus_builder import build_prometheus_metrics


def create_app():
    app = Flask(__name__)

    # ── Database ─────────────────────────────────────────────────────────
    jobDB = JobModel()
    jobDB.get_connection()

    # Ensure node_metrics has GPU/power columns (idempotent)
    _ensure_node_metrics_schema(jobDB)

    # ── Metrics cache ────────────────────────────────────────────────────
    _cache = {"text": "", "ts": 0.0}

    # =====================================================================
    # Prometheus metrics endpoint
    # =====================================================================

    @app.route("/metrics")
    def prometheus_metrics():
        now = time.monotonic()
        if now - _cache["ts"] < settings.METRICS_CACHE_TTL and _cache["text"]:
            return Response(_cache["text"], mimetype="text/plain")
        text = build_prometheus_metrics(jobDB)
        _cache["text"] = text
        _cache["ts"] = now
        return Response(text, mimetype="text/plain")

    # =====================================================================
    # REST API endpoints
    # =====================================================================

    @app.route("/")
    def home():
        return "DeepLM Dashboards API. See /metrics for Prometheus endpoint."

    @app.route("/api/health")
    def health():
        return jsonify({"status": "healthy", "timestamp": datetime.now().isoformat()})

    @app.route("/api/job_metrics/dynamic", methods=["POST"])
    def put_dynamic_metrics():
        try:
            data = request.get_json()
            results = []
            for m in data.get("metrics", []):
                ts = datetime.fromisoformat(m["timestamp"])
                jobDB.insert_into_job_metrics(
                    m["job_id"], ts, m["cpu_util"], m["cpu_mem_util"],
                    m["gpu_util"], m["gpu_mem_util"], m["priority"],
                )
                results.append({"job_id": m["job_id"], "status": "success"})
            return jsonify({"status": "success", "message": f"Processed {len(results)} jobs", "results": results})
        except Exception as e:
            return jsonify({"status": "error", "message": str(e)}), 500

    @app.route("/api/job_metrics/metrics", methods=["GET"])
    def get_collector_page():
        return "<h1>Metrics Collector Page</h1>"

    @app.route("/api/job_metrics/metrics", methods=["POST"])
    def put_metrics():
        try:
            data = request.get_json()
            results = []
            for m in data.get("metrics", []):
                si = m["static_info"]
                jobDB.insert_into_job(
                    m["job_id"], m["pids"], si["account"], si["time_limit"],
                    si["min_cpu"], si["min_mem"], si["min_temp_mem"],
                    si["cores_per_socket"], si["threads_per_core"],
                    si["priority"], si["qos"],
                )
                ts = datetime.fromisoformat(m["timestamp"])
                jobDB.insert_into_job_metrics(
                    m["job_id"], ts, m["cpu_util"], m["cpu_mem_util"],
                    m["gpu_util"], m["gpu_mem_util"], si["priority"],
                )
                results.append({"job_id": m["job_id"], "status": "success"})
            return jsonify({"status": "success", "message": f"Processed {len(results)} jobs", "results": results})
        except Exception as e:
            return jsonify({"status": "error", "message": str(e)}), 500

    @app.route("/api/job/prologue/insert_static", methods=["POST"])
    def insert_static():
        try:
            data = request.get_json()
            si = data["static_info"]
            hash_val = hasher(
                si["account"], si["time_limit"], si["min_cpu"], si["min_mem"],
                si["min_temp_mem"], si["cores_per_socket"],
                si["threads_per_core"], si["qos"],
            )
            if jobDB.get_hash(hash_val) is not None:
                return jsonify({"status": "already_exists", "hash": hash_val})
            jobDB.insert_into_job(
                data["job_id"], data["pids"], si["account"], si["time_limit"],
                si["min_cpu"], si["min_mem"], si["min_temp_mem"],
                si["cores_per_socket"], si["threads_per_core"],
                si["priority"], si["qos"],
            )
            return jsonify({"status": "inserted", "hash": hash_val})
        except Exception as e:
            return jsonify({"status": "error", "message": str(e)}), 500

    @app.route("/api/job/prologue/check_hash", methods=["POST"])
    def check_hash():
        query = request.args.get("jobID")
        if not query:
            return jsonify({"error": "jobID required"}), 400
        job_info = jobDB.get_job_info_by_id(int(query))
        if not job_info:
            return jsonify({"found": "false", "error": "Job not found"})
        info = job_info[0]
        hash_val = hasher(
            info.slurm_account, info.slurm_job_timelimit,
            info.slurm_job_mincpu, info.slurm_job_minmem,
            info.slurm_job_mintempmem, info.slurm_job_corespersocket,
            info.slurm_job_threadspercore, info.slurm_job_qos,
        )
        found = jobDB.get_hash(hash_val) is not None
        return jsonify({"found": str(found).lower(), "hash": hash_val})

    @app.route("/api/job/epilogue/insert_fingerprint", methods=["POST"])
    def insert_fingerprint():
        try:
            query = request.args.get("jobID")
            if not query:
                return jsonify({"error": "jobID required"}), 400
            success = jobDB.insert_job_fingerprint(int(query))
            if success:
                return jsonify({"status": "inserted"})
            return jsonify({"status": "failed", "error": "No data or job not found"}), 400
        except Exception as e:
            return jsonify({"status": "error", "message": str(e)}), 500

    @app.route("/api/node_metrics", methods=["POST"])
    def update_node_metrics():
        try:
            data = request.get_json(force=True)
            updated = []
            now = datetime.utcnow()
            for node_id, m in data.get("nodes", {}).items():
                jobDB.session.execute("""
                    INSERT INTO node_metrics (
                        node_id, ts, cpu_idle, mem_free, mem_used,
                        gpu_util_pct, gpu_mem_used_mb, gpu_mem_total_mb,
                        gpu_power_watts, gpu_power_limit_watts,
                        gpu_temperature_c, gpu_fan_speed_pct,
                        cpu_power_watts, cpu_util_pct, mem_util_pct, updated_at
                    ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                """, (
                    node_id, now,
                    float(m.get("cpu_idle", 0.0)),
                    int(m.get("mem_free_mb", 0)),
                    int(m.get("mem_used_mb", 0)),
                    float(m.get("gpu_util_pct", 0.0)),
                    float(m.get("gpu_mem_used_mb", 0.0)),
                    float(m.get("gpu_mem_total_mb", settings.GPU_MEM_TOTAL_MB)),
                    float(m.get("gpu_power_watts", 0.0)),
                    float(m.get("gpu_power_limit_watts", settings.GPU_POWER_LIMIT_WATTS)),
                    float(m.get("gpu_temperature_c", 0.0)),
                    float(m.get("gpu_fan_speed_pct", 0.0)),
                    float(m.get("cpu_power_watts", 0.0)),
                    float(m.get("cpu_util_pct", 0.0)),
                    float(m.get("mem_util_pct", 0.0)),
                    now,
                ))
                updated.append(node_id)
            return jsonify({"status": "success", "updated_nodes": updated})
        except Exception as e:
            return jsonify({"status": "error", "message": str(e)}), 500

    # =====================================================================
    # SLURM history metrics
    # =====================================================================

    @app.route("/metrics/history")
    def metrics_history():
        lines = []
        try:
            start_time = (datetime.now() - timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%S")
            result = subprocess.run(
                ["sacct", "--starttime", start_time,
                 "--format=JobID,User,State,Elapsed,AllocCPUS,AllocTRES",
                 "--parsable2", "--noheader"],
                capture_output=True, text=True, timeout=10,
            )
            lines.append("# HELP deeplm_job_history_duration_seconds Historical job duration")
            lines.append("# TYPE deeplm_job_history_duration_seconds gauge")
            lines.append("# HELP deeplm_job_history_cpus Historical job CPU allocation")
            lines.append("# TYPE deeplm_job_history_cpus gauge")
            job_count = 0
            for line in result.stdout.strip().split("\n"):
                if not line:
                    continue
                parts = line.split("|")
                if len(parts) < 6 or "." in parts[0]:
                    continue
                job_id, user, state, elapsed, cpus, tres = parts[:6]
                total_seconds = _parse_elapsed(elapsed)
                gpu_count = _parse_gpu_count(tres)
                cpus_int = int(cpus) if cpus.isdigit() else 0
                lines.append(f'deeplm_job_history_duration_seconds{{job_id="{job_id}",user="{user}",state="{state}"}} {total_seconds}')
                lines.append(f'deeplm_job_history_cpus{{job_id="{job_id}",user="{user}",state="{state}",gpus="{gpu_count}"}} {cpus_int}')
                job_count += 1
            lines.append(f"# HELP deeplm_job_history_total Total historical jobs")
            lines.append(f"# TYPE deeplm_job_history_total gauge")
            lines.append(f"deeplm_job_history_total {job_count}")
        except Exception as e:
            lines.append(f"# Error querying sacct: {e}")
        return Response("\n".join(lines) + "\n", mimetype="text/plain")

    # =====================================================================
    # Checkpoint metrics
    # =====================================================================

    @app.route("/metrics/checkpoints")
    def checkpoint_metrics():
        base = Path(__file__).resolve().parent.parent
        ckpt_dir = base / "checkpoint_data"
        log_files = {
            "cv_sync": ckpt_dir / "cv_sync_timing.jsonl",
            "cv_async": ckpt_dir / "cv_async_timing.jsonl",
            "nlp_sync": ckpt_dir / "nlp_sync_timing.jsonl",
            "nlp_async": ckpt_dir / "nlp_async_timing.jsonl",
        }
        lines = _build_checkpoint_lines(log_files)
        return Response("\n".join(lines) + "\n", mimetype="text/plain")

    return app


# ── Helpers ──────────────────────────────────────────────────────────────

def _ensure_node_metrics_schema(jobDB):
    new_cols = [
        ("gpu_util_pct", "float"), ("gpu_mem_used_mb", "float"),
        ("gpu_mem_total_mb", "float"), ("gpu_power_watts", "float"),
        ("gpu_power_limit_watts", "float"), ("updated_at", "timestamp"),
        ("gpu_temperature_c", "float"), ("gpu_fan_speed_pct", "float"),
        ("cpu_power_watts", "float"), ("cpu_util_pct", "float"),
        ("mem_util_pct", "float"),
    ]
    for col, ctype in new_cols:
        try:
            jobDB.session.execute(f"ALTER TABLE node_metrics ADD {col} {ctype};")
        except Exception:
            pass


def _parse_elapsed(elapsed: str) -> int:
    try:
        days = 0
        if "-" in elapsed:
            d, elapsed = elapsed.split("-")
            days = int(d)
        parts = elapsed.split(":")
        if len(parts) == 3:
            h, m, s = map(int, parts)
        elif len(parts) == 2:
            h, m, s = 0, int(parts[0]), int(parts[1])
        else:
            return 0
        return days * 86400 + h * 3600 + m * 60 + s
    except Exception:
        return 0


def _parse_gpu_count(tres: str) -> int:
    if "gres/gpu=" in tres:
        try:
            part = [p for p in tres.split(",") if "gres/gpu" in p][0]
            return int(part.split("=")[1])
        except Exception:
            pass
    return 0


def _build_checkpoint_lines(log_files):
    lines = []
    metric_defs = [
        ("deeplm_ckpt_stall_ms", "gauge", "Checkpoint stall time ms per epoch"),
        ("deeplm_ckpt_size_mb", "gauge", "Checkpoint file size MB per epoch"),
        ("deeplm_ckpt_write_time_ms", "gauge", "Checkpoint write time ms per epoch"),
        ("deeplm_ckpt_barrier_wait_ms", "gauge", "Barrier wait time ms per epoch"),
        ("deeplm_ckpt_epoch_loss", "gauge", "Training loss per epoch"),
        ("deeplm_ckpt_epoch_accuracy", "gauge", "Training accuracy per epoch"),
        ("deeplm_ckpt_epoch_lr", "gauge", "Learning rate per epoch"),
        ("deeplm_ckpt_throughput", "gauge", "Throughput samples/sec per epoch"),
        ("deeplm_ckpt_compute_time_ms", "gauge", "Compute time ms per epoch"),
        ("deeplm_ckpt_overhead_pct", "gauge", "Checkpoint overhead percent"),
        ("deeplm_ckpt_avg_stall_ms", "gauge", "Average stall time across epochs"),
        ("deeplm_ckpt_total_overhead_ms", "gauge", "Total checkpoint overhead ms"),
    ]
    for name, mtype, help_text in metric_defs:
        lines.append(f"# HELP {name} {help_text}")
        lines.append(f"# TYPE {name} {mtype}")

    for label, path in log_files.items():
        if not path.exists():
            continue
        events = []
        try:
            with open(path) as f:
                for line in f:
                    line = line.strip()
                    if line:
                        try:
                            events.append(json.loads(line))
                        except Exception:
                            pass
        except Exception:
            continue

        strategy = "async" if "async" in label else "sync"
        workload = "cv" if "cv" in label else "nlp"
        all_stalls = []

        for e in events:
            evt = e.get("event", "")
            epoch = e.get("epoch", 0)
            lbl = f'strategy="{strategy}",workload="{workload}",label="{label}"'

            if evt == "barrier_end" and e.get("rank") == 0:
                ms = e.get("barrier_wait_s", 0) * 1000
                all_stalls.append(ms)
                lines.append(f'deeplm_ckpt_barrier_wait_ms{{{lbl},epoch="{epoch}"}} {ms:.2f}')
                lines.append(f'deeplm_ckpt_stall_ms{{{lbl},epoch="{epoch}"}} {ms:.2f}')
            elif evt == "snapshot_enqueued":
                ms = e.get("snapshot_stall_s", 0) * 1000
                all_stalls.append(ms)
                lines.append(f'deeplm_ckpt_stall_ms{{{lbl},epoch="{epoch}"}} {ms:.2f}')
            elif evt == "checkpoint_written" and e.get("rank", 0) == 0:
                size = e.get("size_mb", 0)
                wt = e.get("write_time_s", 0) * 1000
                lines.append(f'deeplm_ckpt_size_mb{{{lbl},epoch="{epoch}"}} {size:.2f}')
                if wt > 0:
                    lines.append(f'deeplm_ckpt_write_time_ms{{{lbl},epoch="{epoch}"}} {wt:.2f}')
            elif evt == "epoch_end" and e.get("rank", 0) == 0:
                for field, metric in [
                    ("loss", "deeplm_ckpt_epoch_loss"),
                    ("accuracy", "deeplm_ckpt_epoch_accuracy"),
                    ("lr", "deeplm_ckpt_epoch_lr"),
                    ("throughput_samples_per_s", "deeplm_ckpt_throughput"),
                ]:
                    val = e.get(field)
                    if val is not None:
                        lines.append(f'{metric}{{{lbl},epoch="{epoch}"}} {val}')
                compute = e.get("compute_time_s", 0) * 1000
                overhead = e.get("ckpt_overhead_s", 0) * 1000
                total_t = e.get("epoch_time_s", 0)
                if compute > 0:
                    lines.append(f'deeplm_ckpt_compute_time_ms{{{lbl},epoch="{epoch}"}} {compute:.2f}')
                if overhead > 0 and total_t > 0:
                    pct = (e.get("ckpt_overhead_s", 0) / total_t) * 100
                    lines.append(f'deeplm_ckpt_overhead_pct{{{lbl},epoch="{epoch}"}} {pct:.2f}')

        if all_stalls:
            avg = sum(all_stalls) / len(all_stalls)
            tot = sum(all_stalls)
            lbl = f'strategy="{strategy}",workload="{workload}",label="{label}"'
            lines.append(f"deeplm_ckpt_avg_stall_ms{{{lbl}}} {avg:.2f}")
            lines.append(f"deeplm_ckpt_total_overhead_ms{{{lbl}}} {tot:.2f}")

    return lines


# ── Entry point ──────────────────────────────────────────────────────────

app = create_app()

if __name__ == "__main__":
    app.run(host=settings.FLASK_HOST, port=settings.FLASK_PORT, debug=settings.FLASK_DEBUG)
