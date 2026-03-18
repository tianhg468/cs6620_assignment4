"""
plotting-lambda
Queries DynamoDB for recent bucket-size entries, plots size over time
with an all-time-max line and an alarm-threshold line, saves PNG to S3.
"""
import os
import io
import json
import boto3
from datetime import datetime, timezone, timedelta

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

s3 = boto3.client("s3")
dynamo = boto3.resource("dynamodb")
table = dynamo.Table(os.environ["TABLE_NAME"])
BUCKET = os.environ["BUCKET_NAME"]
WINDOW = int(os.environ.get("PLOT_WINDOW_SECONDS", "600"))


def lambda_handler(event, context):
    now = datetime.now(timezone.utc)
    start = now - timedelta(seconds=WINDOW)

    # Recent entries for this bucket
    resp = table.query(
        KeyConditionExpression="BucketName = :b AND #ts >= :s",
        ExpressionAttributeNames={"#ts": "Timestamp"},
        ExpressionAttributeValues={
            ":b": BUCKET,
            ":s": start.isoformat(),
        },
    )
    items = sorted(resp.get("Items", []), key=lambda x: x["Timestamp"])
    timestamps = [datetime.fromisoformat(i["Timestamp"]) for i in items]
    sizes = [int(i["TotalSize"]) for i in items]

    # All-time max (query, not scan)
    all_resp = table.query(
        KeyConditionExpression="BucketName = :b",
        ExpressionAttributeValues={":b": BUCKET},
    )
    all_time_max = max(
        (int(i["TotalSize"]) for i in all_resp.get("Items", [])),
        default=0,
    )

    # ── Plot ──────────────────────────────────────────────────
    fig, ax = plt.subplots(figsize=(10, 5))
    if timestamps:
        ax.plot(timestamps, sizes, marker="o",
                label=f"{BUCKET} size")
    ax.axhline(y=all_time_max, color="r", linestyle="--",
               label=f"All-time max ({all_time_max} B)")
    ax.axhline(y=20, color="orange", linestyle=":",
               label="Alarm threshold (20 B)")
    ax.set_xlabel("Time (UTC)")
    ax.set_ylabel("Total Bucket Size (bytes)")
    ax.set_title("S3 Bucket Size Over Time")
    ax.legend()
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M:%S"))
    fig.autofmt_xdate()
    plt.tight_layout()

    buf = io.BytesIO()
    fig.savefig(buf, format="png")
    buf.seek(0)
    plt.close(fig)

    s3.put_object(Bucket=BUCKET, Key="plot",
                  Body=buf.read(), ContentType="image/png")
    print("Plot saved.")

    return {
        "statusCode": 200,
        "body": json.dumps({
            "message": "Plot generated",
            "bucket": BUCKET, "key": "plot",
        }),
    }