"""
driver-lambda  (Assignment 4)
Creates objects, waits for alarm / cleaner, then calls plotting API.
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

    # 1. assignment1.txt  →  19 bytes
    s3.put_object(Bucket=BUCKET, Key="assignment1.txt",
                  Body="Empty Assignment 1\n")
    print("Created assignment1.txt (19 B)")
    time.sleep(15)

    # 2. assignment2.txt  →  28 bytes
    #    running total 47 > 20 → alarm → cleaner deletes assignment2.txt
    s3.put_object(Bucket=BUCKET, Key="assignment2.txt",
                  Body="Empty Assignment 2222222222\n")
    print("Created assignment2.txt (28 B)")
    time.sleep(90)

    # 3. assignment3.txt  →  2 bytes
    #    after cleaner: bucket has assignment1.txt (19) → 19+2=21 > 20
    #    → alarm → cleaner deletes assignment1.txt
    s3.put_object(Bucket=BUCKET, Key="assignment3.txt",
                  Body="33")
    print("Created assignment3.txt (2 B)")

    # Poll until cleaner has acted (or timeout after 4 min)
    for i in range(48):  # 48 * 5s = 240s max
        time.sleep(5)
        objs = s3.list_objects_v2(Bucket=BUCKET).get("Contents", [])
        keys = [o["Key"] for o in objs if o["Key"] != "plot"]
        total = sum(o["Size"] for o in objs if o["Key"] != "plot")
        print(f"Poll {i}: {keys}, total={total}")
        if total <= 20:
            print("Cleaner has acted, waiting 10s for DynamoDB to update...")
            time.sleep(10)
            break
    else:
        print("Timed out waiting for cleaner.")

    # Call plotting API
    if PLOTTING_API:
        print(f"Calling plotting API: {PLOTTING_API}")
        try:
            req = urllib.request.Request(PLOTTING_API, method="GET")
            with urllib.request.urlopen(req, timeout=30) as resp:
                print(f"Plotting API status: {resp.status}")
        except Exception as e:
            print(f"Plotting API error: {e}")

    print("=== Driver Done ===")
    return {"statusCode": 200}
