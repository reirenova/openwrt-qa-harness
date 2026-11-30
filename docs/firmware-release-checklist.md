# Firmware release QA checklist

A reusable starting point for validating router firmware in a lab. Adapt the checks to the device and product under test; this checklist does not replace the vendor's recovery procedure or a release-specific test plan.

## 1. Scope and safety

- [ ] Test only hardware and networks you own or are authorized to use.
- [ ] Record the target model/revision and the supported upgrade path.
- [ ] Confirm a known recovery method before installing firmware.
- [ ] Use a lab device and test network; avoid customer or production devices.
- [ ] Decide which checks are safe to automate and which require a person.
- [ ] Keep credentials, private addresses, serial numbers, MAC addresses, and raw logs out of public reports.

## 2. Identify the release artifact

- [ ] Record firmware version, target, package/image type, and build identifier.
- [ ] Verify the artifact checksum against its published value.
- [ ] Confirm the artifact matches the target hardware and documented upgrade path.
- [ ] Review release notes for changes that affect the test scope.
- [ ] Keep the tested artifact unchanged for the duration of the run.

## 3. Capture the baseline

- [ ] Confirm the device starts in a known state.
- [ ] Record current firmware version and relevant configuration state.
- [ ] Confirm access to the device and the recovery path.
- [ ] Check the baseline network route and required connectivity.
- [ ] Note any pre-existing warnings so they are not attributed to the candidate release.

## 4. Install or upgrade

- [ ] Follow the documented installation path for this artifact type.
- [ ] Confirm the device completes the expected restart sequence.
- [ ] Confirm the reported firmware version matches the candidate artifact.
- [ ] Check whether settings that should persist are still present.
- [ ] Record any unexpected reset, rollback, or recovery behavior.

## 5. Check startup and core behavior

- [ ] Confirm required services start and remain running.
- [ ] Confirm expected network interfaces are present.
- [ ] Check the default route and basic client connectivity.
- [ ] Exercise the product's core device-to-service flow in an authorized test environment.
- [ ] Confirm reported device state is current after startup and later updates.
- [ ] Restart the device once and repeat the essential health checks.

## 6. Check resilience and recovery

- [ ] Verify normal recovery after a brief network interruption.
- [ ] Verify the documented recovery path, if recovery is in release scope.
- [ ] Test interrupted upgrades or power-loss recovery only when the hardware and test plan explicitly support it.
- [ ] Confirm the device returns to the expected state after recovery.

## 7. Review evidence

- [ ] Record pass/fail/blocked/not-run for every in-scope scenario.
- [ ] Capture timestamps, artifact identity, and concise observations.
- [ ] Review relevant logs for repeated errors or crash loops without publishing raw log contents.
- [ ] Attach scrubbed evidence or a restricted internal reference; do not commit private logs.
- [ ] Re-run affected checks after a fix and record which artifact was tested.

## 8. Release decision

Use the team's release policy. At minimum, document:

- Checks passed, failed, blocked, and not run.
- Any known issues and their user impact.
- Whether recovery was verified or remains untested.
- The exact artifact identity and test environment.
- The person making the release decision and the decision timestamp.

## Suggested test layers

| Layer | What it answers | Example scope |
|---|---|---|
| Device smoke | Does the router start and provide basic connectivity? | Installation, startup, interfaces, route |
| Integration | Does it exchange the expected state with connected services? | Commands, events, current status |
| User flow | Does the complete scenario work on the device? | A normal end-to-end use case |
| Recovery | Can it return to service after a supported interruption? | Network loss, restart, documented recovery |

## Reporting rules

Keep the public example generic. Remove credentials, tokens, private hostnames, public or private device addresses, serial/MAC identifiers, internal ticket IDs, customer information, and raw logs before sharing any report.
