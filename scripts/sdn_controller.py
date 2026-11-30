#!/usr/bin/env python3
"""Apply ShopNet's client HTTPS policy to the running router."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
API_ADDRESS = "10.41.2.10"
POLICIES = {
    "direct": None,
    "enabled": "client_proxy",
    "blocked": "client_block",
}
POLICY_SETS = (POLICIES["enabled"], POLICIES["blocked"])


def run_nft(*args, input_text=None, capture_output=False):
    return subprocess.run(
        ["docker", "compose", "exec", "-T", "router", "nft", *args],
        cwd=ROOT,
        input=input_text,
        text=True,
        check=True,
        capture_output=capture_output,
    )


def apply_policy(policy):
    selected_set = POLICIES[policy]
    commands = [f"flush set inet shopnet {name}" for name in POLICY_SETS]
    if selected_set:
        commands.append(f"add element inet shopnet {selected_set} {{ {API_ADDRESS} }}")
    run_nft("-f", "-", input_text="\n".join(commands) + "\n")

    result = run_nft("-j", "list", "table", "inet", "shopnet", capture_output=True)
    objects = json.loads(result.stdout)["nftables"]
    loaded_sets = {
        item["set"]["name"]: item["set"].get("elem", [])
        for item in objects
        if "set" in item and item["set"]["name"] in POLICY_SETS
    }
    expected = {
        name: [API_ADDRESS] if name == selected_set else []
        for name in POLICY_SETS
    }
    loaded_sets = {
        name: [elements] if isinstance(elements, str) else elements
        for name, elements in loaded_sets.items()
    }
    if loaded_sets != expected:
        raise RuntimeError(f"Router did not confirm policy={policy}. Loaded sets: {loaded_sets}")

    timestamp = datetime.now(timezone.utc).isoformat(timespec="milliseconds")
    print(f"{timestamp} policy={policy}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "policy",
        choices=(*POLICIES, "status"),
        help="send traffic directly to the API, route it through HAProxy, block it, or show router rules and counters",
    )
    policy = parser.parse_args().policy

    try:
        if policy == "status":
            run_nft("list", "table", "inet", "shopnet")
        else:
            apply_policy(policy)
    except FileNotFoundError:
        parser.exit(1, "Docker CLI unavailable. Run the controller in your ShopNet WSL terminal.\n")
    except subprocess.CalledProcessError as error:
        parser.exit(error.returncode, "Could not run the requested nftables commands on the ShopNet router.\n")
    except (RuntimeError, ValueError, KeyError) as error:
        parser.exit(1, f"Could not verify the ShopNet router policy: {error}\n")


if __name__ == "__main__":
    main()
