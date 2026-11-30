#!/usr/bin/env python3
"""Verify ShopNet blocks new client HTTPS connections and recovers on restore."""

import re
import subprocess
import sys
import time

from sdn_controller import ROOT, apply_policy, run_nft

HEALTH_URL = "https://api.shop.local:8443/health"
BLOCK_COUNTER = ("list", "counter", "inet", "shopnet", "block_client_https")


def probe(service, label):
    result = subprocess.run(
        [
            "docker", "compose", "exec", "-T", service,
            "curl", "--silent", "--show-error", "--connect-timeout", "2",
            "--max-time", "4", "--cacert", "/certs/ca.crt",
            "--output", "/dev/null", "--write-out", "%{http_code}", HEALTH_URL,
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    status = result.stdout.strip()
    print(f"{label}: HTTP {status or 'unavailable'} (exit {result.returncode})", flush=True)
    if result.stderr.strip():
        print(result.stderr.strip(), flush=True)
    return result.returncode, status


def blocked_packets():
    result = run_nft(*BLOCK_COUNTER, capture_output=True)
    match = re.search(r"\bpackets\s+(\d+)\b", result.stdout)
    if match is None:
        raise RuntimeError("Could not read the router's blocked-client packet counter.")
    return int(match.group(1))


def main():
    apply_policy("enabled")
    if probe("client", "Client before block") != (0, "200"):
        raise RuntimeError("Start with a healthy client connection through HAProxy.")

    before = blocked_packets()
    try:
        apply_policy("blocked")
        exit_code, status = probe("client", "Client during block")
        after = blocked_packets()
        print(f"Router blocked-client counter: {before} -> {after} packets", flush=True)
        if exit_code == 0 or status != "000" or after <= before:
            raise RuntimeError("The client probe did not confirm a router rejection.")
        if probe("ops", "Ops during block") != (0, "200"):
            raise RuntimeError("The Ops health probe did not stay healthy.")
    finally:
        restore_started = time.monotonic()
        apply_policy("enabled")

    while True:
        if probe("client", "Client after restore") == (0, "200"):
            elapsed = time.monotonic() - restore_started
            print(f"PASS: Restore command to first healthy client probe: {elapsed:.3f} s", flush=True)
            return
        if time.monotonic() - restore_started >= 15:
            raise RuntimeError("The client did not recover within the probe window.")
        time.sleep(0.5)


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, subprocess.CalledProcessError) as error:
        sys.exit(f"FAIL: {error}")
