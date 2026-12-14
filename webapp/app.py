import csv
from pathlib import Path
from flask import Flask, render_template_string

app = Flask(__name__)

RESULT_CSV = Path(
    "/mnt/c/Users/harish ragavendra/OneDrive/Documents/Myproject/myproject/include/output/result.csv"
)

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
    <p>No data found in result.csv. Run the studentcsv DAG in Airflow first.</p>
  {% endif %}
</body>
</html>
"""


@app.route("/")
def index():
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
        return render_template_string(HTML_PAGE, headers=[], rows=[], stats=empty_stats)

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

    return render_template_string(HTML_PAGE, headers=headers, rows=rows, stats=stats)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
