"""
driver-lambda (Assignment 4)
Creates objects, waits for alarm/cleaner, then calls plotting API.
"""
import os
import time
import json
import boto3
import urllib.request

s3 = boto3.client("s3")
BUCKET = os.environ["BUCKET_NAME"]
PLOTTING_API = os.environ.get("PLOTTING_API_URL", "")


def lambda_handler(event, context):
    print("=== Driver Start ===")

    # 1. assignment1.txt → 19 bytes
    s3.put_object(Bucket=BUCKET, Key="assignment1.txt",
                  Body="Empty Assignment 1\n")
    print("Created assignment1.txt (19 B)")
    time.sleep(2.5)

    # 2. assignment2.txt → 28 bytes
    #    running_total = 47, Maximum > 20 → alarm → cleaner deletes assignment2.txt
    s3.put_object(Bucket=BUCKET, Key="assignment2.txt",
                  Body="Empty Assignment 2222222222\n")
    print("Created assignment2.txt (28 B)")
    time.sleep(90)

    # 3. assignment3.txt → 2 bytes
    #    After cleaner: bucket has assignment1.txt (19)
    #    running_total = 21, Maximum > 20 → alarm → cleaner deletes assignment1.txt
    s3.put_object(Bucket=BUCKET, Key="assignment3.txt",
                  Body="33")
    print("Created assignment3.txt (2 B)")
    time.sleep(120)

    # 4. Call plotting lambda via API Gateway
    if PLOTTING_API:
        print(f"Calling plotting API: {PLOTTING_API}")
        try:
            req = urllib.request.Request(PLOTTING_API, method="GET")
            with urllib.request.urlopen(req, timeout=30) as resp:
                print(f"Plotting API status: {resp.status}")
        except Exception as e:
            print(f"Plotting API error: {e}")
    else:
        print("PLOTTING_API_URL not set.")

    print("=== Driver Done ===")
    return {"statusCode": 200}

