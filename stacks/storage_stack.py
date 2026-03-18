from aws_cdk import (
    Stack, RemovalPolicy, Duration, CfnOutput,
    aws_s3 as s3,
    aws_s3_notifications as s3n,
    aws_dynamodb as dynamodb,
    aws_sns as sns,
    aws_sns_subscriptions as subs,
    aws_sqs as sqs,
)
from constructs import Construct


class StorageStack(Stack):
    """S3 bucket, DynamoDB table, SNS fan-out topic, SQS queues,
    and S3→SNS notifications — all in one stack to avoid circular refs."""

    def __init__(self, scope: Construct, id: str, **kwargs):
        super().__init__(scope, id, **kwargs)

        # ── S3 Bucket ─────────────────────────────────────────
        self.bucket = s3.Bucket(
            self, "TestBucket",
            removal_policy=RemovalPolicy.DESTROY,
            auto_delete_objects=True,
        )

        # ── DynamoDB Table ────────────────────────────────────
        self.table = dynamodb.Table(
            self, "SizeHistoryTable",
            partition_key=dynamodb.Attribute(
                name="BucketName", type=dynamodb.AttributeType.STRING,
            ),
            sort_key=dynamodb.Attribute(
                name="Timestamp", type=dynamodb.AttributeType.STRING,
            ),
            billing_mode=dynamodb.BillingMode.PAY_PER_REQUEST,
            removal_policy=RemovalPolicy.DESTROY,
        )

        # ── SNS Topic ────────────────────────────────────────
        self.event_topic = sns.Topic(
            self, "S3EventsTopic",
            display_name="S3 bucket event fan-out",
        )

        # ── SQS Queues ───────────────────────────────────────
        self.size_queue = sqs.Queue(
            self, "SizeTrackingQueue",
            visibility_timeout=Duration.seconds(120),
        )
        self.log_queue = sqs.Queue(
            self, "LoggingQueue",
            visibility_timeout=Duration.seconds(120),
        )

        # Subscribe queues to SNS
        self.event_topic.add_subscription(
            subs.SqsSubscription(self.size_queue)
        )
        self.event_topic.add_subscription(
            subs.SqsSubscription(self.log_queue)
        )

        # ── S3 → SNS notifications ───────────────────────────
        self.bucket.add_event_notification(
            s3.EventType.OBJECT_CREATED,
            s3n.SnsDestination(self.event_topic),
        )
        self.bucket.add_event_notification(
            s3.EventType.OBJECT_REMOVED,
            s3n.SnsDestination(self.event_topic),
        )

        # ── Outputs ───────────────────────────────────────────
        CfnOutput(self, "BucketName", value=self.bucket.bucket_name)
        CfnOutput(self, "TableName", value=self.table.table_name)
        CfnOutput(self, "TopicArn", value=self.event_topic.topic_arn)
        CfnOutput(self, "SizeQueueUrl", value=self.size_queue.queue_url)
        CfnOutput(self, "LogQueueUrl", value=self.log_queue.queue_url)