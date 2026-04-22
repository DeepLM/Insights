"""
Cassandra Database Viewer — lightweight web UI for browsing DeepLM tables.
All connection parameters are read from environment / config.settings.
"""

from flask import Flask, render_template_string, request
from cassandra.cluster import Cluster
from cassandra.auth import PlainTextAuthProvider
from datetime import datetime

from config import settings

app = Flask(__name__)

# ── Connection ───────────────────────────────────────────────────────────

def _connect():
    kwargs = {}
    if settings.CASSANDRA_USERNAME and settings.CASSANDRA_PASSWORD:
        kwargs["auth_provider"] = PlainTextAuthProvider(
            username=settings.CASSANDRA_USERNAME,
            password=settings.CASSANDRA_PASSWORD,
        )
    cluster = Cluster(
        contact_points=[settings.CASSANDRA_HOST],
        port=settings.CASSANDRA_PORT,
        **kwargs,
    )
    session = cluster.connect(settings.CASSANDRA_KEYSPACE)
    return session, cluster


_session, _cluster = _connect()


def get_session():
    return _session, _cluster


# ── Template ─────────────────────────────────────────────────────────────

HTML_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <title>DeepLM Cassandra Viewer</title>
    <style>
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, monospace;
            background: #0d1117; color: #c9d1d9; padding: 20px;
        }
        h1 { color: #58a6ff; margin-bottom: 10px; font-size: 24px; }
        .subtitle { color: #8b949e; margin-bottom: 25px; font-size: 14px; }
        .tabs { display: flex; gap: 8px; margin-bottom: 20px; flex-wrap: wrap; }
        .tab {
            padding: 8px 16px; background: #21262d; border: 1px solid #30363d;
            border-radius: 6px; color: #c9d1d9; cursor: pointer; font-size: 13px;
            text-decoration: none; transition: all 0.2s;
        }
        .tab:hover { background: #30363d; border-color: #58a6ff; }
        .tab.active { background: #1f6feb; border-color: #58a6ff; color: #fff; }
        .stats { display: flex; gap: 15px; margin-bottom: 20px; flex-wrap: wrap; }
        .stat-card {
            background: #161b22; border: 1px solid #30363d;
            border-radius: 8px; padding: 15px 20px; min-width: 150px;
        }
        .stat-card .label { color: #8b949e; font-size: 12px; text-transform: uppercase; }
        .stat-card .value { color: #58a6ff; font-size: 28px; font-weight: bold; margin-top: 4px; }
        table {
            width: 100%; border-collapse: collapse; background: #161b22;
            border: 1px solid #30363d; border-radius: 8px; overflow: hidden; font-size: 13px;
        }
        th {
            background: #21262d; color: #58a6ff; padding: 10px 12px; text-align: left;
            font-weight: 600; border-bottom: 2px solid #30363d; position: sticky; top: 0;
        }
        td {
            padding: 8px 12px; border-bottom: 1px solid #21262d;
            max-width: 250px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
        }
        tr:hover td { background: #1c2128; }
        .state-PENDING { color: #d29922; font-weight: bold; }
        .state-RUNNING { color: #3fb950; font-weight: bold; }
        .state-COMPLETED { color: #8b949e; }
        .state-CANCELLED { color: #f85149; }
        .number { color: #79c0ff; text-align: right; }
        .timestamp { color: #8b949e; font-size: 12px; }
        .query-box {
            width: 100%; background: #161b22; border: 1px solid #30363d;
            border-radius: 8px; padding: 15px; margin-bottom: 20px;
        }
        .query-box textarea {
            width: 100%; background: #0d1117; border: 1px solid #30363d;
            border-radius: 6px; color: #c9d1d9; font-family: monospace;
            font-size: 14px; padding: 10px; resize: vertical; min-height: 60px;
        }
        .query-box button {
            margin-top: 10px; padding: 8px 20px; background: #238636;
            border: 1px solid #2ea043; border-radius: 6px; color: #fff;
            cursor: pointer; font-size: 14px;
        }
        .query-box button:hover { background: #2ea043; }
        .refresh-btn {
            padding: 6px 14px; background: #21262d; border: 1px solid #30363d;
            border-radius: 6px; color: #c9d1d9; cursor: pointer; font-size: 12px; float: right;
        }
        .table-container { overflow-x: auto; max-height: 70vh; overflow-y: auto; }
        .section-title {
            color: #c9d1d9; font-size: 16px; margin: 15px 0 10px 0;
            display: flex; justify-content: space-between; align-items: center;
        }
        .row-count { color: #8b949e; font-size: 13px; font-weight: normal; }
        .error { color: #f85149; background: #21262d; padding: 15px; border-radius: 8px; border: 1px solid #f85149; }
    </style>
</head>
<body>
    <h1>DeepLM Cassandra Viewer</h1>
    <p class="subtitle">Keyspace: {{ keyspace }} | Host: {{ host }}:{{ port }} | {{ now }}</p>
    <div class="tabs">
        <a class="tab {{ 'active' if table == 'overview' }}" href="/">Overview</a>
        {% for t in tables %}
        <a class="tab {{ 'active' if table == t }}" href="/table/{{ t }}">{{ t }}</a>
        {% endfor %}
        <a class="tab {{ 'active' if table == 'query' }}" href="/query">Custom Query</a>
    </div>
    {{ content | safe }}
</body>
</html>
"""


def _get_tables():
    session, _ = get_session()
    return sorted(session.cluster.metadata.keyspaces[settings.CASSANDRA_KEYSPACE].tables.keys())


def _get_nodes():
    """Dynamically discover nodes from node_metrics table."""
    session, _ = get_session()
    try:
        rows = session.execute("SELECT DISTINCT node_id FROM node_metrics")
        return sorted(r.node_id for r in rows)
    except Exception:
        return settings.COMPUTE_NODES or []


def format_val(v):
    if v is None:
        return '<span style="color:#484f58">null</span>'
    if isinstance(v, float):
        return f'<span class="number">{v:.2f}</span>'
    if isinstance(v, int):
        return f'<span class="number">{v}</span>'
    if isinstance(v, datetime):
        return f'<span class="timestamp">{v.strftime("%Y-%m-%d %H:%M:%S")}</span>'
    s = str(v)
    if s in ("PENDING", "RUNNING", "COMPLETED", "CANCELLED"):
        return f'<span class="state-{s}">{s}</span>'
    return s


def render_rows(rows, columns):
    if not rows:
        return '<p style="color:#8b949e;padding:20px;">No data found.</p>'
    html = '<div class="table-container"><table><tr>'
    for c in columns:
        html += f"<th>{c}</th>"
    html += "</tr>"
    for row in rows:
        html += "<tr>"
        for c in columns:
            html += f"<td>{format_val(getattr(row, c, None))}</td>"
        html += "</tr>"
    html += "</table></div>"
    return html


def _render(content, table):
    return render_template_string(
        HTML_TEMPLATE, content=content, table=table, tables=_get_tables(),
        keyspace=settings.CASSANDRA_KEYSPACE, host=settings.CASSANDRA_HOST,
        port=settings.CASSANDRA_PORT, now=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    )


@app.route("/")
def overview():
    session, _ = get_session()
    try:
        all_tables = _get_tables()
        tables_info = []
        for t in all_tables:
            try:
                row = session.execute(f"SELECT * FROM {t} LIMIT 1").one()
                tables_info.append((t, "has data" if row else "empty"))
            except Exception:
                tables_info.append((t, "error"))

        content = '<div class="section-title">All Tables</div>'
        content += '<div class="table-container"><table><tr><th>Table</th><th>Status</th><th>Action</th></tr>'
        for t, status in tables_info:
            color = "#3fb950" if status == "has data" else "#8b949e"
            content += f'<tr><td><a href="/table/{t}" style="color:#58a6ff">{t}</a></td>'
            content += f'<td style="color:{color}">{status}</td>'
            content += f'<td><a href="/table/{t}" class="tab" style="font-size:11px;padding:4px 10px">Browse</a></td></tr>'
        content += "</table></div>"
        return _render(content, "overview")
    except Exception as e:
        return f'<div class="error">Error: {e}</div>', 500


@app.route("/table/<table_name>")
def browse_table(table_name):
    session, _ = get_session()
    limit = request.args.get("limit", 100, type=int)
    try:
        meta = session.cluster.metadata.keyspaces[settings.CASSANDRA_KEYSPACE].tables.get(table_name)
        if not meta:
            return _render(f'<div class="error">Table "{table_name}" not found.</div>', table_name)

        columns = [c.name for c in meta.columns.values()]
        query = f"SELECT * FROM {table_name} LIMIT {limit}"

        if table_name == "job_metrics":
            job_id = request.args.get("job_id", None, type=int)
            if job_id:
                query = f"SELECT * FROM {table_name} WHERE slurm_job_id = {job_id} ORDER BY ts DESC LIMIT {limit}"
        elif table_name == "node_metrics":
            nodes = _get_nodes()
            node = request.args.get("node", nodes[0] if nodes else "")
            if node:
                query = f"SELECT * FROM {table_name} WHERE node_id = '{node}' ORDER BY ts DESC LIMIT {limit}"

        rows = list(session.execute(query))

        # Build filters
        filters = ""
        if table_name == "job_metrics":
            filters = f'''<div style="margin-bottom:10px"><form style="display:inline">
                <label style="color:#8b949e">Filter by Job ID: </label>
                <input name="job_id" type="number" value="{request.args.get("job_id", "")}" placeholder="e.g. 162"
                    style="background:#0d1117;border:1px solid #30363d;color:#c9d1d9;padding:5px 10px;border-radius:4px;width:100px">
                <button type="submit" style="padding:5px 12px;background:#238636;border:1px solid #2ea043;border-radius:4px;color:#fff;cursor:pointer">Filter</button>
                <a href="/table/job_metrics" style="color:#8b949e;margin-left:10px;font-size:12px">Clear</a>
            </form></div>'''
        elif table_name == "node_metrics":
            nodes = _get_nodes()
            current = request.args.get("node", nodes[0] if nodes else "")
            filters = '<div style="margin-bottom:10px">'
            for n in nodes:
                active = "background:#1f6feb;" if n == current else ""
                filters += f'<a href="/table/node_metrics?node={n}" class="tab" style="font-size:12px;padding:4px 10px;{active}">{n}</a> '
            filters += "</div>"

        content = filters
        content += f'<div class="section-title">{table_name} <span class="row-count">({len(rows)} rows, limit={limit})</span>'
        content += f'<a href="/table/{table_name}?limit={limit}" class="refresh-btn">Refresh</a></div>'
        content += render_rows(rows, columns)
        return _render(content, table_name)
    except Exception as e:
        return f'<div class="error">Error: {e}</div>', 500


@app.route("/query", methods=["GET", "POST"])
def custom_query():
    result = ""
    query_text = request.form.get("query", "SELECT * FROM jobs_info_by_jobid LIMIT 20;")
    if request.method == "POST" and query_text.strip():
        session, _ = get_session()
        try:
            rows = list(session.execute(query_text.strip().rstrip(";")))
            if rows:
                columns = rows[0]._fields
                result = f'<div class="section-title">Results <span class="row-count">({len(rows)} rows)</span></div>'
                result += render_rows(rows, columns)
            else:
                result = '<p style="color:#3fb950;padding:10px;">Query executed. No rows returned.</p>'
        except Exception as e:
            result = f'<div class="error">Error: {e}</div>'

    content = f'''
    <div class="query-box">
        <form method="POST">
            <textarea name="query" rows="3">{query_text}</textarea>
            <button type="submit">Run Query</button>
        </form>
    </div>
    {result}
    <div style="margin-top:15px;color:#8b949e;font-size:12px">
        <b>Example queries:</b><br>
        SELECT * FROM jobs_info_by_jobid LIMIT 20<br>
        SELECT * FROM job_metrics WHERE slurm_job_id = 162 ORDER BY ts DESC LIMIT 50<br>
        SELECT slurm_job_id, count(*) FROM job_metrics GROUP BY slurm_job_id<br>
    </div>'''
    return _render(content, "query")


if __name__ == "__main__":
    print(f"Starting Cassandra Viewer on http://0.0.0.0:{settings.VIEWER_PORT}")
    app.run(host="0.0.0.0", port=settings.VIEWER_PORT, debug=False)
