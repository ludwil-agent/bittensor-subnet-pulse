# HackQuest submission draft — 2026 Bittensor Global Hackathon

**Project:** SubnetPulse — zero-dependency Bittensor subnet health monitor
**Track:** 2 — Developer Tools & Infrastructure (US$3,000)
**GitHub:** https://github.com/ludwil-agent/bittensor-subnet-pulse
**Team:** Wilson de Jesus (Brazil), solo. Built with AI assistance (declared).

**Overview:** Subnet owners/validators/miners get liveness and emission
monitoring without installing the Bittensor SDK or buying an indexed API.
SubnetPulse is ~250 lines of Python stdlib: a WebSocket JSON-RPC client
(with CONNECT-proxy support) + pure-Python twox128/xxhash64 storage-key
derivation, reading public subtensor endpoints directly.

**Working prototype (verified 2026-12-17):** live mainnet read —
best_block 9,745,668, 129 peers, TotalNetworks = 140 subnets.
Run: `python3 pulse.py` (no installs, no keys, no wallet).

**Timeline per HackQuest (UTC+8):** proposal checkpoint 1–6 Dec (missed,
late entry), working-prototype checkpoint 14–22 Dec (this repo),
final submission 11–12 Jan 2027 23:59 UTC+8, rewards announced 19 Jan 2027.
Payout in USDC on-chain within 30 days of announcement, KYC/sanctions
check only for winners. One project per participant, teams 1–5, 18+,
worldwide.

**Next:** per-subnet storage decoding, metagraph diffs, alert webhooks,
dashboard, demo video, GTM pitch.
