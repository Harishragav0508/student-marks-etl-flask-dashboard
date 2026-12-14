import csv
from pathlib import Path
from datetime import datetime

from airflow.sdk import dag, task

INPUT = Path("/usr/local/airflow/include/students.csv")
OUTPUT = Path("/usr/local/airflow/include/output/result.csv")
HTML_OUTPUT = Path("/usr/local/airflow/include/output/dashboard.html")

PASS_MARK = 50.0


@dag(
    dag_id="studentcsv",
    start_date=datetime(2026, 12, 1),
    schedule="* * * * *",
    catchup=False,
)
def student_etl():

    @task
    def extract():
        with open(INPUT, "r", encoding="utf-8-sig") as file:
            return list(csv.DictReader(file))

    @task
    def transform(rows):
        for row in rows:
            marks = [
                float(row["maths"]),
                float(row["science"]),
                float(row["english"]),
            ]
            avg = round(sum(marks) / 3, 2)
            row["average"] = avg
            row["status"] = "Pass" if avg >= PASS_MARK else "Fail"

        return rows

    @task
    def load(rows):
        OUTPUT.parent.mkdir(parents=True, exist_ok=True)

        with open(OUTPUT, "w", newline="") as file:
            writer = csv.DictWriter(
                file,
                fieldnames=[
                    "name",
                    "maths",
                    "science",
                    "english",
                    "average",
                    "status",
                ],
            )
            writer.writeheader()
            writer.writerows(rows)

        print("CSV successfully loaded!")
        return str(OUTPUT)

    @task
    def generate_html(csv_path: str):
        with open(csv_path, "r", encoding="utf-8-sig") as file:
            reader = csv.DictReader(file)
            rows = list(reader)
            headers = reader.fieldnames or []

        total_students = len(rows)
        averages = [float(r["average"]) for r in rows if r.get("average")]
        class_avg = round(sum(averages) / total_students, 2) if total_students else 0.0

        pass_count = sum(1 for r in rows if r.get("status") == "Pass")
        fail_count = sum(1 for r in rows if r.get("status") == "Fail")

        pass_pct = round((pass_count / total_students) * 100, 1) if total_students else 0.0
        fail_pct = round((fail_count / total_students) * 100, 1) if total_students else 0.0

        top_row = max(rows, key=lambda r: float(r["average"])) if rows else None
        top_scorer_text = (
            f"{top_row['name']} ({top_row['average']})" if top_row else "N/A"
        )

        th_html = "".join(f"<th>{col}</th>" for col in headers)
        tr_list = []
        for row in rows:
            is_top = top_row is not None and row["name"] == top_row["name"]
            row_class = ' class="top-row"' if is_top else ""
            tds = []
            for col in headers:
                val = row[col]
                if col == "status":
                    badge_cls = "pass" if val == "Pass" else "fail"
                    tds.append(f'<td><span class="badge {badge_cls}">{val}</span></td>')
                elif col == "name" and is_top:
                    tds.append(f'<td>{val} <span class="crown">★ Top</span></td>')
                else:
                    tds.append(f"<td>{val}</td>")
            tr_list.append(f"<tr{row_class}>{''.join(tds)}</tr>")

        tr_html = "\n".join(tr_list)

        html_content = f"""<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8" />
  <title>Student Results Dashboard</title>
  <style>
    body {{
      font-family: Arial, sans-serif;
      margin: 40px;
      background: #0f172a;
      color: #f8fafc;
    }}
    h1 {{ color: #38bdf8; margin-bottom: 20px; }}
    .cards {{
      display: flex;
      gap: 16px;
      flex-wrap: wrap;
      margin-bottom: 24px;
    }}
    .card {{
      background: #1e293b;
      border: 1px solid #334155;
      border-radius: 10px;
      padding: 16px 20px;
      min-width: 170px;
    }}
    .card-label {{ font-size: 13px; color: #94a3b8; }}
    .card-value {{ font-size: 22px; font-weight: bold; margin-top: 6px; color: #f8fafc; }}
    .pass-text {{ color: #4ade80; }}
    .fail-text {{ color: #f87171; }}
    table {{
      border-collapse: collapse;
      width: 85%;
      background: #1e293b;
      border-radius: 8px;
      overflow: hidden;
    }}
    th, td {{
      border: 1px solid #334155;
      padding: 10px 14px;
      text-align: left;
    }}
    th {{ background: #0284c7; color: white; }}
    tr.top-row {{ background: rgba(250, 204, 21, 0.12); }}
    .crown {{
      background: #facc15;
      color: #0f172a;
      font-size: 11px;
      font-weight: bold;
      padding: 2px 6px;
      border-radius: 6px;
      margin-left: 6px;
    }}
    .badge {{
      padding: 3px 8px;
      border-radius: 999px;
      font-size: 12px;
      font-weight: bold;
    }}
    .badge.pass {{ background: #16a34a; color: white; }}
    .badge.fail {{ background: #dc2626; color: white; }}
  </style>
</head>
<body>
  <h1>Student Marks & Average Dashboard</h1>

  <div class="cards">
    <div class="card">
      <div class="card-label">Total Students</div>
      <div class="card-value">{total_students}</div>
    </div>
    <div class="card">
      <div class="card-label">Class Average</div>
      <div class="card-value">{class_avg}</div>
    </div>
    <div class="card">
      <div class="card-label">Pass Percentage</div>
      <div class="card-value pass-text">{pass_pct}% ({pass_count}/{total_students})</div>
    </div>
    <div class="card">
      <div class="card-label">Fail Percentage</div>
      <div class="card-value fail-text">{fail_pct}% ({fail_count}/{total_students})</div>
    </div>
    <div class="card">
      <div class="card-label">Top Scorer</div>
      <div class="card-value">{top_scorer_text}</div>
    </div>
  </div>

  <table>
    <thead>
      <tr>{th_html}</tr>
    </thead>
    <tbody>
      {tr_html}
    </tbody>
  </table>
</body>
</html>
"""
        HTML_OUTPUT.parent.mkdir(parents=True, exist_ok=True)
        HTML_OUTPUT.write_text(html_content, encoding="utf-8")
        print(f"Dashboard generated at {HTML_OUTPUT}")

    data = extract()
    cleaned_data = transform(data)
    csv_file = load(cleaned_data)
    generate_html(csv_file)


student_etl()