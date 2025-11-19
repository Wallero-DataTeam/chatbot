# generate_sample_logs.py
"""
Generate a sample pipeline logs .txt file with the columns:
pipeline id, pipeline Name, Run id, Pipeline trigger time,
activity start time, Activity End time, status, Error, triger type
"""

import random
import datetime
import uuid
import csv

PIPELINES = ["Ingest_Customers", "Ingest_Orders", "Transform_Sales", "Load_Analytics", "Ingest_Inventory"]
TRIGGERS = ["Schedule", "Manual", "Event"]
STATUSES = ["Succeeded", "Failed", "Warning", "InProgress"]
ERRORS = ["", "Timeout during database connection", "Validation Failed", "Access denied for Blob container", "UDF execution slow"]
DELIMITER = ","

def random_timestamp(base_dt):
    # random offset within +/- 12 hours
    delta = datetime.timedelta(seconds=random.randint(-43200, 43200))
    dt = base_dt + delta
    return dt.isoformat()

def generate(filepath: str, rows: int = 1000):
    today = datetime.datetime.now(datetime.timezone.utc)
    with open(filepath, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh, delimiter=DELIMITER)
        # write header
        writer.writerow([
            "pipeline id", "pipeline Name", "Run id", "Pipeline trigger time",
            "activity start time", "Activity End time", "status", "Error", "triger type"
        ])
        for i in range(rows):
            pid = str(uuid.uuid4())[:8]
            pname = random.choice(PIPELINES)
            runid = f"run_{random.randint(1,99999)}"
            trigger_time = random_timestamp(today)
            start_time = random_timestamp(today)
            end_time = random_timestamp(today)
            status = random.choices(STATUSES, weights=[70,15,8,7])[0]
            error = "" if status != "Failed" else random.choice(ERRORS[1:])
            tr = random.choice(TRIGGERS)
            writer.writerow([pid, pname, runid, trigger_time, start_time, end_time, status, error, tr])

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="sample_pipeline_logs.txt")
    parser.add_argument("--rows", type=int, default=1000)
    args = parser.parse_args()
    generate(args.out, rows=args.rows)
    print(f"Generated {args.rows} rows in {args.out}")
