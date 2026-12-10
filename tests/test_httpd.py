import json
from os import path as osp, remove
from textwrap import dedent

import pytest
from pytest_infrahouse import terraform_apply

from tests.conftest import (
    LOG,
    ContainerInsightsLogGroup,
    wait_for_success,
    TERRAFORM_ROOT_DIR,
    update_terraform_tf,
    cleanup_dot_terraform,
)

# Container Insights writes performance events every minute. After the destroy, the deleted group must
# stay deleted for three minutes, to catch a late write from the deleted cluster.
CONTAINER_INSIGHTS_WATCH_TIME = 180
# If the group keeps coming back, the test deletes it each time; it gives up after 15 minutes in all.
CONTAINER_INSIGHTS_MAX_WATCH_TIME = 900


@pytest.mark.parametrize("aws_provider_version", ["~> 6.0"], ids=["aws-6"])
def test_module(
    service_network,
    keep_after,
    test_role_arn,
    aws_region,
    subzone,
    aws_provider_version,
    cleanup_ecs_task_definitions,
    boto3_session,
):
    subnet_public_ids = service_network["subnet_public_ids"]["value"]
    subnet_private_ids = service_network["subnet_private_ids"]["value"]
    zone_id = subzone["subzone_id"]["value"]

    # Create ECS with httpd container
    terraform_module_dir = osp.join(TERRAFORM_ROOT_DIR, "httpd")
    cleanup_dot_terraform(terraform_module_dir)
    update_terraform_tf(terraform_module_dir, aws_provider_version)
    with open(osp.join(terraform_module_dir, "terraform.tfvars"), "w") as fp:
        fp.write(dedent(f"""
                zone_id       = "{zone_id}"
                region        = "{aws_region}"

                subnet_public_ids   = {json.dumps(subnet_public_ids)}
                subnet_private_ids  = {json.dumps(subnet_private_ids)}
                """))
        if test_role_arn:
            fp.write(dedent(f"""
                    role_arn      = "{test_role_arn}"
                    task_role_arn = "{test_role_arn}"
                    """))

    with terraform_apply(
        terraform_module_dir,
        destroy_after=not keep_after,
        json_output=True,
    ) as tf_httpd_output:
        LOG.info(json.dumps(tf_httpd_output, indent=4))
        cleanup_ecs_task_definitions(tf_httpd_output["service_name"]["value"])

        # Use dns_hostnames from output instead of constructing URLs
        dns_hostnames = tf_httpd_output["dns_hostnames"]["value"]
        for hostname in dns_hostnames:
            url = f"https://{hostname}"
            wait_for_success(url)

        # Validate CloudWatch log group encryption
        LOG.info("Validating CloudWatch log group encryption...")
        cloudwatch_log_group_names = tf_httpd_output["cloudwatch_log_group_names"][
            "value"
        ]
        assert (
            len(cloudwatch_log_group_names) == 3
        ), "Expected 3 CloudWatch log groups (ecs, syslog, dmesg)"
        assert "ecs" in cloudwatch_log_group_names, "Missing 'ecs' log group"
        assert "syslog" in cloudwatch_log_group_names, "Missing 'syslog' log group"
        assert "dmesg" in cloudwatch_log_group_names, "Missing 'dmesg' log group"

        cloudwatch_client = boto3_session.client("logs", region_name=aws_region)

        for log_type, log_group_name in cloudwatch_log_group_names.items():
            LOG.info(f"Checking {log_type} log group: {log_group_name}")
            response = cloudwatch_client.describe_log_groups(
                logGroupNamePrefix=log_group_name, limit=1
            )

            assert (
                len(response["logGroups"]) == 1
            ), f"Log group {log_group_name} not found"
            log_group = response["logGroups"][0]

            # Log the encryption status
            kms_key_id = log_group.get("kmsKeyId")
            if kms_key_id:
                LOG.info(
                    f"✓ {log_type} log group is encrypted with KMS key: {kms_key_id}"
                )
            else:
                LOG.info(
                    f"⚠ {log_type} log group is using AWS managed encryption (no custom KMS key)"
                )

            # For now we just log the encryption status
            # In the future, when KMS key is provided via tfvars, we can assert kms_key_id is not None

        # Validate CloudWatch monitoring outputs
        LOG.info("Validating CloudWatch monitoring outputs...")

        service_name = tf_httpd_output["service_name"]["value"]
        assert service_name, "service_name output should not be empty"
        LOG.info(f"✓ service_name: {service_name}")

        cluster_name = tf_httpd_output["cluster_name"]["value"]
        assert cluster_name, "cluster_name output should not be empty"
        LOG.info(f"✓ cluster_name: {cluster_name}")

        load_balancer_arn_suffix = tf_httpd_output["load_balancer_arn_suffix"]["value"]
        assert (
            load_balancer_arn_suffix
        ), "load_balancer_arn_suffix output should not be empty"
        assert load_balancer_arn_suffix.startswith(
            "app/"
        ), f"load_balancer_arn_suffix should start with 'app/', got: {load_balancer_arn_suffix}"
        assert (
            load_balancer_arn_suffix.count("/") == 2
        ), f"load_balancer_arn_suffix should have format 'app/name/id', got: {load_balancer_arn_suffix}"
        LOG.info(f"✓ load_balancer_arn_suffix: {load_balancer_arn_suffix}")

        target_group_arn_suffix = tf_httpd_output["target_group_arn_suffix"]["value"]
        assert (
            target_group_arn_suffix
        ), "target_group_arn_suffix output should not be empty"
        assert target_group_arn_suffix.startswith(
            "targetgroup/"
        ), f"target_group_arn_suffix should start with 'targetgroup/', got: {target_group_arn_suffix}"
        assert (
            target_group_arn_suffix.count("/") == 2
        ), f"target_group_arn_suffix should have format 'targetgroup/name/id', got: {target_group_arn_suffix}"
        LOG.info(f"✓ target_group_arn_suffix: {target_group_arn_suffix}")

        # The module creates the Container Insights log group, with the module's retention (365 days by
        # default), before ECS can create it with its own.
        insights_log_group = ContainerInsightsLogGroup(
            cluster_name, aws_region, boto3_session
        )
        assert (
            insights_log_group.exists
        ), f"Log group {insights_log_group.log_group_name} not found"
        assert insights_log_group.retention_in_days == 365, (
            f"{insights_log_group.log_group_name} retention should be 365 days, "
            f"got: {insights_log_group.retention_in_days}"
        )
        LOG.info(f"✓ Container Insights log group: {insights_log_group.log_group_name}")

    if not keep_after:
        # terraform destroy is done. If ECS recreates the Container Insights log group outside Terraform's
        # state, the next apply fails on it. The watch deletes every copy it sees, keeps watching until
        # the group stays deleted, and fails this run.
        insights_log_group.assert_stays_absent(
            CONTAINER_INSIGHTS_WATCH_TIME, CONTAINER_INSIGHTS_MAX_WATCH_TIME
        )
