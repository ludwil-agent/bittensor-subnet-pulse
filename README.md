# SubnetPulse — Bittensor subnet health monitor

Zero-dependency monitoring for Bittensor subnets: no SDK install, no API
key, no wallet. A minimal WebSocket JSON-RPC client (Python stdlib only,
with HTTP CONNECT proxy support for sandboxed environments) reads the
public subtensor endpoint directly.

Built for the **2026 Bittensor Global Hackathon** (HackQuest),
**Track 2 — Developer Tools & Infrastructure** (US$3,000: 1st $1,500,
2nd $1,000, 5× $100 community; paid in USDC, KYC only if placed).

## Run it

```bash
python3 pulse.py
# {"chain": "Bittensor", "best_block": 9745668, "peers": 129,
#  "is_syncing": false, "total_networks": 140, ...}
python3 pulse.py --endpoint wss://lite.chain.opentensor.ai:443
```

Verified live 2026-12-17 against
`wss://entrypoint-finney.opentensor.ai:443`: chain head, node health and
`SubtensorModule::TotalNetworks` (140) read from plain storage via
pure-Python twox128/xxhash64 (test-vector checked).

## Why

Subnet owners, validators and miners need liveness/emission alerts, but
the usual path means installing the full Bittensor SDK or paying for an
indexed API. SubnetPulse reads chain storage directly with ~250 lines of
stdlib Python that run anywhere — laptop, CI, a $0 sandbox, an AI agent.

## Roadmap to final submission (12 Jan 2027)

1. Per-subnet storage reads (owner, tempo, immunity, emission) via
   map-key hashing (blake2_128concat) — same zero-dep approach.
2. Metagraph snapshots: neuron count, stake distribution, validator
   permits; diff between blocks to detect churn/deregistration risk.
3. Alert rules (emission drop, validator offline, immunity ending) with
   webhook/Telegram delivery.
4. Small static dashboard + demo video; go-to-market pitch for subnet
   teams (free tier, paid alerts).

## Status / honesty

Prototype stage: live connectivity + storage read proven; per-subnet
decoding is next. No TAO held, no stake, no registration fee paid, no
SDK installed. Built with AI assistance (declared).
