import shutil
import time
import logging
from datetime import datetime, timezone
from os import path as osp, remove
from textwrap import dedent
from typing import Any, Dict, Optional

import pytest
from boto3 import Session
from botocore.exceptions import ClientError
from infrahouse_core.aws.cloudwatch_log_group import CloudWatchLogGroup
from infrahouse_core.logging import setup_logging
from infrahouse_core.timeout import timeout
from requests import get
from requests.exceptions import RequestException

DEFAULT_PROGRESS_INTERVAL = 10

LOG = logging.getLogger(__name__)
TERRAFORM_ROOT_DIR = "test_data"

setup_logging(LOG, debug=True)
# setup_logging only attaches handlers to the logger it is given, so pytest-infrahouse
# helpers (e.g. wait_for_instance_refresh) log to a handler-less logger and stay silent.
# Configure their package logger too so their progress is visible during the run.
setup_logging(logging.getLogger("pytest_infrahouse"), debug=True)


def wait_for_success(url, wait_time=300, request_timeout=10):
    """
    Wait for a URL to return a successful response.

    :param url: URL to poll
    :param wait_time: Maximum time to wait in seconds (default: 300)
    :param request_timeout: Timeout for each HTTP request in seconds (default: 10)
    """
    end_of_wait = time.time() + wait_time
    attempt = 0
    LOG.info("Waiting for %s to become healthy (timeout: %ds)", url, wait_time)

    while time.time() < end_of_wait:
        attempt += 1
        remaining = int(end_of_wait - time.time())
        try:
            response = get(url, timeout=request_timeout)
            assert (
                response.status_code == 200
            ), f"Expected 200, got {response.status_code}"
            assert (
                response.text == "<html><body><h1>It works!</h1></body></html>\n"
            ), f"Unexpected response body"
            LOG.info("URL %s is healthy after %d attempts", url, attempt)
            return

        except RequestException as err:
            # Connection errors, timeouts, etc. - retry
            LOG.debug(
                "Attempt %d: Connection error: %s (%ds remaining)",
                attempt,
                type(err).__name__,
                remaining,
            )
            time.sleep(1)

        except AssertionError as err:
            # Got a response but not the expected one - retry
            LOG.debug("Attempt %d: %s (%ds remaining)", attempt, err, remaining)
            time.sleep(1)

        # Log progress every 30 seconds
        if attempt % 30 == 0:
            LOG.info(
                "Still waiting for %s (%ds remaining, %d attempts)",
                url,
                remaining,
                attempt,
            )

    raise RuntimeError(
        f"{url} didn't become healthy after {wait_time} seconds ({attempt} attempts)"
    )


class ContainerInsightsLogGroup(CloudWatchLogGroup):
    """
    The log group where Container Insights writes an ECS cluster's performance events.

    While Container Insights is on, ECS writes the cluster's performance events to
    ``/aws/ecs/containerinsights/<cluster>/performance``, and creates the group if it is missing.

    :param cluster_name: Name of the ECS cluster.
    :param region: AWS region of the cluster.
    :param session: Boto3 session for AWS API calls.
    """

    def __init__(self, cluster_name: str, region: str, session: Session) -> None:
        super().__init__(
            f"/aws/ecs/containerinsights/{cluster_name}/performance",
            region=region,
            session=session,
        )

    def assert_stays_absent(
        self, wait_time: int, max_wait_time: int, interval: int = 10
    ) -> None:
        """
        Check that the group stays deleted for ``wait_time`` seconds.

        Each time the group shows up, delete it and watch for another full ``wait_time``,
        until it has stayed deleted that long or ``max_wait_time`` seconds have passed in all.
        One delete isn't enough: ECS can recreate the group again, and that copy would break
        the next run's apply with ``ResourceAlreadyExistsException``. If the group showed up
        at all, fail with when each copy was seen and created, and its retention: that
        measures how late ECS writes after the cluster is gone.

        :param wait_time: How long the group must stay deleted, in seconds.
        :param max_wait_time: The longest to watch in all, in seconds. It matters only when
            the group keeps coming back.
        :param interval: Seconds between checks.
        :raises AssertionError: If the group exists at any check.
        """
        LOG.info(
            "Checking that %s stays deleted for %d seconds",
            self.log_group_name,
            wait_time,
        )
        start = time.time()
        end_of_watch = start + max_wait_time
        end_of_wait = start + wait_time
        sightings = []
        while True:
            group = self._describe()
            if group is not None:
                seen = time.time()
                sighting = (
                    f"seen {seen - start:.0f} s into the watch, "
                    f"created {self._utc(group['creationTime'] / 1000)}, "
                    f"retention: {group.get('retentionInDays')} days"
                )
                LOG.warning("%s: %s; deleting it", self.log_group_name, sighting)
                sightings.append(sighting)
                self.delete()
                end_of_wait = seen + wait_time
            now = time.time()
            if now >= end_of_wait or now >= end_of_watch:
                break
            time.sleep(interval)

        if not sightings:
            LOG.info("%s stayed deleted", self.log_group_name)
            return

        if now >= end_of_wait:
            outcome = (
                f"After the last delete it stayed deleted for {wait_time} seconds."
            )
        else:
            outcome = (
                f"The watch gave up after {max_wait_time} seconds, less than {wait_time} seconds "
                "after the last delete, so the group may come back and fail the next apply with "
                "ResourceAlreadyExistsException."
            )
        raise AssertionError(
            f"{self.log_group_name} exists after terraform destroy, so ECS recreated it after "
            f"Terraform deleted it. The watch started at {self._utc(start)} and deleted every copy:\n"
            + "\n".join(f"- {sighting}" for sighting in sightings)
            + f"\n{outcome}"
        )

    def _describe(self) -> Optional[Dict[str, Any]]:
        """
        Describe the group in one call, so a delete between calls can't mix two copies.

        :return: The group's ``describe_log_groups`` entry, or ``None`` if it doesn't exist.
        """
        paginator = self._client.get_paginator("describe_log_groups")
        for page in paginator.paginate(logGroupNamePrefix=self.log_group_name):
            for group in page.get("logGroups", []):
                if group["logGroupName"] == self.log_group_name:
                    return group
        return None

    @staticmethod
    def _utc(timestamp: float) -> str:
        """
        Format a Unix timestamp as UTC.

        :param timestamp: Seconds since the epoch.
        :return: The time, such as ``2026-12-10 01:41:05 UTC``.
        """
        return datetime.fromtimestamp(timestamp, tz=timezone.utc).strftime(
            "%Y-%m-%d %H:%M:%S UTC"
        )


def update_terraform_tf(terraform_module_dir, aws_provider_version):
    terraform_tf_path = osp.join(terraform_module_dir, "terraform.tf")
    with open(terraform_tf_path, "w") as fp:
        fp.write(dedent(f"""
                terraform {{
                  required_providers {{
                    aws = {{
                      source  = "hashicorp/aws"
                      version = "{aws_provider_version}"
                    }}
                  }}
                }}
                """))


def cleanup_dot_terraform(terraform_module_dir):
    state_files = [
        osp.join(terraform_module_dir, ".terraform"),
        osp.join(terraform_module_dir, ".terraform.lock.hcl"),
    ]

    for state_file in state_files:
        try:
            if osp.isdir(state_file):
                shutil.rmtree(state_file)
            elif osp.isfile(state_file):
                remove(state_file)
        except FileNotFoundError:
            # File was already removed by another process
            pass


# Tag that the service_network fixture (and all InfraHouse fixtures) stamp on
# every resource they create, via provider default_tags. Resources lacking it
# were injected by AWS (e.g. GuardDuty), not by Terraform.
FIXTURE_TAG_KEY = "created_by_fixture"


def _is_aws_injected(resource: dict) -> bool:
    """
    Return True if an AWS resource was created by AWS rather than the fixture.

    Fixture-created resources carry the ``created_by_fixture`` tag (set via the
    provider's default_tags). AWS-injected resources (e.g. GuardDuty runtime
    monitoring) do not.

    :param resource: A describe_* entry that has a ``Tags`` list (VPC endpoint,
        security group, ...).
    :return: True if the resource is not fixture-owned.
    """
    return not any(tag["Key"] == FIXTURE_TAG_KEY for tag in resource.get("Tags", []))


@pytest.fixture(scope="session", autouse=True)
def purge_aws_injected_vpc_resources(
    service_network: dict,
    boto3_session: Session,
    aws_region: str,
    keep_after: bool,
):
    """
    Delete AWS-injected resources that Terraform does not own before the
    service_network VPC is torn down.

    AWS GuardDuty runtime monitoring instruments the test VPC by auto-creating
    BOTH an interface endpoint (``com.amazonaws.<region>.guardduty-data``) AND a
    managed security group (``GuardDutyManagedSecurityGroup-<vpc>``). Terraform
    has no knowledge of either, so the session-scoped ``service_network``
    fixture's ``terraform destroy`` hangs/fails: the endpoint's ENIs block
    subnet deletion, and the leftover non-default security group blocks
    ``DeleteVpc`` -- both with ``DependencyViolation``.

    These are identified by the absence of the ``created_by_fixture`` tag the
    fixture stamps on everything it creates. This fixture depends on
    ``service_network``, so its finalizer runs *before* that destroy. It removes
    the endpoint first (waiting for its ENIs to clear), then the security group
    (which the ENIs referenced). It is a no-op in accounts where no such
    resources exist (e.g. the CI account).

    :param service_network: Fixture providing the test VPC outputs.
    :param boto3_session: Boto3 session for AWS API calls.
    :param aws_region: AWS region under test.
    :param keep_after: If True, infrastructure is kept, so do nothing.
    """
    yield

    if keep_after:
        return

    vpc_id = service_network["vpc_id"]["value"]
    ec2_client = boto3_session.client("ec2", region_name=aws_region)
    vpc_filter = [{"Name": "vpc-id", "Values": [vpc_id]}]

    # 1. Endpoints. Their ENIs must clear before the security group can go.
    injected_endpoints = [
        endpoint["VpcEndpointId"]
        for endpoint in ec2_client.describe_vpc_endpoints(Filters=vpc_filter)[
            "VpcEndpoints"
        ]
        if _is_aws_injected(endpoint)
    ]
    if injected_endpoints:
        LOG.info("Deleting AWS-injected VPC endpoints: %s", injected_endpoints)
        ec2_client.delete_vpc_endpoints(VpcEndpointIds=injected_endpoints)
        try:
            with timeout(300):
                while any(
                    _is_aws_injected(endpoint) and endpoint["State"] != "deleted"
                    for endpoint in ec2_client.describe_vpc_endpoints(
                        Filters=vpc_filter
                    )["VpcEndpoints"]
                ):
                    time.sleep(5)
            LOG.info("AWS-injected VPC endpoints removed")
        except TimeoutError:
            LOG.warning(
                "Timed out waiting for VPC endpoints to delete: %s",
                injected_endpoints,
            )

    # 2. Non-default security groups (e.g. GuardDutyManagedSecurityGroup). A
    #    leftover non-default SG makes DeleteVpc fail with DependencyViolation.
    injected_sgs = [
        group["GroupId"]
        for group in ec2_client.describe_security_groups(Filters=vpc_filter)[
            "SecurityGroups"
        ]
        if group["GroupName"] != "default" and _is_aws_injected(group)
    ]
    for group_id in injected_sgs:
        LOG.info("Deleting AWS-injected security group: %s", group_id)
        try:
            with timeout(120):
                while True:
                    try:
                        ec2_client.delete_security_group(GroupId=group_id)
                        break
                    except ClientError as err:
                        # ENIs from the just-deleted endpoint may still be
                        # detaching and referencing this group; retry until gone.
                        if err.response["Error"]["Code"] == "DependencyViolation":
                            time.sleep(5)
                            continue
                        raise
        except TimeoutError:
            LOG.warning("Timed out deleting security group: %s", group_id)
