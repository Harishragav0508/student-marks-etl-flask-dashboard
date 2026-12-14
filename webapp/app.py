import csv
import os
import subprocess
import threading
from pathlib import Path
from flask import Flask, redirect, render_template_string, request, url_for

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
  <title>Student Results Web App</title>
  <style>
    body {
      font-family: Arial, sans-serif;
      margin: 40px;
      background: #0f172a;
      color: #f8fafc;
    }
    h1 { color: #38bdf8; margin-bottom: 20px; }
    .cards {
      display: flex;
      gap: 16px;
      flex-wrap: wrap;
      margin-bottom: 24px;
    }
    .card {
      background: #1e293b;
      border: 1px solid #334155;
      border-radius: 10px;
      padding: 16px 20px;
      min-width: 170px;
    }
    .card-label { font-size: 13px; color: #94a3b8; }
    .card-value { font-size: 22px; font-weight: bold; margin-top: 6px; }
    .pass-text { color: #4ade80; }
    .fail-text { color: #f87171; }
    .form-box {
      background: #1e293b;
      border: 1px solid #334155;
      border-radius: 10px;
      padding: 18px 20px;
      width: 85%;
      box-sizing: border-box;
      margin-bottom: 24px;
    }
    .form-title {
      font-size: 16px;
      font-weight: bold;
      color: #38bdf8;
      margin-bottom: 12px;
    }
    .form-row {
      display: flex;
      gap: 12px;
      flex-wrap: wrap;
      align-items: center;
    }
    input[type="text"],
    input[type="number"] {
      background: #0f172a;
      color: #f8fafc;
      border: 1px solid #475569;
      border-radius: 6px;
      padding: 9px 12px;
      font-size: 14px;
    }
    input[type="text"] { width: 200px; }
    input[type="number"] { width: 115px; }
    button {
      background: #0284c7;
      color: white;
      border: none;
      border-radius: 6px;
      padding: 9px 18px;
      font-size: 14px;
      font-weight: bold;
      cursor: pointer;
    }
    button:hover { background: #0369a1; }
    .msg {
      margin-top: 10px;
      font-size: 13px;
      color: #4ade80;
    }
    .err {
      margin-top: 10px;
      font-size: 13px;
      color: #f87171;
    }
    table {
      border-collapse: collapse;
      width: 85%;
      background: #1e293b;
      border-radius: 8px;
      overflow: hidden;
    }
    th, td {
      border: 1px solid #334155;
      padding: 10px 14px;
      text-align: left;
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
  <h1>Student Marks & Average (Flask Web App)</h1>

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

  <div class="form-box">
    <div class="form-title">Add Student</div>
    <form class="form-row" method="POST" action="{{ url_for('add_student') }}">
      <input type="text" name="name" placeholder="Student Name" required />
      <input type="number" name="maths" placeholder="Maths (0-100)" min="0" max="100" step="any" required />
      <input type="number" name="science" placeholder="Science (0-100)" min="0" max="100" step="any" required />
      <input type="number" name="english" placeholder="English (0-100)" min="0" max="100" step="any" required />
      <button type="submit">Add Student</button>
    </form>
    {% if added %}
      <div class="msg">Added "{{ added }}" successfully!</div>
    {% endif %}
    {% if error %}
      <div class="err">{{ error }}</div>
    {% endif %}
  </div>

  {% if rows %}
    <table>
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
    <p>No data found in result.csv. Add a student above or run the studentcsv DAG in Airflow first.</p>
  {% endif %}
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


@app.route("/")
def index():
    added = request.args.get("added")
    error = request.args.get("error")

    if not RESULT_CSV.exists():
        empty_stats = {
            "total": 0,
            "class_avg": 0.0,
            "pass_count": 0,
            "fail_count": 0,
            "pass_pct": 0.0,
            "fail_pct": 0.0,
            "top_scorer": "N/A",
        }
        return render_template_string(
            HTML_PAGE, headers=[], rows=[], stats=empty_stats, added=added, error=error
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
        HTML_PAGE, headers=headers, rows=rows, stats=stats, added=added, error=error
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)