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
STATIC_BG_MP4 = Path(__file__).resolve().parent / "static" / "bg.mp4"
PASS_MARK = 35.0

HTML_PAGE = """
<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Student Marks ETL & Analytics</title>
  <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
  <style>
    :root {
      --card: rgba(15, 23, 42, 0.72);
      --border: rgba(148, 163, 184, 0.22);
      --text: #f8fafc;
      --muted: #94a3b8;
      --primary: #6366f1;
      --primary-soft: rgba(99, 102, 241, 0.22);
      --ok-bg: rgba(34, 197, 94, 0.18);
      --ok-text: #4ade80;
      --warn-bg: rgba(245, 158, 11, 0.2);
      --warn-text: #fbbf24;
      --bad-bg: rgba(239, 68, 68, 0.2);
      --bad-text: #f87171;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      padding: 24px;
      font-family: "Segoe UI", Arial, sans-serif;
      color: var(--text);
      background: #050811;
      min-height: 100vh;
      position: relative;
      overflow-x: hidden;
    }
    .motion-bg {
      position: fixed;
      inset: -20%;
      z-index: -3;
      pointer-events: none;
      background:
        radial-gradient(circle at 20% 25%, rgba(99, 102, 241, 0.42), transparent 42%),
        radial-gradient(circle at 80% 20%, rgba(14, 165, 233, 0.34), transparent 45%),
        radial-gradient(circle at 55% 85%, rgba(16, 185, 129, 0.24), transparent 48%),
        #050811;
      animation: auroraShift 16s ease-in-out infinite alternate;
      filter: blur(28px);
    }
    .motion-grid {
      position: fixed;
      inset: 0;
      z-index: -2;
      pointer-events: none;
      background-image:
        linear-gradient(rgba(148, 163, 184, 0.06) 1px, transparent 1px),
        linear-gradient(90deg, rgba(148, 163, 184, 0.06) 1px, transparent 1px);
      background-size: 44px 44px;
      animation: gridDrift 24s linear infinite;
    }
    @keyframes auroraShift {
      0% { transform: translate3d(-2%, -2%, 0) scale(1); }
      50% { transform: translate3d(3%, 2%, 0) scale(1.06); }
      100% { transform: translate3d(-1%, 3%, 0) scale(1.03); }
    }
    @keyframes gridDrift {
      0% { transform: translate3d(0, 0, 0); }
      100% { transform: translate3d(44px, 44px, 0); }
    }
    .bg-video-wrap {
      position: fixed;
      inset: 0;
      z-index: -2;
      overflow: hidden;
      pointer-events: none;
    }
    .bg-video {
      width: 100%;
      height: 100%;
      object-fit: cover;
      filter: saturate(1.15) contrast(1.05) brightness(0.65);
    }
    .bg-overlay {
      position: fixed;
      inset: 0;
      z-index: -1;
      pointer-events: none;
      background: linear-gradient(180deg, rgba(5, 8, 17, 0.52) 0%, rgba(9, 13, 24, 0.78) 100%);
    }
    .topbar {
      background: var(--card);
      backdrop-filter: blur(14px);
      -webkit-backdrop-filter: blur(14px);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 14px 20px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      flex-wrap: wrap;
      margin-bottom: 16px;
    }
    .brand { display: flex; align-items: center; gap: 10px; }
    .brand-title { font-weight: 700; font-size: 17px; color: #f8fafc; }
    .brand-sub { font-size: 12px; color: var(--muted); }
    .pill {
      background: var(--ok-bg);
      color: var(--ok-text);
      border: 1px solid rgba(74, 222, 128, 0.35);
      font-size: 12px;
      font-weight: 600;
      padding: 5px 10px;
      border-radius: 999px;
    }
    .top-actions { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; }
    .btn, a.btn {
      border: 1px solid var(--border);
      background: rgba(30, 41, 59, 0.78);
      color: var(--text);
      padding: 8px 13px;
      border-radius: 9px;
      font-size: 13px;
      font-weight: 600;
      text-decoration: none;
      cursor: pointer;
      transition: border-color 0.15s ease, transform 0.15s ease;
    }
    .btn:hover, a.btn:hover { border-color: #818cf8; transform: translateY(-1px); }
    .btn-primary {
      background: linear-gradient(135deg, #4f46e5, #0284c7);
      color: #fff;
      border-color: transparent;
    }
    .btn-danger {
      background: rgba(190, 18, 60, 0.22);
      color: #fda4af;
      border-color: rgba(251, 113, 133, 0.35);
    }
    .kpis {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
      gap: 12px;
      margin-bottom: 16px;
    }
    .card {
      background: var(--card);
      backdrop-filter: blur(14px);
      -webkit-backdrop-filter: blur(14px);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 16px;
      box-shadow: 0 14px 32px rgba(0, 0, 0, 0.28);
    }
    .kpi-label { font-size: 12px; color: var(--muted); font-weight: 600; }
    .kpi-val { font-size: 24px; font-weight: 700; margin-top: 6px; color: #f8fafc; }
    .kpi-sub { font-size: 12px; color: var(--muted); margin-top: 4px; }
    .grid-3 {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(290px, 1fr));
      gap: 12px;
      margin-bottom: 16px;
    }
    .grid-2 {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(320px, 1fr));
      gap: 12px;
      margin-bottom: 16px;
    }
    .section-title { font-size: 15px; font-weight: 700; margin-bottom: 12px; color: #e2e8f0; }
    .podium {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 8px;
      align-items: end;
      margin-top: 10px;
    }
    .pod {
      text-align: center;
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 10px 6px;
      background: rgba(15, 23, 42, 0.72);
    }
    .pod.first {
      background: rgba(250, 204, 21, 0.14);
      border-color: rgba(250, 204, 21, 0.55);
      padding-top: 16px;
    }
    .pod-rank { font-size: 11px; font-weight: 700; color: var(--muted); }
    .pod-name { font-size: 13px; font-weight: 700; margin-top: 4px; color: #f8fafc; }
    .pod-score { font-size: 12px; color: #93c5fd; font-weight: 700; }
    .dropzone {
      border: 1.5px dashed rgba(148, 163, 184, 0.45);
      border-radius: 12px;
      padding: 16px;
      background: rgba(2, 6, 23, 0.55);
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      flex-wrap: wrap;
    }
    .flags-row { display: flex; gap: 10px; flex-wrap: wrap; }
    .flag-box {
      flex: 1;
      min-width: 170px;
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 10px 12px;
      font-size: 13px;
      background: rgba(2, 6, 23, 0.55);
      color: #e2e8f0;
    }
    .toolbar {
      display: flex;
      justify-content: space-between;
      gap: 10px;
      flex-wrap: wrap;
      margin-bottom: 12px;
    }
    .inputs { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; }
    input, select {
      border: 1px solid rgba(148, 163, 184, 0.35);
      border-radius: 8px;
      padding: 8px 10px;
      font-size: 13px;
      background: rgba(2, 6, 23, 0.72);
      color: var(--text);
    }
    input::placeholder { color: #64748b; }
    .table-wrap { overflow-x: auto; }
    table { width: 100%; border-collapse: collapse; font-size: 13px; }
    th, td { padding: 10px; border-bottom: 1px solid var(--border); text-align: left; }
    th { background: rgba(30, 41, 59, 0.85); color: #cbd5e1; font-weight: 700; }
    .badge {
      padding: 3px 8px;
      border-radius: 999px;
      font-size: 11px;
      font-weight: 700;
      display: inline-block;
    }
    .pass { background: var(--ok-bg); color: var(--ok-text); }
    .fail { background: var(--bad-bg); color: var(--bad-text); }
    .warn { background: var(--warn-bg); color: var(--warn-text); }
    .grade { background: var(--primary-soft); color: #a5b4fc; border: 1px solid rgba(129, 140, 248, 0.35); }
    .msg { color: var(--ok-text); font-size: 13px; font-weight: 600; margin-top: 8px; }
    .err { color: var(--bad-text); font-size: 13px; font-weight: 600; margin-top: 8px; }
    .edit-box {
      display: none;
      margin-bottom: 12px;
      padding: 12px;
      border-radius: 10px;
      background: rgba(79, 70, 229, 0.18);
      border: 1px solid rgba(129, 140, 248, 0.45);
    }
    @media print {
      .motion-bg, .motion-grid, .bg-video-wrap, .bg-overlay, .top-actions, .grid-2, .toolbar, .actions-col, .edit-box { display: none !important; }
      body { background: #fff; color: #0f172a; padding: 0; }
      .card, .topbar { background: #fff; color: #0f172a; border: none; box-shadow: none; }
    }
  </style>
</head>
<body>
  <div class="motion-bg"></div>
  <div class="motion-grid"></div>
  {% if has_bg_video %}
    <div class="bg-video-wrap">
      <video class="bg-video" autoplay muted loop playsinline preload="metadata">
        <source src="{{ url_for('static', filename='bg.mp4') }}" type="video/mp4" />
      </video>
    </div>
  {% endif %}
  <div class="bg-overlay"></div>

  <div class="topbar">
    <div class="brand">
      <div>
        <div class="brand-title">Student Marks ETL &amp; Analytics</div>
        <div class="brand-sub">v2.6 &bull; Production &bull; Dark Glass &bull; Live Motion BG</div>
      </div>
      <span class="pill">ETL Pipeline: Active &bull; Sync OK</span>
    </div>
    <div class="top-actions">
      <input type="text" id="topSearch" placeholder="Quick search student..." onkeyup="syncSearch(this.value)" />
      <a class="btn" href="{{ url_for('export_csv') }}">Export CSV</a>
      <button class="btn" onclick="window.print()">Export PDF Report</button>
      <button class="btn btn-primary" onclick="document.getElementById('addName').focus()">+ Add Student</button>
    </div>
  </div>

  <div class="kpis">
    <div class="card">
      <div class="kpi-label">Total Students</div>
      <div class="kpi-val">{{ stats.total }}</div>
      <div class="kpi-sub">Active records in CSV</div>
    </div>
    <div class="card">
      <div class="kpi-label">Class Average</div>
      <div class="kpi-val">{{ stats.class_avg }}%</div>
      <div class="kpi-sub">Across 3 core subjects</div>
    </div>
    <div class="card">
      <div class="kpi-label">Pass Rate</div>
      <div class="kpi-val">{{ stats.pass_pct }}%</div>
      <div class="kpi-sub">{{ stats.pass_count }}/{{ stats.total }} passed</div>
    </div>
    <div class="card">
      <div class="kpi-label">Top Performer</div>
      <div class="kpi-val" style="font-size:18px;">{{ stats.top_scorer }}</div>
      <div class="kpi-sub">Highest average</div>
    </div>
    <div class="card">
      <div class="kpi-label">Outliers / At-Risk</div>
      <div class="kpi-val" style="color:#f87171;">{{ stats.at_risk_count }}</div>
      <div class="kpi-sub">Any subject &lt; {{ pass_mark }}</div>
    </div>
  </div>

  <div class="grid-3">
    <div class="card">
      <div class="section-title">Interactive Subject Radar</div>
      <canvas id="radarChart" height="190"></canvas>
    </div>
    <div class="card">
      <div class="section-title">Subject Average Comparison</div>
      <canvas id="barChart" height="190"></canvas>
    </div>
    <div class="card">
      <div class="section-title">Student Leaderboard Podium</div>
      <div class="podium">
        {% set p2 = podium[1] if podium|length > 1 else none %}
        {% set p1 = podium[0] if podium|length > 0 else none %}
        {% set p3 = podium[2] if podium|length > 2 else none %}
        <div class="pod">
          <div class="pod-rank">#2 Silver</div>
          <div class="pod-name">{{ p2.name if p2 else '-' }}</div>
          <div class="pod-score">{{ p2.avg if p2 else '' }}</div>
        </div>
        <div class="pod first">
          <div class="pod-rank">#1 Gold</div>
          <div class="pod-name">{{ p1.name if p1 else '-' }}</div>
          <div class="pod-score">{{ p1.avg if p1 else '' }}</div>
        </div>
        <div class="pod">
          <div class="pod-rank">#3 Bronze</div>
          <div class="pod-name">{{ p3.name if p3 else '-' }}</div>
          <div class="pod-score">{{ p3.avg if p3 else '' }}</div>
        </div>
      </div>
    </div>
  </div>

  <div class="grid-2">
    <div class="card">
      <div class="section-title">ETL Pipeline &amp; Bulk CSV Upload</div>
      <form class="dropzone" method="POST" action="{{ url_for('upload_csv') }}" enctype="multipart/form-data">
        <div>
          <div style="font-weight:700;font-size:13px;">Upload Student CSV (name, maths, science, english)</div>
          <input type="file" name="csv_file" accept=".csv" required style="margin-top:8px;" />
        </div>
        <button class="btn btn-primary" type="submit">Extract &rarr; Transform &rarr; Load</button>
      </form>
      {% if uploaded %}<div class="msg">Imported {{ uploaded }} student records.</div>{% endif %}
    </div>

    <div class="card">
      <div class="section-title">Outlier Detection &amp; Flags</div>
      <div class="flags-row">
        <div class="flag-box"><strong>At-Risk (&lt;35):</strong> {{ stats.at_risk_count }} students</div>
        <div class="flag-box"><strong>Perfect 100s:</strong> {{ stats.perfect_count }} marks</div>
        <div class="flag-box"><strong>Grade A+/A:</strong> {{ stats.top_grades_count }} students</div>
      </div>
      {% if error %}<div class="err">{{ error }}</div>{% endif %}
      {% if added %}<div class="msg">Saved "{{ added }}" successfully.</div>{% endif %}
    </div>
  </div>

  <div class="card">
    <div class="toolbar">
      <div class="inputs">
        <form class="inputs" method="POST" action="{{ url_for('add_student') }}">
          <input id="addName" type="text" name="name" placeholder="Student Name" required />
          <input type="number" name="maths" placeholder="Maths" min="0" max="100" step="any" required style="width:90px;" />
          <input type="number" name="science" placeholder="Science" min="0" max="100" step="any" required style="width:90px;" />
          <input type="number" name="english" placeholder="English" min="0" max="100" step="any" required style="width:90px;" />
          <button class="btn btn-primary" type="submit">Add Student</button>
        </form>
      </div>
      <div class="inputs">
        <input type="text" id="tableSearch" placeholder="Filter by name..." onkeyup="filterRows()" />
        <select id="statusFilter" onchange="filterRows()">
          <option value="ALL">Status: All</option>
          <option value="Pass">Pass</option>
          <option value="Fail">Fail</option>
        </select>
        <select id="gradeFilter" onchange="filterRows()">
          <option value="ALL">Grade: All</option>
          <option value="A+">A+</option>
          <option value="A">A</option>
          <option value="B+">B+</option>
          <option value="B">B</option>
          <option value="C">C</option>
          <option value="F">F</option>
        </select>
      </div>
    </div>

    <div id="editBox" class="edit-box">
      <form class="inputs" method="POST" action="{{ url_for('edit_student') }}">
        <input type="hidden" id="origName" name="orig_name" />
        <strong style="font-size:13px;">Edit Row:</strong>
        <input type="text" id="editName" name="name" required />
        <input type="number" id="editMaths" name="maths" min="0" max="100" step="any" required style="width:90px;" />
        <input type="number" id="editScience" name="science" min="0" max="100" step="any" required style="width:90px;" />
        <input type="number" id="editEnglish" name="english" min="0" max="100" step="any" required style="width:90px;" />
        <button class="btn btn-primary" type="submit">Save Changes</button>
        <button class="btn" type="button" onclick="closeEdit()">Cancel</button>
      </form>
    </div>

    <div class="table-wrap">
      <table id="studentsTable">
        <thead>
          <tr>
            <th>#</th>
            <th>Student Name</th>
            <th>Maths</th>
            <th>Science</th>
            <th>English</th>
            <th>Average</th>
            <th>Grade</th>
            <th>Status</th>
            <th>Flags</th>
            <th class="actions-col">Actions</th>
          </tr>
        </thead>
        <tbody>
          {% for r in enriched_rows %}
            <tr data-name="{{ r.name|lower }}" data-status="{{ r.status }}" data-grade="{{ r.grade }}">
              <td>{{ loop.index }}</td>
              <td><strong>{{ r.name }}</strong></td>
              <td>{{ r.maths }}</td>
              <td>{{ r.science }}</td>
              <td>{{ r.english }}</td>
              <td>{{ r.average }}%</td>
              <td><span class="badge grade">{{ r.grade }}</span></td>
              <td><span class="badge {{ 'pass' if r.status == 'Pass' else 'fail' }}">{{ r.status }}</span></td>
              <td>
                {% if r.flag == 'At-Risk' %}
                  <span class="badge warn">At-Risk</span>
                {% elif r.flag == 'Perfect' %}
                  <span class="badge pass">100 Club</span>
                {% else %}
                  <span style="color:var(--muted);">-</span>
                {% endif %}
              </td>
              <td class="actions-col">
                <button class="btn" type="button" onclick='openEdit({{ r.name|tojson }}, {{ r.maths|tojson }}, {{ r.science|tojson }}, {{ r.english|tojson }})'>Edit</button>
                <form style="display:inline;" method="POST" action="{{ url_for('delete_student') }}" onsubmit="return confirm('Delete {{ r.name }}?');">
                  <input type="hidden" name="name" value="{{ r.name }}" />
                  <button class="btn btn-danger" type="submit">Delete</button>
                </form>
              </td>
            </tr>
          {% endfor %}
        </tbody>
      </table>
    </div>
  </div>

  <script>
    const subj = {{ subject_avgs | safe }};
    new Chart(document.getElementById("radarChart"), {
      type: "radar",
      data: {
        labels: ["Maths", "Science", "English"],
        datasets: [{
          label: "Class Avg",
          data: [subj.maths, subj.science, subj.english],
          fill: true,
          backgroundColor: "rgba(99,102,241,0.26)",
          borderColor: "#818cf8"
        }]
      },
      options: {
        scales: {
          r: {
            min: 0,
            max: 100,
            grid: { color: "rgba(148,163,184,0.2)" },
            angleLines: { color: "rgba(148,163,184,0.2)" },
            pointLabels: { color: "#cbd5e1" },
            ticks: { display: false }
          }
        },
        plugins: { legend: { display: false } }
      }
    });

    new Chart(document.getElementById("barChart"), {
      type: "bar",
      data: {
        labels: ["Maths", "Science", "English"],
        datasets: [{
          label: "Average",
          data: [subj.maths, subj.science, subj.english],
          backgroundColor: ["#6366f1", "#0ea5e9", "#10b981"]
        }]
      },
      options: {
        scales: {
          y: { beginAtZero: true, max: 100, grid: { color: "rgba(148,163,184,0.16)" }, ticks: { color: "#cbd5e1" } },
          x: { grid: { display: false }, ticks: { color: "#cbd5e1" } }
        },
        plugins: { legend: { display: false } }
      }
    });

    function syncSearch(val) {
      document.getElementById("tableSearch").value = val;
      filterRows();
    }

    function filterRows() {
      const q = document.getElementById("tableSearch").value.toLowerCase().trim();
      const st = document.getElementById("statusFilter").value;
      const gr = document.getElementById("gradeFilter").value;
      for (const tr of document.querySelectorAll("#studentsTable tbody tr")) {
        const okName = !q || tr.dataset.name.includes(q);
        const okStatus = st === "ALL" || tr.dataset.status === st;
        const okGrade = gr === "ALL" || tr.dataset.grade === gr;
        tr.style.display = (okName && okStatus && okGrade) ? "" : "none";
      }
    }

    function openEdit(name, m, s, e) {
      document.getElementById("editBox").style.display = "block";
      document.getElementById("origName").value = name;
      document.getElementById("editName").value = name;
      document.getElementById("editMaths").value = m;
      document.getElementById("editScience").value = s;
      document.getElementById("editEnglish").value = e;
      document.getElementById("editBox").scrollIntoView({ behavior: "smooth" });
    }

    function closeEdit() {
      document.getElementById("editBox").style.display = "none";
    }
  </script>
</body>
</html>
"""


def _fmt(val: float) -> str:
    return str(int(val)) if float(val).is_integer() else str(round(float(val), 2))


def _grade(avg: float, passed: bool) -> str:
    if not passed:
        return "F"
    if avg >= 90:
        return "A+"
    if avg >= 80:
        return "A"
    if avg >= 70:
        return "B+"
    if avg >= 60:
        return "B"
    return "C"


def _read_rows() -> list[dict]:
    if not RESULT_CSV.exists():
        return []
    with open(RESULT_CSV, "r", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def _write_all_csvs(rows: list[dict]) -> None:
    RESULT_CSV.parent.mkdir(parents=True, exist_ok=True)
    res_fields = ["name", "maths", "science", "english", "average", "status"]
    with open(RESULT_CSV, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=res_fields)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in res_fields})

    stu_fields = ["name", "maths", "science", "english"]
    with open(STUDENTS_CSV, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=stu_fields)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in stu_fields})


def _append_student(name: str, maths: float, science: float, english: float) -> None:
    rows = _read_rows()
    avg = round((maths + science + english) / 3, 2)
    passed = (maths >= PASS_MARK) and (science >= PASS_MARK) and (english >= PASS_MARK)
    rows.append({
        "name": name,
        "maths": _fmt(maths),
        "science": _fmt(science),
        "english": _fmt(english),
        "average": str(avg),
        "status": "Pass" if passed else "Fail",
    })
    _write_all_csvs(rows)


def _sync_to_github(msg: str) -> None:
    def _push():
        try:
            subprocess.run(["git", "add", "include/students.csv", "include/students_web.csv"], cwd=BASE_DIR, check=True)
            subprocess.run(["git", "commit", "-m", msg], cwd=BASE_DIR, check=True)
            subprocess.run(["git", "push", "origin", "main"], cwd=BASE_DIR, check=True)
        except subprocess.CalledProcessError as exc:
            print(f"[GitHub Sync Warning] {exc}")
    threading.Thread(target=_push, daemon=True).start()


@app.route("/add-student", methods=["POST"])
def add_student():
    name = (request.form.get("name") or "").strip()
    try:
        m = float(request.form.get("maths", ""))
        s = float(request.form.get("science", ""))
        e = float(request.form.get("english", ""))
    except ValueError:
        return redirect(url_for("index", error="Enter valid numeric marks."))
    if not name or not (0 <= m <= 100 and 0 <= s <= 100 and 0 <= e <= 100):
        return redirect(url_for("index", error="Name required and marks must be 0-100."))
    _append_student(name, m, s, e)
    if os.environ.get("ENABLE_GIT_SYNC") == "1":
        _sync_to_github(f"Add student: {name}")
    return redirect(url_for("index", added=name))


@app.route("/edit-student", methods=["POST"])
def edit_student():
    orig = (request.form.get("orig_name") or "").strip()
    name = (request.form.get("name") or "").strip()
    try:
        m = float(request.form.get("maths", ""))
        s = float(request.form.get("science", ""))
        e = float(request.form.get("english", ""))
    except ValueError:
        return redirect(url_for("index", error="Enter valid numeric marks."))
    if not name or not (0 <= m <= 100 and 0 <= s <= 100 and 0 <= e <= 100):
        return redirect(url_for("index", error="Invalid edit values."))

    rows = _read_rows()
    avg = round((m + s + e) / 3, 2)
    passed = (m >= PASS_MARK) and (s >= PASS_MARK) and (e >= PASS_MARK)
    updated = False
    for r in rows:
        if r.get("name") == orig and not updated:
            r.update({
                "name": name,
                "maths": _fmt(m),
                "science": _fmt(s),
                "english": _fmt(e),
                "average": str(avg),
                "status": "Pass" if passed else "Fail",
            })
            updated = True
    if updated:
        _write_all_csvs(rows)
        if os.environ.get("ENABLE_GIT_SYNC") == "1":
            _sync_to_github(f"Update student: {name}")
    return redirect(url_for("index", added=name if updated else None))


@app.route("/delete-student", methods=["POST"])
def delete_student():
    name = (request.form.get("name") or "").strip()
    rows = _read_rows()
    new_rows = [r for r in rows if r.get("name") != name]
    if len(new_rows) != len(rows):
        _write_all_csvs(new_rows)
        if os.environ.get("ENABLE_GIT_SYNC") == "1":
            _sync_to_github(f"Delete student: {name}")
    return redirect(url_for("index"))


@app.route("/upload-csv", methods=["POST"])
def upload_csv():
    file = request.files.get("csv_file")
    if not file or not file.filename:
        return redirect(url_for("index", error="Choose a CSV file."))
    try:
        content = file.stream.read().decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(content))
        count = 0
        for row in reader:
            norm = {k.strip().lower(): (v or "").strip() for k, v in row.items() if k}
            name = norm.get("name", "")
            if not name:
                continue
            m, s, e = float(norm["maths"]), float(norm["science"]), float(norm["english"])
            if 0 <= m <= 100 and 0 <= s <= 100 and 0 <= e <= 100:
                _append_student(name, m, s, e)
                count += 1
        if count == 0:
            return redirect(url_for("index", error="No valid rows found."))
        if os.environ.get("ENABLE_GIT_SYNC") == "1":
            _sync_to_github(f"Bulk import: {count} students")
        return redirect(url_for("index", uploaded=count))
    except Exception as exc:
        return redirect(url_for("index", error=f"Upload failed: {exc}"))


@app.route("/export-csv")
def export_csv():
    if not RESULT_CSV.exists():
        return redirect(url_for("index", error="No CSV to export."))
    return Response(
        RESULT_CSV.read_text(encoding="utf-8-sig"),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=students_marks_report.csv"},
    )


@app.route("/")
def index():
    rows = _read_rows()
    enriched = []
    perfect_count = 0
    at_risk_count = 0
    top_grades_count = 0

    for r in rows:
        m = float(r.get("maths") or 0)
        s = float(r.get("science") or 0)
        e = float(r.get("english") or 0)
        avg = float(r.get("average") or round((m + s + e) / 3, 2))
        passed = (m >= PASS_MARK) and (s >= PASS_MARK) and (e >= PASS_MARK)
        status = "Pass" if passed else "Fail"
        grade = _grade(avg, passed)
        if grade in ("A+", "A"):
            top_grades_count += 1
        if not passed:
            at_risk_count += 1
            flag = "At-Risk"
        elif 100.0 in (m, s, e):
            perfect_count += 1
            flag = "Perfect"
        else:
            flag = ""
        enriched.append({
            "name": r.get("name", ""),
            "maths": _fmt(m),
            "science": _fmt(s),
            "english": _fmt(e),
            "average": round(avg, 2),
            "status": status,
            "grade": grade,
            "flag": flag,
        })

    total = len(enriched)
    pass_count = sum(1 for x in enriched if x["status"] == "Pass")
    class_avg = round(sum(x["average"] for x in enriched) / total, 2) if total else 0.0
    pass_pct = round((pass_count / total) * 100, 1) if total else 0.0
    top = max(enriched, key=lambda x: x["average"]) if enriched else None
    podium = sorted(enriched, key=lambda x: x["average"], reverse=True)[:3]

    def _avg(k: str) -> float:
        return round(sum(float(x[k]) for x in enriched) / total, 2) if total else 0.0

    stats = {
        "total": total,
        "class_avg": class_avg,
        "pass_count": pass_count,
        "pass_pct": pass_pct,
        "top_scorer": f"{top['name']} ({top['average']}%)" if top else "N/A",
        "at_risk_count": at_risk_count,
        "perfect_count": perfect_count,
        "top_grades_count": top_grades_count,
    }

    return render_template_string(
        HTML_PAGE,
        enriched_rows=enriched,
        stats=stats,
        podium=podium,
        subject_avgs=json.dumps({"maths": _avg("maths"), "science": _avg("science"), "english": _avg("english")}),
        pass_mark=int(PASS_MARK),
        has_bg_video=STATIC_BG_MP4.exists(),
        added=request.args.get("added"),
        uploaded=request.args.get("uploaded"),
        error=request.args.get("error"),
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
