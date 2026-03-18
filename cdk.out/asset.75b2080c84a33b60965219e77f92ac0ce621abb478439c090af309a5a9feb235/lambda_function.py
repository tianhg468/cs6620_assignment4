import json
import os
import boto3

s3_client = boto3.client("s3")
logs_client = boto3.client("logs")
_FN_NAME = os.environ.get("AWS_LAMBDA_FUNCTION_NAME", "")
LOG_GROUP = f"/aws/lambda/{_FN_NAME}"
BUCKET = os.environ["BUCKET_NAME"]


def _get_size_from_creation_log(object_name):
    try:
        resp = logs_client.filter_log_events(
            logGroupName=LOG_GROUP,
            filterPattern=(
                f'{{ $.object_name = "{object_name}" '
                f'&& $.size_delta > 0 }}'
            ),
            limit=10,
        )
        for evt in reversed(resp.get("events", [])):
            msg = evt["message"].strip()
            try:
                data = json.loads(msg)
                if data.get("size_delta", 0) > 0:
                    return data["size_delta"]
            except json.JSONDecodeError:
                continue
    except Exception as e:
        print(f"Error searching logs for {object_name}: {e}")
    return 0


def _get_bucket_total():
    """Compute current total size of all objects in the bucket."""
    total = 0
    paginator = s3_client.get_paginator("list_objects_v2")
    for page in paginator.paginate(Bucket=BUCKET):
        for obj in page.get("Contents", []):
            if obj["Key"] == "plot":
                continue
            total += obj["Size"]
    return total


def lambda_handler(event, context):
    for record in event.get("Records", []):
        body = json.loads(record["body"])
        sns_message = json.loads(body["Message"])
        s3_records = sns_message.get("Records", [])

        for s3_rec in s3_records:
            event_name = s3_rec["eventName"]
            object_key = s3_rec["s3"]["object"]["key"]

            if "ObjectCreated" in event_name:
                size = s3_rec["s3"]["object"].get("size", 0)
                log_entry = {
                    "object_name": object_key,
                    "size_delta": size,
                }
            elif "ObjectRemoved" in event_name:
                size = _get_size_from_creation_log(object_key)
                log_entry = {
                    "object_name": object_key,
                    "size_delta": -size,
                }
            else:
                continue

            # Add the absolute running total
            log_entry["running_total"] = _get_bucket_total()

            # Print as JSON — metric filter parses this
            print(json.dumps(log_entry))

    return {"statusCode": 200}