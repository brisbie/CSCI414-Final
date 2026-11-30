# ShopNet SDN and NFV extension

ShopNet is a Docker Compose lab with separate client, service, data, and operations networks. The extension adds a second FastAPI instance, an HAProxy TCP load balancer, and a Python controller that updates the router's nftables policy.

The two API instances share MongoDB. HAProxy forwards TLS connections in round-robin order, and each API serves the same lab TLS identity. In enabled mode, the router sends new client HTTPS connections for `api.shop.local:8443` through HAProxy. The router also translates the client source address on this path so replies return through the router. HAProxy therefore sees the router's service-zone IP, `10.41.2.254`.

## Start the lab

Use Linux or WSL 2 with Docker Compose, Python 3, and OpenSSL. On Windows, enable Docker Desktop integration for your WSL distribution. Run these commands in Bash from the repository root.

```bash
bash scripts/up.sh
docker compose ps
```

Startup creates local MongoDB credentials and prepares the lab certificates if needed. It then starts the services and loads the sample data. The router starts in `direct` mode.

## Reproduce the experiments

Use the same workload and seed for the direct and enabled runs. In the benchmark script, the `baseline` argument selects normal network conditions. The results directory names identify the forwarding mode.

```bash
python3 scripts/sdn_controller.py direct &&
REQUESTS=300 SEED=42 bash scripts/run_experiments.sh last-task-direct-retest baseline

python3 scripts/sdn_controller.py enabled &&
REQUESTS=300 SEED=42 bash scripts/run_experiments.sh last-task-enabled baseline
```

Each run saves a summary, per-request data, a packet capture, and router counters below its named directory in `results/`. Use the HTTPS request rate and latency to compare application paths. The workload uses one persistent connection. HAProxy chooses a backend for each new connection, so several fresh HTTPS connections are needed to observe both backends.

```bash
for request in 1 2 3 4; do
  docker compose exec -T client curl -fsS --max-time 5 \
    --cacert /certs/ca.crt -o /dev/null \
    -w "Request $request: HTTP %{http_code}\n" \
    https://api.shop.local:8443/health || break
done
docker compose logs --tail=8 haproxy
python3 scripts/sdn_controller.py status
```

With the policy enabled, expect HTTP 200 on all four probes, HAProxy entries for both `primary` and `replica`, and nonzero steering counters on the router.

## Prove the policy change

```bash
mkdir -p results/last-task-policy
(set -o pipefail; python3 scripts/sdn_policy_test.py 2>&1 | tee results/last-task-policy/policy-test.log)
```

The policy test checks that the client can connect, that new client connections are rejected during the block, and that the Ops health check remains healthy. It then restores enabled mode and measures the time until the client gets HTTP 200 again.

To stop the lab and retain the MongoDB volume, run `docker compose down`.
