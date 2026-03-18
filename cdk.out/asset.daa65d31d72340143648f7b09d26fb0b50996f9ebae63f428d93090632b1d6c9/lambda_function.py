"""
size-tracking-lambda
Triggered by SQS (subscribed to SNS, fed by S3 events).
Computes total bucket size (including plot) and writes to DynamoDB.
"""
import json
import os
import boto3
from datetime import datetime, timezone

s3 = boto3.client("s3")
dynamo = boto3.resource("dynamodb")
table = dynamo.Table(os.environ["TABLE_NAME"])


def lambda_handler(event, context):
    for record in event.get("Records", []):
        # Unwrap: SQS body → SNS Message → S3 event JSON
        body = json.loads(record["body"])
        sns_message = json.loads(body["Message"])
        s3_records = sns_message.get("Records", [])
        if not s3_records:
            continue

        bucket_name = s3_records[0]["s3"]["bucket"]["name"]

        # Compute total size of ALL objects (including plot)
        total_size = 0
        total_objects = 0
        paginator = s3.get_paginator("list_objects_v2")
        for page in paginator.paginate(Bucket=bucket_name):
            for obj in page.get("Contents", []):
                total_size += obj["Size"]
                total_objects += 1

        now = datetime.now(timezone.utc).isoformat()
        table.put_item(Item={
            "BucketName": bucket_name,
            "Timestamp": now,
            "TotalSize": total_size,
            "ObjectCount": total_objects,
        })
        print(f"bucket={bucket_name} size={total_size} "
              f"count={total_objects} ts={now}")

    return {"statusCode": 200}