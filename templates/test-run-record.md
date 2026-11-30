# Firmware test run record

Copy this file for a local test run. Keep filled records private if they contain device, network, or release details.

## Run summary

- **Run name:** `[local label]`
- **Date/time and timezone:** `[date and time]`
- **Tester:** `[name or team]`
- **Device model/revision:** `[model / revision]`
- **Firmware under test:** `[version / build identifier]`
- **Artifact type:** `[package / full image / other]`
- **Artifact checksum:** `[algorithm and value]`
- **Test environment:** `[lab setup; omit secrets and sensitive identifiers]`
- **Recovery path confirmed:** `[yes / no / not applicable]`

## Results

Use one status per scenario: `PASS`, `FAIL`, `BLOCKED`, or `NOT RUN`.

| ID | Scenario | Expected result | Status | Observation / evidence reference |
|---|---|---|---|---|
| QA-01 | Artifact and target preflight | Artifact is intended for this device and its identity is recorded | NOT RUN | |
| QA-02 | Install or upgrade | Device completes the supported update path and reports the expected version | NOT RUN | |
| QA-03 | Startup health | Required services and interfaces are available | NOT RUN | |
| QA-04 | Basic connectivity | Expected route and client connectivity are available | NOT RUN | |
| QA-05 | Core device flow | The selected end-to-end scenario reaches its expected result | NOT RUN | |
| QA-06 | Restart and current state | Device returns to service and reports current state | NOT RUN | |
| QA-07 | Supported recovery scenario | Device recovers using the documented procedure | NOT RUN | |

## Defects and follow-up

| Scenario ID | Short symptom | Severity | Follow-up reference | Retest artifact / result |
|---|---|---|---|---|
| | | | | |

## Decision

- **Release recommendation:** `[go / no-go / needs review]`
- **Open risks or untested areas:** `[list]`
- **Decision owner:** `[name or team]`
- **Decision time:** `[date and time]`

## Before sharing this record

- [ ] Remove credentials, tokens, device addresses, serial/MAC identifiers, private hostnames, and customer data.
- [ ] Replace internal issue IDs and private links with approved references.
- [ ] Do not attach raw logs; use a concise, scrubbed summary.
