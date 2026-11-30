from __future__ import annotations

import argparse
import csv
import datetime as dt
import ipaddress
import re
import shlex
import subprocess
import sys
import time
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any


ALIAS_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
PROCESS_RE = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")
INTERFACE_RE = re.compile(r"^[A-Za-z0-9_.:-]{1,15}$")
HOST_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9.-]{0,252}$")
TERM_RE = re.compile(r"^[^\x00\r\n]{1,80}$")


class ConfigError(ValueError):
    pass


@dataclass(frozen=True)
class Config:
    ssh_alias: str
    timeout: int
    processes: list[str]
    interfaces: list[str]
    ping_targets: list[str]
    log_terms: list[str]


@dataclass(frozen=True)
class Check:
    label: str
    status: str
    detail: str = ""


def _string_list(section: dict[str, Any], key: str, pattern: re.Pattern[str], *, max_items: int = 20) -> list[str]:
    value = section.get(key, [])
    if not isinstance(value, list) or len(value) > max_items:
        raise ConfigError(f"'{key}' must be a list with at most {max_items} items")
    result: list[str] = []
    for item in value:
        if not isinstance(item, str) or not pattern.fullmatch(item):
            raise ConfigError(f"'{key}' contains an invalid value")
        result.append(item)
    return result


def _valid_target(value: str) -> bool:
    if HOST_RE.fullmatch(value):
        return True
    try:
        ipaddress.ip_address(value)
        return True
    except ValueError:
        return False


def load_config(path: Path) -> Config:
    try:
        with path.open("rb") as handle:
            raw = tomllib.load(handle)
    except FileNotFoundError as exc:
        raise ConfigError("Configuration file was not found") from exc
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError("Configuration file is not valid TOML") from exc

    device = raw.get("device", {})
    checks = raw.get("checks", {})
    if not isinstance(device, dict) or not isinstance(checks, dict):
        raise ConfigError("'device' and 'checks' must be TOML tables")

    alias = device.get("ssh_alias")
    if not isinstance(alias, str) or not ALIAS_RE.fullmatch(alias):
        raise ConfigError("'device.ssh_alias' must be a simple SSH config alias")

    timeout = device.get("connect_timeout_seconds", 8)
    if not isinstance(timeout, int) or isinstance(timeout, bool) or not 1 <= timeout <= 30:
        raise ConfigError("'device.connect_timeout_seconds' must be between 1 and 30")

    processes = _string_list(checks, "required_processes", PROCESS_RE)
    interfaces = _string_list(checks, "required_interfaces", INTERFACE_RE)
    targets = _string_list(checks, "ping_targets", re.compile(r"^.{1,253}$"))
    if any(not _valid_target(target) or target.startswith("-") for target in targets):
        raise ConfigError("'ping_targets' must contain hostnames or IP addresses")
    terms = _string_list(checks, "log_terms", TERM_RE)

    return Config(alias, timeout, processes, interfaces, targets, terms)


def _ssh(config: Config, remote_command: str, timeout: int) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            "ssh",
            "-o",
            "BatchMode=yes",
            "-o",
            f"ConnectTimeout={config.timeout}",
            config.ssh_alias,
            remote_command,
        ],
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def _build_check_script(config: Config) -> tuple[str, dict[str, str], list[str]]:
    descriptions: dict[str, str] = {
        "release": "OpenWrt release metadata readable",
        "uptime": "Device uptime readable",
        "default_route": "Default network route present",
    }
    lines = [
        "report_check() {",
        "  key=\"$1\"; shift",
        "  if \"$@\" >/dev/null 2>&1; then",
        "    printf '%s\\tPASS\\n' \"$key\"",
        "  else",
        "    printf '%s\\tFAIL\\n' \"$key\"",
        "  fi",
        "}",
        "report_check release test -r /etc/openwrt_release",
        "report_check uptime test -r /proc/uptime",
        "report_check default_route sh -c 'ip route show default 2>/dev/null | grep -q \"^default\"'",
    ]

    for index, process in enumerate(config.processes, start=1):
        key = f"process_{index}"
        descriptions[key] = f"Required process {index} running"
        lines.append(f"report_check {key} pidof {shlex.quote(process)}")

    for index, interface in enumerate(config.interfaces, start=1):
        key = f"interface_{index}"
        descriptions[key] = f"Required network interface {index} present"
        path = f"/sys/class/net/{interface}"
        lines.append(f"report_check {key} test -d {shlex.quote(path)}")

    for index, target in enumerate(config.ping_targets, start=1):
        key = f"ping_{index}"
        descriptions[key] = f"Connectivity target {index} reachable"
        lines.append(f"report_check {key} ping -c 1 -W 2 {shlex.quote(target)}")

    log_keys: list[str] = []
    for index, term in enumerate(config.log_terms, start=1):
        key = f"log_{index}"
        log_keys.append(key)
        descriptions[key] = f"Configured log pattern {index}"
        quoted_term = shlex.quote(term)
        lines.extend(
            [
                "if command -v logread >/dev/null 2>&1; then",
                f"  count=$(logread 2>/dev/null | grep -Fic -e {quoted_term})",
                "  grep_status=$?",
                "  if [ \"$grep_status\" -eq 1 ]; then count=0; fi",
                "  if [ \"$grep_status\" -gt 1 ]; then",
                f"    printf '%s\\tUNAVAILABLE\\n' {key}",
                "  else",
                f"    printf '%s\\tCOUNT:%s\\n' {key} \"${{count:-0}}\"",
                "  fi",
                "else",
                f"  printf '%s\\tUNAVAILABLE\\n' {key}",
                "fi",
            ]
        )

    return "sh -c " + shlex.quote("\n".join(lines)), descriptions, log_keys


def _markdown_report(checks: list[Check]) -> str:
    statuses = {check.status for check in checks}
    overall = "FAIL" if "FAIL" in statuses else "WARN" if "WARN" in statuses else "PASS"
    timestamp = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    rows = [
        "# OpenWrt smoke-check report",
        "",
        f"- Time: {timestamp}",
        f"- Result: **{overall}**",
        "- Scope: read-only checks; no device configuration was changed.",
        "",
        "| Check | Result | Notes |",
        "|---|---|---|",
    ]
    for check in checks:
        detail = check.detail.replace("|", "\\|")
        rows.append(f"| {check.label} | {check.status} | {detail} |")
    rows.append("")
    return "\n".join(rows)


def run_check(config: Config) -> tuple[str, int]:
    script, descriptions, log_keys = _build_check_script(config)
    try:
        result = _ssh(config, script, timeout=max(20, config.timeout + 12 + 3 * len(config.ping_targets)))
    except FileNotFoundError:
        checks = [Check("SSH connection", "FAIL", "OpenSSH client not found")]
        return _markdown_report(checks), 1
    except subprocess.TimeoutExpired:
        checks = [Check("SSH connection", "FAIL", "Connection or checks timed out")]
        return _markdown_report(checks), 1

    if result.returncode != 0:
        checks = [Check("SSH connection", "FAIL", "Could not connect or run read-only checks")]
        return _markdown_report(checks), 1

    parsed: dict[str, str] = {}
    for line in result.stdout.splitlines():
        parts = line.split("\t", 1)
        if len(parts) == 2:
            parsed[parts[0]] = parts[1]

    checks = [Check("SSH connection", "PASS", "Connected using local SSH configuration")]
    for key, label in descriptions.items():
        value = parsed.get(key)
        if key in log_keys:
            if value == "UNAVAILABLE":
                checks.append(Check(label, "WARN", "logread is unavailable"))
            elif value and value.startswith("COUNT:"):
                try:
                    count = int(value.partition(":")[2])
                except ValueError:
                    checks.append(Check(label, "WARN", "Could not read match count"))
                else:
                    status = "PASS" if count == 0 else "WARN"
                    detail = "No matches" if count == 0 else f"{count} matching line(s); log text omitted"
                    checks.append(Check(label, status, detail))
            else:
                checks.append(Check(label, "WARN", "No result returned"))
        elif value in {"PASS", "FAIL"}:
            checks.append(Check(label, value))
        else:
            checks.append(Check(label, "FAIL", "No result returned"))

    report = _markdown_report(checks)
    return report, 1 if any(check.status == "FAIL" for check in checks) else 0


def _read_counters(config: Config) -> dict[str, tuple[int, int]]:
    lines = ["set -e"]
    labels = [f"interface_{index}" for index, _ in enumerate(config.interfaces, start=1)]
    for label, interface in zip(labels, config.interfaces):
        base = f"/sys/class/net/{interface}/statistics"
        lines.extend(
            [
                f"rx=$(cat {shlex.quote(base + '/rx_bytes')})",
                f"tx=$(cat {shlex.quote(base + '/tx_bytes')})",
                f"printf '%s\\t%s\\t%s\\n' {label} \"$rx\" \"$tx\"",
            ]
        )
    remote = "sh -c " + shlex.quote("\n".join(lines))
    result = _ssh(config, remote, timeout=config.timeout + 5)
    if result.returncode != 0:
        raise RuntimeError("Could not read interface counters")
    counters: dict[str, tuple[int, int]] = {}
    for line in result.stdout.splitlines():
        parts = line.split("\t")
        if len(parts) != 3 or parts[0] not in labels:
            raise RuntimeError("Router returned invalid interface counters")
        if not parts[1].isdigit() or not parts[2].isdigit():
            raise RuntimeError("Router returned invalid interface counters")
        counters[parts[0]] = (int(parts[1]), int(parts[2]))
    if set(counters) != set(labels):
        raise RuntimeError("Router returned incomplete interface counters")
    return counters


def run_watch(config: Config, duration: int, interval: int, output: Path, force: bool) -> int:
    if not config.interfaces:
        print("Configure at least one required interface before using watch.", file=sys.stderr)
        return 2
    if output.exists() and not force:
        print("Output file already exists; choose another path or pass --force.", file=sys.stderr)
        return 2

    output.parent.mkdir(parents=True, exist_ok=True)
    start = time.monotonic()
    previous: dict[str, tuple[int, int]] = {}
    fieldnames = [
        "timestamp_utc",
        "elapsed_seconds",
        "interface",
        "rx_total_bytes",
        "tx_total_bytes",
        "rx_delta_bytes",
        "tx_delta_bytes",
        "counter_reset",
    ]

    try:
        with output.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=fieldnames)
            writer.writeheader()
            while True:
                elapsed = time.monotonic() - start
                if elapsed > duration:
                    break
                timestamp = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
                counters = _read_counters(config)
                for label in counters:
                    rx, tx = counters[label]
                    old = previous.get(label)
                    reset = bool(old and (rx < old[0] or tx < old[1]))
                    writer.writerow(
                        {
                            "timestamp_utc": timestamp,
                            "elapsed_seconds": f"{elapsed:.1f}",
                            "interface": label,
                            "rx_total_bytes": rx,
                            "tx_total_bytes": tx,
                            "rx_delta_bytes": "" if old is None or reset else rx - old[0],
                            "tx_delta_bytes": "" if old is None or reset else tx - old[1],
                            "counter_reset": "true" if reset else "false",
                        }
                    )
                    previous[label] = (rx, tx)
                handle.flush()
                remaining = duration - (time.monotonic() - start)
                if remaining <= 0:
                    break
                time.sleep(min(interval, remaining))
    except KeyboardInterrupt:
        print("Sampling stopped by user.")
    except (FileNotFoundError, subprocess.TimeoutExpired, RuntimeError):
        print("Could not sample counters. Check SSH access and the configured interfaces.", file=sys.stderr)
        return 1

    print(f"CSV written: {output}")
    return 0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="openwrt-qa", description="Read-only smoke checks and traffic sampling for OpenWrt")
    subparsers = parser.add_subparsers(dest="command", required=True)

    check = subparsers.add_parser("check", help="run read-only smoke checks and print a Markdown report")
    check.add_argument("--config", type=Path, required=True, help="path to a local TOML configuration")
    check.add_argument("--output", type=Path, help="also save the report to this file")

    watch = subparsers.add_parser("watch", help="sample interface counters during a manual scenario")
    watch.add_argument("--config", type=Path, required=True, help="path to a local TOML configuration")
    watch.add_argument("--duration", type=int, default=300, help="sampling time in seconds (default: 300)")
    watch.add_argument("--interval", type=int, default=5, help="sampling interval in seconds (default: 5)")
    watch.add_argument("--output", type=Path, default=Path("router-traffic.csv"), help="CSV output path")
    watch.add_argument("--force", action="store_true", help="overwrite an existing output file")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    try:
        config = load_config(args.config)
    except ConfigError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 2

    if args.command == "check":
        report, exit_code = run_check(config)
        print(report, end="")
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(report, encoding="utf-8")
        return exit_code

    if not 1 <= args.duration <= 86_400:
        parser.error("--duration must be between 1 and 86400")
    if not 1 <= args.interval <= 3_600:
        parser.error("--interval must be between 1 and 3600")
    return run_watch(config, args.duration, args.interval, args.output, args.force)
