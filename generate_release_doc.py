"""
Generate the DeepLM Dashboards Open-Source Release Document (PDF).
"""

from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.colors import HexColor
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    PageBreak, HRFlowable,
)
from reportlab.lib.enums import TA_LEFT, TA_CENTER
from datetime import datetime

OUTPUT = "DeepLM_Dashboards_OpenSource_Release.pdf"

# ── Styles ───────────────────────────────────────────────────────────────

styles = getSampleStyleSheet()

title_style = ParagraphStyle(
    "DocTitle", parent=styles["Title"],
    fontSize=26, leading=32,
    textColor=HexColor("#1a1a2e"),
    spaceAfter=6,
)

subtitle_style = ParagraphStyle(
    "DocSubtitle", parent=styles["Normal"],
    fontSize=14, leading=18,
    textColor=HexColor("#555555"),
    spaceAfter=30,
    alignment=TA_CENTER,
)

heading1 = ParagraphStyle(
    "H1", parent=styles["Heading1"],
    fontSize=18, leading=22,
    textColor=HexColor("#0d47a1"),
    spaceBefore=20, spaceAfter=10,
)

heading2 = ParagraphStyle(
    "H2", parent=styles["Heading2"],
    fontSize=14, leading=18,
    textColor=HexColor("#1565c0"),
    spaceBefore=14, spaceAfter=6,
)

body = ParagraphStyle(
    "Body", parent=styles["Normal"],
    fontSize=10.5, leading=15,
    spaceAfter=8,
)

code_style = ParagraphStyle(
    "Code", parent=styles["Code"],
    fontSize=9, leading=12,
    backColor=HexColor("#f5f5f5"),
    borderColor=HexColor("#dddddd"),
    borderWidth=0.5,
    borderPadding=6,
    spaceAfter=10,
    fontName="Courier",
)

bullet = ParagraphStyle(
    "Bullet", parent=body,
    leftIndent=20, bulletIndent=10,
    spaceAfter=4,
)

TABLE_STYLE = TableStyle([
    ("BACKGROUND",    (0, 0), (-1, 0), HexColor("#0d47a1")),
    ("TEXTCOLOR",     (0, 0), (-1, 0), HexColor("#ffffff")),
    ("FONTNAME",      (0, 0), (-1, 0), "Helvetica-Bold"),
    ("FONTSIZE",      (0, 0), (-1, 0), 10),
    ("FONTSIZE",      (0, 1), (-1, -1), 9.5),
    ("ALIGN",         (0, 0), (-1, -1), "LEFT"),
    ("VALIGN",        (0, 0), (-1, -1), "TOP"),
    ("BOTTOMPADDING", (0, 0), (-1, 0), 8),
    ("TOPPADDING",    (0, 1), (-1, -1), 5),
    ("BOTTOMPADDING", (0, 1), (-1, -1), 5),
    ("LEFTPADDING",   (0, 0), (-1, -1), 8),
    ("RIGHTPADDING",  (0, 0), (-1, -1), 8),
    ("GRID",          (0, 0), (-1, -1), 0.5, HexColor("#cccccc")),
    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [HexColor("#ffffff"), HexColor("#f8f9fa")]),
])


def build_pdf():
    doc = SimpleDocTemplate(
        OUTPUT, pagesize=letter,
        leftMargin=0.75 * inch, rightMargin=0.75 * inch,
        topMargin=0.75 * inch, bottomMargin=0.75 * inch,
    )
    story = []
    W = doc.width

    # ── Title Page ───────────────────────────────────────────────────
    story.append(Spacer(1, 1.5 * inch))
    story.append(Paragraph("Cluster Management Dashboards", title_style))
    story.append(Paragraph("DeepLM", title_style))
    story.append(Spacer(1, 0.3 * inch))
    story.append(HRFlowable(width="60%", thickness=2, color=HexColor("#0d47a1")))
    story.append(Spacer(1, 0.3 * inch))
    story.append(Paragraph("Open-Source Release Document", subtitle_style))
    story.append(Paragraph(f"Version 0.1.0 &bull; {datetime.now().strftime('%B %d, %Y')}", subtitle_style))
    story.append(Spacer(1, 0.5 * inch))
    story.append(Paragraph(
        "Real-time monitoring dashboards for HPC/SLURM GPU clusters. "
        "Provides Grafana dashboards, a Prometheus metrics exporter, "
        "Cassandra-backed data viewer, and optional NVIDIA BCM integration "
        "for tracking job performance, power consumption, and GPU utilization.",
        ParagraphStyle("CenterBody", parent=body, alignment=TA_CENTER, fontSize=11, leading=16),
    ))
    story.append(Spacer(1, 0.4 * inch))
    story.append(Paragraph(
        "Repository: <b>github.com/deeplm/cluster-management-dashboards-deeplm</b>",
        ParagraphStyle("CenterBody2", parent=body, alignment=TA_CENTER, fontSize=11,
                       textColor=HexColor("#0d47a1")),
    ))
    story.append(PageBreak())

    # ── Table of Contents ────────────────────────────────────────────
    story.append(Paragraph("Table of Contents", heading1))
    toc_items = [
        "1. Project Overview",
        "2. Architecture",
        "3. Components",
        "4. Changes Made for Open-Source Release",
        "5. Security Audit",
        "6. Configuration Reference",
        "7. Deployment Options",
        "8. Grafana Dashboards",
        "9. File Inventory",
    ]
    for item in toc_items:
        story.append(Paragraph(item, ParagraphStyle("TOC", parent=body, leftIndent=20, spaceAfter=4)))
    story.append(PageBreak())

    # ── 1. Project Overview ──────────────────────────────────────────
    story.append(Paragraph("1. Project Overview", heading1))
    story.append(Paragraph(
        "DeepLM Dashboards is a complete monitoring stack for HPC clusters running SLURM. "
        "It bridges the gap between SLURM job scheduling and real-time observability by "
        "collecting per-job and per-node metrics, storing them in Apache Cassandra, "
        "exposing them via a Prometheus-compatible /metrics endpoint, and visualizing "
        "them in pre-built Grafana dashboards.",
        body,
    ))
    story.append(Paragraph(
        "The system was originally developed as part of the DeepLM project for managing "
        "GPU-accelerated deep learning workloads on multi-node clusters with NVIDIA GPUs. "
        "This open-source release makes the monitoring components available as a standalone "
        "package that any SLURM cluster operator can deploy.",
        body,
    ))
    story.append(Paragraph("Key capabilities:", body))
    for item in [
        "Per-job CPU, GPU, memory, and power utilization tracking",
        "Per-node system metrics (CPU cores, GPU temperature, fan speed, power)",
        "SLURM job history analysis (duration, completion rates, resource usage)",
        "Checkpoint strategy comparison (sync vs async overhead analysis)",
        "Optional NVIDIA BCM integration for real hardware power metrics",
        "TDP-based power estimation fallback when BCM is unavailable",
        "Cassandra web viewer for ad-hoc database queries",
        "Docker Compose deployment for easy setup",
    ]:
        story.append(Paragraph(f"\u2022 {item}", bullet))

    # ── 2. Architecture ──────────────────────────────────────────────
    story.append(Paragraph("2. Architecture", heading1))
    story.append(Paragraph(
        "The data flow follows a pipeline architecture:",
        body,
    ))
    arch_data = [
        ["Stage", "Component", "Description"],
        ["Collection", "SLURM Hooks\n(prologue.sh / epilogue.sh)", "Capture job start/end events and static job metadata"],
        ["Collection", "Collectors\n(Python scripts)", "Poll CPU/GPU utilization per job via ps, nvidia-smi, and SLURM commands"],
        ["Ingestion", "Flask REST API\n(POST /api/*)", "Receive metrics from collectors and write to Cassandra"],
        ["Storage", "Apache Cassandra", "Time-series storage for job_metrics, node_metrics, job_fingerprints"],
        ["Export", "Flask /metrics\n(Prometheus format)", "Read from Cassandra + squeue, format as Prometheus exposition text"],
        ["Scraping", "Prometheus", "Scrapes /metrics every 15s, stores time-series"],
        ["Visualization", "Grafana\n(5 dashboards)", "Queries Prometheus, renders real-time dashboards"],
    ]
    t = Table(arch_data, colWidths=[W * 0.15, W * 0.25, W * 0.60])
    t.setStyle(TABLE_STYLE)
    story.append(t)

    # ── 3. Components ────────────────────────────────────────────────
    story.append(Paragraph("3. Components", heading1))

    story.append(Paragraph("3.1 Metrics Exporter", heading2))
    story.append(Paragraph(
        "The core Flask application that serves both the Prometheus /metrics endpoint "
        "and the REST API for metric ingestion. Decomposed from the original 963-line "
        "monolith into four focused modules:",
        body,
    ))
    comp_data = [
        ["Module", "Purpose"],
        ["metrics_exporter/app.py", "Flask app factory, route definitions, entry point"],
        ["metrics_exporter/prometheus_builder.py", "Builds Prometheus text from SLURM + Cassandra + BCM data"],
        ["metrics_exporter/bcm_client.py", "Optional BCM REST API client (disabled by default)"],
        ["metrics_exporter/power_estimator.py", "TDP-based power estimation fallback"],
    ]
    t = Table(comp_data, colWidths=[W * 0.42, W * 0.58])
    t.setStyle(TABLE_STYLE)
    story.append(t)

    story.append(Paragraph("3.2 Database Layer", heading2))
    story.append(Paragraph(
        "Cassandra ORM (database/models.py) providing JobModel with methods for "
        "inserting/querying jobs, metrics, and fingerprints. Connection parameters "
        "are fully configurable via environment variables. Schema defined in "
        "database/schemas/init.cql with 8 tables.",
        body,
    ))

    story.append(Paragraph("3.3 Cassandra Viewer", heading2))
    story.append(Paragraph(
        "Lightweight Flask web UI for browsing Cassandra tables. Features include "
        "table overview, per-table browsing with filters, and a custom CQL query "
        "interface. Dark theme with GitHub-inspired styling. Node list is "
        "auto-discovered from the database rather than hardcoded.",
        body,
    ))

    story.append(Paragraph("3.4 Grafana Dashboards", heading2))
    story.append(Paragraph(
        "Five pre-built Grafana dashboards (JSON format) with auto-provisioning. "
        "All datasource UIDs replaced with template variables for portability.",
        body,
    ))

    # ── 4. Changes Made ─────────────────────────────────────────────
    story.append(PageBreak())
    story.append(Paragraph("4. Changes Made for Open-Source Release", heading1))
    story.append(Paragraph(
        "The following table summarizes all changes made to prepare the codebase "
        "for public release:",
        body,
    ))

    changes_data = [
        ["Category", "Original (Internal)", "Open-Source Version"],
        [
            "BCM Credentials",
            "Hardcoded Base64 auth header\nembedded in source\n(credential redacted in this release)",
            "Removed entirely. Auth computed at\nruntime from DEEPLM_BCM_USERNAME\nand DEEPLM_BCM_PASSWORD env vars",
        ],
        [
            "Internal IPs",
            "Internal RFC1918 addresses for\ndatabase, BCM head node, and\nbuffer config (redacted here)",
            "All replaced with config.settings.*\nenv vars with localhost defaults",
        ],
        [
            "Node Names",
            "Hardcoded node01-node05 in\n15+ files across the codebase",
            "Configurable via\nDEEPLM_COMPUTE_NODES env var",
        ],
        [
            "Grafana Datasource\nUIDs",
            "106 occurrences of hardcoded\nUID P83741B0B021C6F61\nacross 5 dashboard JSONs",
            "Replaced with ${DS_DEEPLM_PROMETHEUS}\nvariable + __inputs block for\nauto-resolution on import",
        ],
        [
            "Monolith app.py",
            "963-line single file mixing\nmetrics, API, BCM, SLURM,\ncheckpoint logic",
            "Decomposed into 4 modules:\nprometheus_builder, bcm_client,\npower_estimator, app (routes)",
        ],
        [
            "BCM Integration",
            "Always-on, fails silently\nif BCM unavailable",
            "Opt-in via DEEPLM_BCM_ENABLED.\nFalls back to TDP estimation\nwhen disabled (default)",
        ],
        [
            "Hardware Constants",
            "Hardcoded RTX A4000 TDP (140W),\n16 CPU cores, 23000 MB RAM",
            "Configurable via DEEPLM_GPU_POWER_LIMIT,\nDEEPLM_CPU_CORES, DEEPLM_MEM_MB",
        ],
        [
            "Cassandra Viewer\nNode List",
            "Hardcoded buttons:\nnode01, node02, node03",
            "Auto-discovered from node_metrics\ntable via SELECT DISTINCT node_id",
        ],
        [
            "Docker Support",
            "None",
            "docker-compose.yml with 4 services,\n2 Dockerfiles, Prometheus + Grafana\npre-configured",
        ],
        [
            "Documentation",
            "Internal READMEs with\nhardcoded paths",
            "Comprehensive README.md,\n.env.example, architecture docs,\nSLURM integration guide",
        ],
        [
            "Grafana Admin\nPassword",
            "Hardcoded admin/admin\nin setup script",
            "Configurable via\nGF_SECURITY_ADMIN_PASSWORD\nenv var (default: changeme)",
        ],
    ]

    t = Table(changes_data, colWidths=[W * 0.20, W * 0.38, W * 0.42])
    t.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1, 0), HexColor("#c62828")),
        ("TEXTCOLOR",     (0, 0), (-1, 0), HexColor("#ffffff")),
        ("FONTNAME",      (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE",      (0, 0), (-1, 0), 9.5),
        ("FONTSIZE",      (0, 1), (-1, -1), 8.5),
        ("FONTNAME",      (0, 1), (-1, -1), "Helvetica"),
        ("ALIGN",         (0, 0), (-1, -1), "LEFT"),
        ("VALIGN",        (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING",    (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING",   (0, 0), (-1, -1), 6),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 6),
        ("GRID",          (0, 0), (-1, -1), 0.5, HexColor("#cccccc")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [HexColor("#ffffff"), HexColor("#fff3f3")]),
    ]))
    story.append(t)

    # ── 5. Security Audit ────────────────────────────────────────────
    story.append(Paragraph("5. Security Audit", heading1))
    story.append(Paragraph(
        "A comprehensive security scan was performed on the final package. "
        "The following checks all passed:",
        body,
    ))
    audit_data = [
        ["Check", "Pattern Searched", "Result"],
        ["Credentials", "Internal credential strings (redacted)", "CLEAN - 0 matches"],
        ["Internal IPs", "Internal RFC1918 ranges (redacted)", "CLEAN - 0 matches"],
        ["Hardcoded UIDs", "P83741B0B021C6F61", "CLEAN - 0 matches"],
        ["Hardcoded Nodes", "node01-node05 in .py/.sh/.yml", "CLEAN - 0 matches"],
        ["Python Imports", "All modules import successfully", "PASS"],
    ]
    t = Table(audit_data, colWidths=[W * 0.20, W * 0.45, W * 0.35])
    t.setStyle(TABLE_STYLE)
    story.append(t)

    # ── 6. Configuration Reference ───────────────────────────────────
    story.append(Paragraph("6. Configuration Reference", heading1))
    story.append(Paragraph(
        "All configuration is via environment variables. No config files need editing. "
        "A documented .env.example template is provided.",
        body,
    ))

    config_data = [
        ["Variable", "Default", "Description"],
        ["DEEPLM_CASSANDRA_HOST", "localhost", "Cassandra contact point"],
        ["DEEPLM_CASSANDRA_PORT", "9042", "Cassandra CQL port"],
        ["DEEPLM_CASSANDRA_KEYSPACE", "cassandradb", "Cassandra keyspace name"],
        ["DEEPLM_FLASK_HOST", "0.0.0.0", "Flask bind address"],
        ["DEEPLM_FLASK_PORT", "5000", "Flask API port"],
        ["DEEPLM_COMPUTE_NODES", "(empty)", "Comma-separated node names"],
        ["DEEPLM_BCM_ENABLED", "false", "Enable BCM power metrics"],
        ["DEEPLM_BCM_HOST", "(empty)", "BCM REST API URL"],
        ["DEEPLM_BCM_USERNAME", "(empty)", "BCM API username"],
        ["DEEPLM_BCM_PASSWORD", "(empty)", "BCM API password"],
        ["DEEPLM_GPU_POWER_LIMIT", "300", "GPU TDP watts (estimation)"],
        ["DEEPLM_CPU_CORES", "16", "CPU cores per node"],
        ["DEEPLM_MEM_MB", "23000", "RAM per node (MB)"],
        ["DEEPLM_VIEWER_PORT", "5002", "Cassandra viewer port"],
        ["DEEPLM_METRICS_CACHE_TTL", "10", "Metrics cache seconds"],
        ["GF_SECURITY_ADMIN_PASSWORD", "changeme", "Grafana admin password"],
    ]
    t = Table(config_data, colWidths=[W * 0.38, W * 0.17, W * 0.45])
    t.setStyle(TABLE_STYLE)
    story.append(t)

    # ── 7. Deployment Options ────────────────────────────────────────
    story.append(PageBreak())
    story.append(Paragraph("7. Deployment Options", heading1))

    story.append(Paragraph("7.1 Docker Compose (Recommended)", heading2))
    story.append(Paragraph(
        "The easiest deployment method. Starts all 4 services (metrics API, "
        "Cassandra viewer, Prometheus, Grafana) with a single command:",
        body,
    ))
    story.append(Paragraph(
        "cp .env.example .env<br/>"
        "# Edit .env with your settings<br/>"
        "docker compose up -d",
        code_style,
    ))

    story.append(Paragraph("7.2 Bare Metal", heading2))
    story.append(Paragraph(
        "For direct installation on the cluster head node (required for SLURM access):",
        body,
    ))
    story.append(Paragraph(
        "pip install .<br/>"
        "python -m metrics_exporter.app    # Metrics API<br/>"
        "python -m cassandra_viewer.app    # Viewer (optional)",
        code_style,
    ))

    story.append(Paragraph("7.3 SLURM Hooks Installation", heading2))
    story.append(Paragraph(
        "Copy prologue.sh and epilogue.sh to /etc/slurm/ on each compute node "
        "and set DEEPLM_API_URL to point to your metrics API host.",
        body,
    ))

    # ── 8. Grafana Dashboards ────────────────────────────────────────
    story.append(Paragraph("8. Grafana Dashboards", heading1))

    dash_data = [
        ["Dashboard", "Panels", "Refresh", "Key Metrics"],
        [
            "Job Insights",
            "12 panels",
            "15s",
            "Per-job CPU/GPU util, memory, priority,\npower consumption, job inventory table",
        ],
        [
            "System Overview",
            "10 panels",
            "15s",
            "Cluster power, per-node GPU temp/util/fan,\nCPU/memory usage, power budget stacking",
        ],
        [
            "Live Jobs",
            "8 panels",
            "5s",
            "Real-time CPU/GPU/power per active job,\nrunning/pending counters, active jobs table",
        ],
        [
            "Historical Jobs",
            "7 panels",
            "60s",
            "Job duration trends, completion rates,\nCPU hours by user, success rate stats",
        ],
        [
            "Checkpoint\nAnalysis",
            "11 panels",
            "30s",
            "Sync vs async stall time, write speed,\ntraining loss/accuracy, overhead percentage",
        ],
    ]
    t = Table(dash_data, colWidths=[W * 0.17, W * 0.12, W * 0.10, W * 0.61])
    t.setStyle(TABLE_STYLE)
    story.append(t)

    # ── 9. File Inventory ────────────────────────────────────────────
    story.append(Paragraph("9. File Inventory", heading1))
    story.append(Paragraph("Complete file listing of the open-source package (35 files):", body))

    files_data = [
        ["Path", "Purpose"],
        ["config/settings.py", "Central configuration (all env vars)"],
        ["metrics_exporter/app.py", "Main Flask application"],
        ["metrics_exporter/prometheus_builder.py", "Prometheus metrics builder"],
        ["metrics_exporter/bcm_client.py", "Optional BCM REST client"],
        ["metrics_exporter/power_estimator.py", "TDP power estimation fallback"],
        ["database/models.py", "Cassandra JobModel ORM"],
        ["database/utils.py", "SLURM parsing utilities"],
        ["database/schemas/init.cql", "Cassandra schema (8 tables)"],
        ["cassandra_viewer/app.py", "Database web viewer"],
        ["grafana/dashboards/ (5 files)", "Grafana dashboard JSONs"],
        ["grafana/provisioning/", "Auto-provisioning configs"],
        ["grafana/grafana.ini", "Minimal Grafana config"],
        ["prometheus/prometheus.yml", "Scrape configuration"],
        ["slurm_hooks/prologue.sh", "SLURM prologue hook"],
        ["slurm_hooks/epilogue.sh", "SLURM epilogue hook"],
        ["docker-compose.yml", "Full stack deployment"],
        ["Dockerfile.metrics", "Metrics API container"],
        ["Dockerfile.viewer", "Viewer container"],
        [".env.example", "Configuration template"],
        ["pyproject.toml", "Python package metadata"],
        ["README.md", "Documentation"],
        ["LICENSE", "Apache License 2.0"],
    ]
    t = Table(files_data, colWidths=[W * 0.45, W * 0.55])
    t.setStyle(TABLE_STYLE)
    story.append(t)

    story.append(Spacer(1, 0.5 * inch))
    story.append(HRFlowable(width="100%", thickness=1, color=HexColor("#cccccc")))
    story.append(Spacer(1, 0.2 * inch))
    story.append(Paragraph(
        f"Generated on {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | "
        "DeepLM Team | Apache License 2.0",
        ParagraphStyle("Footer", parent=body, alignment=TA_CENTER,
                       fontSize=9, textColor=HexColor("#888888")),
    ))

    doc.build(story)
    print(f"PDF generated: {OUTPUT}")


if __name__ == "__main__":
    build_pdf()
