"""
cleaner-lambda
Invoked by CloudWatch Alarm → SNS when TotalObjectSize Sum > 20.
Deletes the single largest object from TestBucket.
"""
import os
import boto3

s3 = boto3.client("s3")
BUCKET = os.environ["BUCKET_NAME"]


def lambda_handler(event, context):
    print(f"Cleaner triggered. Event: {event}")

    largest_key = None
    largest_size = -1

    paginator = s3.get_paginator("list_objects_v2")
    for page in paginator.paginate(Bucket=BUCKET):
        for obj in page.get("Contents", []):
            if obj["Key"] == "plot":
                continue
            if obj["Size"] > largest_size:
                largest_size = obj["Size"]
                largest_key = obj["Key"]

    if largest_key:
        s3.delete_object(Bucket=BUCKET, Key=largest_key)
        print(f"Deleted {largest_key} ({largest_size} bytes)")
    else:
        print("Bucket empty — nothing to delete.")

    return {"statusCode": 200, "deleted": largest_key}