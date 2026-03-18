#!/usr/bin/env python3
import aws_cdk as cdk
from stacks.storage_stack import StorageStack
from stacks.app_stack import AppStack

app = cdk.App()

storage = StorageStack(app, "A4StorageStack")

AppStack(app, "A4AppStack",
    bucket=storage.bucket,
    table=storage.table,
    size_queue=storage.size_queue,
    log_queue=storage.log_queue,
)

app.synth()