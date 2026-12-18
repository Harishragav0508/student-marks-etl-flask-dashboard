import csv
import io
import json
import os
import subprocess
import threading
from pathlib import Path
from flask import Flask, Response, redirect, render_template_string, request, url_for

app = Flask(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent
RESULT_CSV = BASE_DIR / "include" / "students_web.csv"
STUDENTS_CSV = BASE_DIR / "include" / "students.csv"
PASS_MARK = 35.0

HTML_PAGE = """
<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8" />
  <title>Student Marks ETL & Analytics Dashboard</title>
  <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
  <style>
    body {
      font-family: Arial, sans-serif;
      margin: 32px;
      background: #0f172a;
      color: #f8fafc;
    }
    .top-bar {
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 12px;
      margin-bottom: 20px;
    }
    h1 { color: #38bdf8; margin: 0; font-size: 26px; }
    .actions { display: flex; gap: 10px; flex-wrap: wrap; }
    .btn-link {
      background: #1e293b;
      color: #e2e8f0;
      border: 1px solid #475569;
      border-radius: 6px;
      padding: 8px 14px;
      text-decoration: none;
      font-size: 13px;
      font-weight: bold;
    }
    .btn-link:hover { border-color: #38bdf8; color: #38bdf8; }
    .cards {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(175px, 1fr));
      gap: 14px;
      margin-bottom: 20px;
    }
    .card, .box {
      background: #1e293b;
      border: 1px solid #334155;
      border-radius: 10px;
      padding: 16px 18px;
      box-sizing: border-box;
    }
    .card-label { font-size: 12px; color: #94a3b8; }
    .card-value { font-size: 22px; font-weight: bold; margin-top: 6px; }
    .pass-text { color: #4ade80; }
    .fail-text { color: #f87171; }
    .grid-2 {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(320px, 1fr));
      gap: 16px;
      margin-bottom: 20px;
    }
    .box-title {
      font-size: 15px;
      font-weight: bold;
      color: #38bdf8;
      margin-bottom: 12px;
    }
    .etl-steps {
      display: flex;
      gap: 10px;
      flex-wrap: wrap;
      font-size: 13px;
    }
    .step {
      background: #0f172a;
      border: 1px solid #334155;
      border-radius: 8px;
      padding: 10px 12px;
      flex: 1;
      min-width: 120px;
    }
    .form-row {
      display: flex;
      gap: 10px;
      flex-wrap: wrap;
      align-items: center;
    }
    input[type="text"],
    input[type="number"],
    input[type="file"],
    select {
      background: #0f172a;
      color: #f8fafc;
      border: 1px solid #475569;
      border-radius: 6px;
      padding: 8px 12px;
      font-size: 14px;
    }
    input[type="text"] { width: 190px; }
    input[type="number"] { width: 115px; }
    button {
      background: #0284c7;
      color: white;
      border: none;
      border-radius: 6px;
      padding: 9px 16px;
      font-size: 14px;
      font-weight: bold;
      cursor: pointer;
    }
    button:hover { background: #0369a1; }
    .msg { margin-top: 10px; font-size: 13px; color: #4ade80; }
    .err { margin-top: 10px; font-size: 13px; color: #f87171; }
    .table-tools {
      display: flex;
      justify-content: space-between;
      gap: 12px;
      flex-wrap: wrap;
      margin-bottom: 12px;
    }
    table {
      border-collapse: collapse;
      width: 100%;
      background: #1e293b;
      border-radius: 8px;
      overflow: hidden;
    }
    th, td {
      border: 1px solid #334155;
      padding: 10px 12px;
      text-align: left;
      font-size: 14px;
    }
    th { background: #0284c7; color: white; }
    .badge {
      padding: 3px 8px;
      border-radius: 999px;
      font-size: 12px;
      font-weight: bold;
    }
    .badge.pass { background: #16a34a; color: white; }
    .badge.fail { background: #dc2626; color: white; }
  </style>
</head>
<body>
  <div class="top-bar">
    <h1>Student Marks ETL & Analytics Dashboard</h1>
    <div class="actions">
      <a class="btn-link" href="{{ url_for('export_csv') }}">Download CSV</a>
    </div>
  </div>

  <div class="cards">
    <div class="card">
      <div class="card-label">Total Students</div>
      <div class="card-value">{{ stats.total }}</div>
    </div>
    <div class="card">
      <div class="card-label">Class Average</div>
      <div class="card-value">{{ stats.class_avg }}</div>
    </div>
    <div class="card">
      <div class="card-label">Pass %</div>
      <div class="card-value pass-text">{{ stats.pass_pct }}% ({{ stats.pass_count }}/{{ stats.total }})</div>
    </div>
    <div class="card">
      <div class="card-label">Fail %</div>
      <div class="card-value fail-text">{{ stats.fail_pct }}% ({{ stats.fail_count }}/{{ stats.total }})</div>
    </div>
    <div class="card">
      <div class="card-label">Top Scorer</div>
      <div class="card-value">{{ stats.top_scorer }}</div>
    </div>
  </div>

  <div class="grid-2">
    <div class="box">
      <div class="box-title">Subject-wise Average</div>
      <canvas id="subjectChart" height="150"></canvas>
    </div>
    <div class="box">
      <div class="box-title">Pass vs Fail Distribution</div>
      <canvas id="statusChart" height="150"></canvas>
    </div>
  </div>

  <div class="box" style="margin-bottom: 20px;">
    <div class="box-title">ETL Pipeline Status</div>
    <div class="etl-steps">
      <div class="step"><strong>1. Extract</strong><br/>CSV / Form Input</div>
      <div class="step"><strong>2. Transform</strong><br/>Avg & Pass/Fail (35+)</div>
      <div class="step"><strong>3. Load</strong><br/>students_web.csv</div>
    </div>
  </div>

  <div class="grid-2">
    <div class="box">
      <div class="box-title">Add Student</div>
      <form class="form-row" method="POST" action="{{ url_for('add_student') }}">
        <input type="text" name="name" placeholder="Student Name" required />
        <input type="number" name="maths" placeholder="Maths" min="0" max="100" step="any" required />
        <input type="number" name="science" placeholder="Science" min="0" max="100" step="any" required />
        <input type="number" name="english" placeholder="English" min="0" max="100" step="any" required />
        <button type="submit">Add Student</button>
      </form>
      {% if added %}
        <div class="msg">Added "{{ added }}" successfully!</div>
      {% endif %}
    </div>

    <div class="box">
      <div class="box-title">Bulk CSV Upload (name, maths, science, english)</div>
      <form class="form-row" method="POST" action="{{ url_for('upload_csv') }}" enctype="multipart/form-data">
        <input type="file" name="csv_file" accept=".csv" required />
        <button type="submit">Upload & Run ETL</button>
      </form>
      {% if uploaded %}
        <div class="msg">Imported {{ uploaded }} student records!</div>
      {% endif %}
    </div>
  </div>

  {% if error %}
    <div class="box" style="margin-bottom: 20px;">
      <div class="err">{{ error }}</div>
    </div>
  {% endif %}

  <div class="box">
    <div class="table-tools">
      <div class="box-title" style="margin: 0;">Student Records</div>
      <div class="form-row">
        <input type="text" id="searchInput" placeholder="Search by name..." onkeyup="filterTable()" />
        <select id="statusFilter" onchange="filterTable()">
          <option value="ALL">All Status</option>
          <option value="Pass">Pass</option>
          <option value="Fail">Fail</option>
        </select>
      </div>
    </div>

    {% if rows %}
      <table id="marksTable">
        <thead>
          <tr>
            {% for col in headers %}
              <th>{{ col }}</th>
            {% endfor %}
          </tr>
        </thead>
        <tbody>
          {% for row in rows %}
            <tr>
              {% for col in headers %}
                {% if col == "status" %}
                  <td>
                    <span class="badge {{ 'pass' if row[col] == 'Pass' else 'fail' }}">
                      {{ row[col] }}
                    </span>
                  </td>
                {% else %}
                  <td>{{ row[col] }}</td>
                {% endif %}
              {% endfor %}
            </tr>
          {% endfor %}
        </tbody>
      </table>
    {% else %}
      <p>No data found in students_web.csv. Add a student or upload a CSV above.</p>
    {% endif %}
  </div>

  <script>
    const subjectAvgs = {{ subject_avgs | safe }};
    const passCount = {{ stats.pass_count }};
    const failCount = {{ stats.fail_count }};

    new Chart(document.getElementById("subjectChart"), {
      type: "bar",
      data: {
        labels: ["Maths", "Science", "English"],
        datasets: [{
          label: "Average Marks",
          data: [subjectAvgs.maths, subjectAvgs.science, subjectAvgs.english],
          backgroundColor: ["#38bdf8", "#818cf8", "#34d399"]
        }]
      },
      options: {
        scales: { y: { beginAtZero: true, max: 100 } }
      }
    });

    new Chart(document.getElementById("statusChart"), {
      type: "doughnut",
      data: {
        labels: ["Pass", "Fail"],
        datasets: [{
          data: [passCount, failCount],
          backgroundColor: ["#16a34a", "#dc2626"]
        }]
      }
    });

    function filterTable() {
      const q = document.getElementById("searchInput").value.toLowerCase();
      const status = document.getElementById("statusFilter").value;
      const table = document.getElementById("marksTable");
      if (!table) return;
      const headers = Array.from(table.querySelectorAll("thead th")).map(th => th.textContent.trim().toLowerCase());
      const statusIdx = headers.indexOf("status");
      const nameIdx = headers.indexOf("name");

      for (const tr of table.querySelectorAll("tbody tr")) {
        const cells = tr.querySelectorAll("td");
        const nameText = nameIdx >= 0 ? cells[nameIdx].textContent.toLowerCase() : "";
        const statusText = statusIdx >= 0 ? cells[statusIdx].textContent.trim() : "";
        const matchesName = !q || nameText.includes(q);
        const matchesStatus = status === "ALL" || statusText === status;
        tr.style.display = (matchesName && matchesStatus) ? "" : "none";
      }
    }
  </script>
</body>
</html>
"""


def _format_num(val: float) -> str:
    return str(int(val)) if val.is_integer() else str(round(val, 2))


def _append_to_students_csv(name: str, maths: float, science: float, english: float) -> None:
    if not STUDENTS_CSV.exists():
        return
    with open(STUDENTS_CSV, "r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames or ["name", "maths", "science", "english"]
    row_data = {
        "name": name,
        "maths": _format_num(maths),
        "science": _format_num(science),
        "english": _format_num(english),
    }
    with open(STUDENTS_CSV, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writerow({k: row_data.get(k, "") for k in fieldnames})


def _append_to_result_csv(name: str, maths: float, science: float, english: float) -> None:
    RESULT_CSV.parent.mkdir(parents=True, exist_ok=True)
    default_headers = ["name", "maths", "science", "english", "average", "status"]
    headers = default_headers
    if RESULT_CSV.exists():
        with open(RESULT_CSV, "r", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            if reader.fieldnames:
                headers = reader.fieldnames

    avg = round((maths + science + english) / 3, 2)
    is_pass = (maths >= PASS_MARK) and (science >= PASS_MARK) and (english >= PASS_MARK)
    status = "Pass" if is_pass else "Fail"

    row_data = {
        "name": name,
        "maths": _format_num(maths),
        "science": _format_num(science),
        "english": _format_num(english),
        "average": str(avg),
        "status": status,
    }

    write_header = not RESULT_CSV.exists() or RESULT_CSV.stat().st_size == 0
    with open(RESULT_CSV, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=headers)
        if write_header:
            writer.writeheader()
        writer.writerow({k: row_data.get(k, "") for k in headers})


def _sync_to_github(student_name: str) -> None:
    def _push():
        try:
            subprocess.run(
                ["git", "add", "include/students.csv", "include/students_web.csv"],
                cwd=BASE_DIR,
                check=True,
            )
            subprocess.run(
                ["git", "commit", "-m", f"Add student record: {student_name}"],
                cwd=BASE_DIR,
                check=True,
            )
            subprocess.run(["git", "push", "origin", "main"], cwd=BASE_DIR, check=True)
        except subprocess.CalledProcessError as exc:
            print(f"[GitHub Sync Warning] {exc}")

    threading.Thread(target=_push, daemon=True).start()


@app.route("/add-student", methods=["POST"])
def add_student():
    name = (request.form.get("name") or "").strip()
    try:
        maths = float(request.form.get("maths", ""))
        science = float(request.form.get("science", ""))
        english = float(request.form.get("english", ""))
    except ValueError:
        return redirect(url_for("index", error="Please enter valid numeric marks."))

    if not name:
        return redirect(url_for("index", error="Student name is required."))

    for mark in (maths, science, english):
        if mark < 0 or mark > 100:
            return redirect(url_for("index", error="Marks must be between 0 and 100."))

    _append_to_students_csv(name, maths, science, english)
    _append_to_result_csv(name, maths, science, english)
    if os.environ.get("ENABLE_GIT_SYNC") == "1":
        _sync_to_github(name)
    return redirect(url_for("index", added=name))


@app.route("/upload-csv", methods=["POST"])
def upload_csv():
    file = request.files.get("csv_file")
    if not file or not file.filename:
        return redirect(url_for("index", error="Please choose a CSV file."))

    try:
        content = file.stream.read().decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(content))
        count = 0
        for row in reader:
            norm = {k.strip().lower(): (v or "").strip() for k, v in row.items() if k}
            name = norm.get("name", "")
            if not name:
                continue
            maths = float(norm["maths"])
            science = float(norm["science"])
            english = float(norm["english"])
            if not (0 <= maths <= 100 and 0 <= science <= 100 and 0 <= english <= 100):
                continue
            _append_to_students_csv(name, maths, science, english)
            _append_to_result_csv(name, maths, science, english)
            count += 1
        if count == 0:
            return redirect(url_for("index", error="No valid rows found (expected name, maths, science, english)."))
        if os.environ.get("ENABLE_GIT_SYNC") == "1":
            _sync_to_github(f"bulk CSV ({count} rows)")
        return redirect(url_for("index", uploaded=count))
    except Exception as exc:
        return redirect(url_for("index", error=f"CSV upload failed: {exc}"))


@app.route("/export-csv")
def export_csv():
    if not RESULT_CSV.exists():
        return redirect(url_for("index", error="No data available to export."))
    data = RESULT_CSV.read_text(encoding="utf-8-sig")
    return Response(
        data,
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=students_marks_report.csv"},
    )


@app.route("/")
def index():
    added = request.args.get("added")
    uploaded = request.args.get("uploaded")
    error = request.args.get("error")

    empty_stats = {
        "total": 0,
        "class_avg": 0.0,
        "pass_count": 0,
        "fail_count": 0,
        "pass_pct": 0.0,
        "fail_pct": 0.0,
        "top_scorer": "N/A",
    }
    empty_avgs = {"maths": 0, "science": 0, "english": 0}

    if not RESULT_CSV.exists():
        return render_template_string(
            HTML_PAGE,
            headers=[],
            rows=[],
            stats=empty_stats,
            subject_avgs=json.dumps(empty_avgs),
            added=added,
            uploaded=uploaded,
            error=error,
        )

    with open(RESULT_CSV, "r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
        headers = reader.fieldnames or []

    total = len(rows)
    avgs = [float(r["average"]) for r in rows if r.get("average")]
    class_avg = round(sum(avgs) / total, 2) if total else 0.0

    pass_count = sum(1 for r in rows if r.get("status") == "Pass")
    fail_count = sum(1 for r in rows if r.get("status") == "Fail")
    pass_pct = round((pass_count / total) * 100, 1) if total else 0.0
    fail_pct = round((fail_count / total) * 100, 1) if total else 0.0

    top_row = max(rows, key=lambda r: float(r["average"])) if rows else None
    top_scorer = f"{top_row['name']} ({top_row['average']})" if top_row else "N/A"

    def _subj_avg(col: str) -> float:
        vals = [float(r[col]) for r in rows if r.get(col) not in (None, "")]
        return round(sum(vals) / len(vals), 2) if vals else 0.0

    subject_avgs = {
        "maths": _subj_avg("maths"),
        "science": _subj_avg("science"),
        "english": _subj_avg("english"),
    }

    stats = {
        "total": total,
        "class_avg": class_avg,
        "pass_count": pass_count,
        "fail_count": fail_count,
        "pass_pct": pass_pct,
        "fail_pct": fail_pct,
        "top_scorer": top_scorer,
    }

    return render_template_string(
        HTML_PAGE,
        headers=headers,
        rows=rows,
        stats=stats,
        subject_avgs=json.dumps(subject_avgs),
        added=added,
        uploaded=uploaded,
        error=error,
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
