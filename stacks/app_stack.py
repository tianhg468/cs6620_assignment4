from aws_cdk import (
    Stack, Duration, RemovalPolicy, CfnOutput,
    aws_s3 as s3,
    aws_dynamodb as dynamodb,
    aws_sqs as sqs,
    aws_lambda as _lambda,
    aws_lambda_event_sources as events,
    aws_iam as iam,
    aws_logs as logs,
    aws_sns as sns,
    aws_sns_subscriptions as subs,
    aws_cloudwatch as cloudwatch,
    aws_cloudwatch_actions as cw_actions,
    aws_apigateway as apigw,
)
from constructs import Construct


class AppStack(Stack):
    """All lambdas, monitoring (metric filter + alarm), and API Gateway."""

    def __init__(self, scope: Construct, id: str, *,
                 bucket: s3.IBucket,
                 table: dynamodb.ITable,
                 size_queue: sqs.IQueue,
                 log_queue: sqs.IQueue,
                 **kwargs):
        super().__init__(scope, id, **kwargs)

        # ── Matplotlib layer ──────────────────────────────────
        layer_arn = self.node.try_get_context("matplotlib_layer_arn")
        matplotlib_layer = _lambda.LayerVersion.from_layer_version_arn(
            self, "MatplotlibLayer", layer_arn,
        )

        common_env = {
            "BUCKET_NAME": bucket.bucket_name,
            "TABLE_NAME": table.table_name,
        }

        # ══════════════════════════════════════════════════════
        #  LAMBDAS
        # ══════════════════════════════════════════════════════

        # ── Size-Tracking Lambda ──────────────────────────────
        size_tracking_fn = _lambda.Function(
            self, "SizeTrackingFn",
            runtime=_lambda.Runtime.PYTHON_3_12,
            handler="lambda_function.lambda_handler",
            code=_lambda.Code.from_asset("lambdas/size_tracking"),
            timeout=Duration.seconds(60),
            memory_size=256,
            environment=common_env,
        )
        size_tracking_fn.add_event_source(
            events.SqsEventSource(size_queue, batch_size=1)
        )
        bucket.grant_read(size_tracking_fn)
        table.grant_write_data(size_tracking_fn)

        # ── Logging Lambda ────────────────────────────────────
        logging_fn = _lambda.Function(
            self, "LoggingFn",
            runtime=_lambda.Runtime.PYTHON_3_12,
            handler="lambda_function.lambda_handler",
            code=_lambda.Code.from_asset("lambdas/logging_fn"),
            timeout=Duration.seconds(60),
            memory_size=256,
            environment=common_env,
        )
        logging_fn.add_event_source(
            events.SqsEventSource(log_queue, batch_size=1)
        )
        logging_fn.add_to_role_policy(iam.PolicyStatement(
            actions=["logs:FilterLogEvents"],
            resources=["*"],
        ))
        bucket.grant_read(logging_fn)

        # ── Cleaner Lambda ────────────────────────────────────
        cleaner_fn = _lambda.Function(
            self, "CleanerFn",
            runtime=_lambda.Runtime.PYTHON_3_12,
            handler="lambda_function.lambda_handler",
            code=_lambda.Code.from_asset("lambdas/cleaner"),
            timeout=Duration.seconds(60),
            memory_size=256,
            environment=common_env,
        )
        bucket.grant_read_write(cleaner_fn)

        # ── Plotting Lambda ───────────────────────────────────
        plotting_fn = _lambda.Function(
            self, "PlottingFn",
            runtime=_lambda.Runtime.PYTHON_3_12,
            handler="lambda_function.lambda_handler",
            code=_lambda.Code.from_asset("lambdas/plotting"),
            layers=[matplotlib_layer],
            timeout=Duration.seconds(120),
            memory_size=512,
            environment={
                **common_env,
                "PLOT_WINDOW_SECONDS": "600",
            },
        )
        bucket.grant_read_write(plotting_fn)
        table.grant_read_data(plotting_fn)

        # ── Driver Lambda ─────────────────────────────────────
        driver_fn = _lambda.Function(
            self, "DriverFn",
            runtime=_lambda.Runtime.PYTHON_3_12,
            handler="lambda_function.lambda_handler",
            code=_lambda.Code.from_asset("lambdas/driver"),
            timeout=Duration.minutes(5),
            memory_size=256,
            environment=common_env,
        )
        bucket.grant_read_write(driver_fn)

        # ══════════════════════════════════════════════════════
        #  MONITORING
        # ══════════════════════════════════════════════════════

        log_group = logs.LogGroup(
            self, "LoggingFnLogGroup",
            log_group_name=f"/aws/lambda/{logging_fn.function_name}",
            removal_policy=RemovalPolicy.DESTROY,
        )

        logs.MetricFilter(
            self, "SizeDeltaFilter",
            log_group=log_group,
            filter_pattern=logs.FilterPattern.exists("$.running_total"),
            metric_name="TotalObjectSize",
            metric_namespace="Assignment4App",
            metric_value="$.running_total",
            default_value=0,
        )

        alarm_topic = sns.Topic(
            self, "CleanerAlarmTopic",
            display_name="Alarm topic that triggers cleaner",
        )
        alarm_topic.add_subscription(
            subs.LambdaSubscription(cleaner_fn)
        )

        metric = cloudwatch.Metric(
            namespace="Assignment4App",
            metric_name="TotalObjectSize",
            statistic="Maximum",
            period=Duration.seconds(60),
        )

        alarm = metric.create_alarm(
            self, "TotalSizeAlarm",
            threshold=20,
            evaluation_periods=1,
            comparison_operator=(
                cloudwatch.ComparisonOperator.GREATER_THAN_THRESHOLD
            ),
            treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING,
        )
        alarm.add_alarm_action(cw_actions.SnsAction(alarm_topic))

        # ══════════════════════════════════════════════════════
        #  REST API GATEWAY
        # ══════════════════════════════════════════════════════

        rest_api = apigw.LambdaRestApi(
            self, "PlottingApi",
            handler=plotting_fn,
            proxy=True,
        )

        driver_fn.add_environment("PLOTTING_API_URL", rest_api.url)

        # ══════════════════════════════════════════════════════
        #  OUTPUTS
        # ══════════════════════════════════════════════════════

        CfnOutput(self, "SizeTrackingFnName",
                  value=size_tracking_fn.function_name)
        CfnOutput(self, "LoggingFnName",
                  value=logging_fn.function_name)
        CfnOutput(self, "CleanerFnName",
                  value=cleaner_fn.function_name)
        CfnOutput(self, "PlottingFnName",
                  value=plotting_fn.function_name)
        CfnOutput(self, "DriverFnName",
                  value=driver_fn.function_name)
        CfnOutput(self, "PlottingApiUrl",
                  value=rest_api.url)
        CfnOutput(self, "AlarmName",
                  value=alarm.alarm_name)