# Changelog

All notable changes to this project will be documented in this file.

## [8.5.2] - 2026-12-10

### Bug Fixes

- Destroy the ECS cluster before its Container Insights log group

### Documentation

- Move Lambda Dependencies to the tagger's README
- Point CLAUDE.md at the tagger's README for its dependencies
- Say what the Container Insights destroy order prevents

### Testing

- Check that destroy leaves no Container Insights log group
- Delete every recreated Container Insights group, not just the first

## [8.5.1] - 2026-12-06

### Bug Fixes

- Lock the tagger's Python dependencies (IH-208)

## [8.5.0] - 2026-09-14

### Features

- Support extra_target_groups with lb_type = "nlb"

## [8.4.0] - 2026-08-14

### Miscellaneous Tasks

- Bump module and Python dependencies

## [8.3.1] - 2026-07-18

### Bug Fixes

- Collect GPU metrics with a host CloudWatch agent, not the sidecar
- Keep the container logs-agent config out of the host GPU agent's directory

### Documentation

- Point GPU metric comments at the host agent; drop deleted-template refs
- Correct GPU-metrics docs to the host-agent reality

### Features

- Add cloudwatch_agent_extra_environment and GPU NVIDIA env defaults

### Miscellaneous Tasks

- Add GPU planning docs and ignore .DS_Store

### Testing

- Verify GPU metric emission end-to-end; robustness fixes
- Widen GPU autoscaling timeouts for headroom

## [8.3.0] - 2026-07-18

### Features

- GPU-utilization autoscaling, observability dashboard, and targeted ODCR

## [8.2.1] - 2026-07-07

### Bug Fixes

- Pin cryptography >= 48.0.1 for GHSA-537c-gmf6-5ccf

### Documentation

- Document GPU task support (gpu_count)
- Correct aws provider requirement to ~> 6.0
- Update mkdocs config (site_name, glightbox plugin)
- Add GPU workloads to README (Features + usage section)

### Testing

- Add Experiment 2 — vLLM GPU model-serving test (not in CI)

## [8.2.0] - 2026-06-14

### Bug Fixes

- Bump website-pod to 6.2.0 for unconditional root volume encryption ([#161](https://github.com/infrahouse/terraform-aws-ecs/issues/161))
- Keep ECS instance role attached during service teardown

### Features

- Add gpu_count variable for ECS GPU task support

### Testing

- Add GPU smoke test, GPU-aware ASG sizing, and AMI auto-selection
- Harden GPU smoke-test teardown and health check
- Skip test_httpd_autoscaling to cut CI runtime

## [8.1.0] - 2026-06-03

### Bug Fixes

- Add force_delete to ECS services to prevent destroy timeouts

### Features

- Bump lambda-monitored to 1.1.1 for Vanta S3 CRR exemption

## [8.0.0] - 2026-05-30

### Bug Fixes

- Fix Makefile quoting and clean up for website-pod 6.0.1 upgrade

### Features

- Upgrade website-pod to 6.0.1 for cross-region access log replication

## [7.13.1] - 2026-04-01

### Bug Fixes

- Bump ecr_image_tagger Lambda memory to 256 MB to fix OOM

## [7.13.0] - 2026-03-26

### Features

- Add optional Athena querying support for ALB access logs

## [7.12.0] - 2026-03-23

### Security

- Manage Container Insights log group for ISO/SOC compliance

## [7.11.2] - 2026-03-21

### Bug Fixes

- Skip tagging if ECR image already has deployed-at- tag
- Use direct imports for infrahouse-core 0.26.1 compatibility; drop aws-5

### Styling

- Adjust to black 26.3
- Fix black 26.3 findings

## [7.11.1] - 2026-03-17

### Bug Fixes

- Scope EventBridge rule to specific ECS service ARN

## [7.11.0] - 2026-03-17

### Bug Fixes

- Scope ECR image tagger IAM and remove private API usage
- Address review findings for ECR image tagger

### Features

- Add ECR image tagging on ECS steady state deployment

## [7.10.0] - 2026-03-07

### Features

- Change ECS agent log level from debug to info and add Vector Agent filtering

## [7.9.0] - 2026-03-04

### Features

- Add deployment_minimum_healthy_percent and deployment_maximum_percent variables

## [7.8.0] - 2026-02-28

### Bug Fixes

- Make daemon overhead conditional and document Docker socket security

### Features

- Add Vector Agent daemon support and polish extra target groups
- Add protocol_version, gRPC support, and CI optimization ([#141](https://github.com/infrahouse/terraform-aws-ecs/issues/141))

## [7.7.0] - 2026-02-25

### Bug Fixes

- Respect var.asg_max_size when explicitly set ([#123](https://github.com/infrahouse/terraform-aws-ecs/issues/123))
- Add ALB guard to all extra TG resources and fix set indexing

### Features

- Add extra_target_groups for multi-port container support

### Security

- Harden extra target groups and enable EFS transit encryption

## [7.6.0] - 2026-02-20

## [7.5.0] - 2026-01-28

### Features

- Add Route53 weighted routing for zero-downtime migrations

## [7.4.0] - 2026-01-17

### Bug Fixes

- Respect var.asg_max_size when explicitly set ([#123](https://github.com/infrahouse/terraform-aws-ecs/issues/123))

## [7.3.0] - 2026-01-15

### Features

- Add load balancing algorithm configuration for target groups

## [7.2.0] - 2026-01-07

### Bug Fixes

- Handle null value in memory reservation validation check

### Features

- Add autoscaling target validation and improve test configuration

## [7.1.0] - 2025-12-28

### Features

- Add memory reservation support and CloudWatch monitoring outputs

### Miscellaneous Tasks

- Update terraform registry.infrahouse.com/infrahouse/website-pod/aws to v5.13.0

## [7.0.0] - 2025-12-03

### Bug Fixes

- Handle null KMS key ARN in validation error message

### Documentation

- Update planning documents and add v7.0.0 release summary
- Add comprehensive v7.0.0 migration and KMS encryption documentation
- Add comprehensive v7.0.0 migration and KMS encryption documentation
- Address PR review recommendations and add validations

### Features

- Add CloudWatch KMS encryption and improve module infrastructure
- Add variable validation blocks for input parameters
- Upgrade to website-pod 5.12.1 and add required alarm_emails

### Miscellaneous Tasks

- Improve development tooling and repository configuration

### Testing

- Migrate remaining tests to use subzone for DNS isolation

### Ci

- Increase Terraform CI timeout to 240 minutes

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- Support for custom CAA (Certificate Authority Authorization) records via new `certificate_issuers` variable
- Upgraded website-pod module from 5.8.2 to 5.9.0 to enable CAA record support

## [6.0.0] - TBD

### Changed

- **BREAKING**: Default AMI changed from Amazon Linux 2 to Amazon Linux 2023
  - AMI filter updated from `amzn2-ami-ecs-hvm-*` to `al2023-ami-ecs-hvm-*`
  - Existing deployments will gradually replace EC2 instances with AL2023-based instances
  - Users can continue using Amazon Linux 2 by explicitly setting the `ami_id` variable
  - See README.md "Migration from Amazon Linux 2 to Amazon Linux 2023" section for details

### Migration Notes

**For existing users upgrading from v5.x:**

This is a breaking change. When you upgrade to v6.0.0, your autoscaling group will eventually replace all EC2 instances with new instances running Amazon Linux 2023 instead of Amazon Linux 2.

**Option 1: Continue using Amazon Linux 2** (recommended for existing production deployments)
```hcl
module "ecs" {
  source  = "infrahouse/ecs/aws"
  version = "6.0.0"
  ami_id  = "<your-al2-ami-id>"  # Explicitly set to your AL2 AMI
  # ... rest of your configuration
}
```

**Option 2: Adopt Amazon Linux 2023**
- Simply upgrade the module version
- Test thoroughly in non-production environments first
- Plan for instance replacement during a maintenance window
- Monitor ECS task migration during instance replacement

### Why Amazon Linux 2023?

- Extended support lifecycle (5 years per major release)
- Improved security posture with frequent updates
- Better systemd integration
- Deterministic package updates
- Amazon Linux 2 enters maintenance support on June 30, 2024, with end of life on June 30, 2025

For more details on the differences between AL2 and AL2023, see the [AWS documentation](https://docs.aws.amazon.com/linux/al2023/ug/compare-with-al2.html).

## [5.12.0] - Previous Release

### Added
- Support for AWS provider version 6
- Cleanup of ECS task definitions to prevent accumulation

---

## Earlier Releases

See Git history for changes prior to v5.12.0.

