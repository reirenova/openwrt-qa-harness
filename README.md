# OpenWrt QA Harness

A small, read-only command-line helper for repeatable checks on an OpenWrt router over SSH. It creates a concise Markdown smoke-check report and can sample network interface byte counters to CSV while you run a manual scenario.

This personal AI-assisted prototype demonstrates a generic read-only QA workflow related to my router QA experience. AI generated the current CLI implementation and template drafts in a clean-room workflow; they contain no firmware source, work scripts, company configuration, device addresses, logs, or copied test cases.

## What it does

- Checks that OpenWrt release metadata and uptime are readable.
- Checks a default route, configured processes, network interfaces, and optional ping targets.
- Optionally scans recent `logread` output for configured literal terms and returns counts only. It never saves or prints matching log lines.
- Samples RX/TX byte counters during a manual test and writes timestamped deltas to CSV.
- Produces reports without the SSH alias, configured process names, interface names, ping targets, or raw logs.

The tool only performs read operations. It does not install firmware, change configuration, reboot the router, or send test traffic beyond optional single-packet ping checks.

## Requirements

- Python 3.11 or newer
- OpenSSH client
- SSH key access to a lab router, configured through your local `~/.ssh/config`

First verify the router's SSH host key through your normal SSH workflow. Then copy `examples/router.toml` to a local file and set its SSH alias and checks. Do not put passwords, private keys, public device addresses, or company data in the config.

```sh
cp examples/router.toml router.local.toml
# Edit router.local.toml for your own lab device.
```

## Run a smoke check

From the repository directory:

```sh
python3 -m openwrt_qa_harness check --config router.local.toml
python3 -m openwrt_qa_harness check --config router.local.toml --output report.md
```

The report contains generic check labels and results. A failed check exits with status `1`; warnings exit with status `0` and are called out in the report.

## Capture traffic during a manual scenario

Run the watcher, then perform your own test on the device while it samples counters:

```sh
python3 -m openwrt_qa_harness watch \
  --config router.local.toml \
  --duration 300 \
  --interval 5 \
  --output traffic.csv
```

The CSV uses neutral interface labels (`interface_1`, etc.) and does not include device addresses or configured interface names. Existing output files are not overwritten unless `--force` is provided. Counter resets are marked in the CSV; they can happen after an interface reset or reboot.

## Example configuration

See [`examples/router.toml`](examples/router.toml). The sample uses a placeholder SSH alias and example checks; change them to match a router you own or are authorized to test.

## Limitations

- Checks are a configurable smoke-check starting point, not a complete firmware release test plan.
- SSH must already work for the selected alias. The tool does not discover devices or configure SSH.
- Process names, interface names, and ping targets depend on the router build.
- Traffic counters show bytes observed by the selected interfaces; they do not prove application-level connectivity or test correctness.
- `logread` support varies by firmware. Missing log support is reported as a warning.

## Reusable QA templates

- [`docs/firmware-release-checklist.md`](docs/firmware-release-checklist.md) is a generic starting point for firmware release checks, from artifact identity through recovery and release decision.
- [`templates/test-run-record.md`](templates/test-run-record.md) is a fillable record for a local test run.

Both templates were written for this public project. They are intentionally generic and contain no internal work test cases or device details.

## License

MIT. See [`LICENSE`](LICENSE).
