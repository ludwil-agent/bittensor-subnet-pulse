#!/usr/bin/env python3
"""
SubnetPulse — Bittensor subnet health monitor (Track 2 prototype).

Zero dependencies, no SDK install: a minimal WebSocket client (stdlib
socket+ssl) speaking JSON-RPC to a public subtensor endpoint. This
prototype proves live connectivity (chain head, node health, peer count)
and is the base for per-subnet metagraph polling (neurons, stake,
emissions, validator/miner liveness) with alerting for subnet owners.

Usage: python3 pulse.py [--endpoint wss://entrypoint-finney.opentensor.ai:443]
"""
import argparse
import base64
import hashlib
import json
import os
import socket
import ssl
import struct
import sys
from urllib.parse import urlparse


class WSClient:
    """Minimal RFC 6455 client: text frames, masking, ping/pong."""

    def __init__(self, url, timeout=20):
        u = urlparse(url)
        host, port = u.hostname, u.port or (443 if u.scheme == "wss" else 80)
        raw = self._connect(host, port, timeout)
        if u.scheme == "wss":
            raw = ssl.create_default_context().wrap_socket(raw, server_hostname=host)
        self.sock = raw
        self.buf = b""
        key = base64.b64encode(os.urandom(16)).decode()
        path = u.path or "/"
        req = (f"GET {path} HTTP/1.1\r\nHost: {host}:{port}\r\n"
               "Upgrade: websocket\r\nConnection: Upgrade\r\n"
               f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n")
        self.sock.sendall(req.encode())
        resp = b""
        while b"\r\n\r\n" not in resp:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise ConnectionError("handshake closed")
            resp += chunk
        head, _, rest = resp.partition(b"\r\n\r\n")
        if b" 101" not in head.split(b"\r\n")[0]:
            raise ConnectionError(f"handshake failed: {head.splitlines()[0]!r}")
        expect = base64.b64encode(hashlib.sha1(
            (key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()).digest())
        if expect not in head:
            raise ConnectionError("bad Sec-WebSocket-Accept")
        self.buf = rest
        self._id = 0

    @staticmethod
    def _connect(host, port, timeout):
        """Direct TCP, or via HTTP CONNECT when a proxy env var is set
        (common in sandboxed CI/agent environments)."""
        proxy = (os.environ.get("https_proxy") or os.environ.get("HTTPS_PROXY")
                 or os.environ.get("http_proxy") or os.environ.get("HTTP_PROXY"))
        if not proxy:
            return socket.create_connection((host, port), timeout=timeout)
        pu = urlparse(proxy if "://" in proxy else "http://" + proxy)
        raw = socket.create_connection(
            (pu.hostname, pu.port or 8080), timeout=timeout)
        raw.sendall(f"CONNECT {host}:{port} HTTP/1.1\r\n"
                    f"Host: {host}:{port}\r\n\r\n".encode())
        resp = b""
        while b"\r\n\r\n" not in resp:
            chunk = raw.recv(4096)
            if not chunk:
                raise ConnectionError("proxy CONNECT closed")
            resp += chunk
        if b" 200" not in resp.split(b"\r\n")[0]:
            raise ConnectionError(
                f"proxy CONNECT failed: {resp.splitlines()[0]!r}")
        return raw

    def _read_exact(self, n):
        while len(self.buf) < n:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise ConnectionError("connection closed")
            self.buf += chunk
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def _send_frame(self, opcode, payload: bytes):
        mask = os.urandom(4)
        header = bytes([0x80 | opcode])
        ln = len(payload)
        if ln < 126:
            header += bytes([0x80 | ln])
        elif ln < 65536:
            header += bytes([0x80 | 126]) + struct.pack(">H", ln)
        else:
            header += bytes([0x80 | 127]) + struct.pack(">Q", ln)
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
        self.sock.sendall(header + mask + masked)

    def _recv_message(self) -> str:
        payload = b""
        while True:
            b0, b1 = self._read_exact(2)
            fin, opcode = b0 & 0x80, b0 & 0x0F
            ln = b1 & 0x7F
            if ln == 126:
                ln = struct.unpack(">H", self._read_exact(2))[0]
            elif ln == 127:
                ln = struct.unpack(">Q", self._read_exact(8))[0]
            if b1 & 0x80:
                mask = self._read_exact(4)
                data = bytes(c ^ mask[i % 4]
                             for i, c in enumerate(self._read_exact(ln)))
            else:
                data = self._read_exact(ln)
            if opcode == 9:                      # ping -> pong
                self._send_frame(0xA, data)
                continue
            if opcode == 8:
                raise ConnectionError("server closed websocket")
            payload += data
            if fin:
                return payload.decode()

    def rpc(self, method, params=None):
        self._id += 1
        self._send_frame(0x1, json.dumps(
            {"jsonrpc": "2.0", "id": self._id, "method": method,
             "params": params or []}).encode())
        while True:
            msg = json.loads(self._recv_message())
            if msg.get("id") == self._id:
                if "error" in msg:
                    raise RuntimeError(f"{method}: {msg['error']}")
                return msg.get("result")
            # else: subscription notification, ignore in prototype

    def close(self):
        try:
            self._send_frame(0x8, b"")
            self.sock.close()
        except OSError:
            pass


# ------------------------------------------------------------ xxhash64 -----
_MASK = (1 << 64) - 1
_P1, _P2, _P3, _P4, _P5 = (11400714785074694791, 14029467366897019727,
                           1609587929392839161, 9650029242287828579,
                           2870177450012600261)


def _rol(x, r):
    return ((x << r) | (x >> (64 - r))) & _MASK


def xxh64(data: bytes, seed: int = 0) -> int:
    n = len(data)
    if n >= 32:
        v = [(seed + _P1 + _P2) & _MASK, (seed + _P2) & _MASK,
             seed & _MASK, (seed - _P1) & _MASK]
        i = 0
        while i + 32 <= n:
            for j in range(4):
                lane = int.from_bytes(data[i + j * 8:i + j * 8 + 8], "little")
                v[j] = (_rol((v[j] + lane * _P2) & _MASK, 31) * _P1) & _MASK
            i += 32
        h = (_rol(v[0], 1) + _rol(v[1], 7) + _rol(v[2], 12) + _rol(v[3], 18)) & _MASK
        for j in range(4):
            h ^= (_rol((v[j] * _P2) & _MASK, 31) * _P1) & _MASK
            h = (h * _P1 + _P4) & _MASK
    else:
        h = (seed + _P5) & _MASK
        i = 0
    h = (h + n) & _MASK
    while i + 8 <= n:
        k = int.from_bytes(data[i:i + 8], "little")
        h ^= (_rol((k * _P2) & _MASK, 31) * _P1) & _MASK
        h = (_rol(h, 27) * _P1 + _P4) & _MASK
        i += 8
    if i + 4 <= n:
        h ^= (int.from_bytes(data[i:i + 4], "little") * _P1) & _MASK
        h = (_rol(h, 23) * _P2 + _P3) & _MASK
        i += 4
    while i < n:
        h ^= (data[i] * _P5) & _MASK
        h = (_rol(h, 11) * _P1) & _MASK
        i += 1
    h ^= h >> 33
    h = (h * _P2) & _MASK
    h ^= h >> 29
    h = (h * _P3) & _MASK
    h ^= h >> 32
    return h & _MASK


def twox128(data: bytes) -> bytes:
    return (xxh64(data, 0).to_bytes(8, "little")
            + xxh64(data, 1).to_bytes(8, "little"))


def storage_key(module: str, item: str) -> str:
    return "0x" + (twox128(module.encode()) + twox128(item.encode())).hex()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--endpoint",
                    default="wss://entrypoint-finney.opentensor.ai:443")
    args = ap.parse_args()
    ws = WSClient(args.endpoint)
    try:
        health = ws.rpc("system_health")
        header = ws.rpc("chain_getHeader")
        version = ws.rpc("system_version")
        chain = ws.rpc("system_chain")
        block = int(header["number"], 16)
        # SubtensorModule::TotalNetworks is a u16 in plain storage.
        raw_total = ws.rpc("state_getStorage",
                           [storage_key("SubtensorModule", "TotalNetworks")])
        total_networks = (int.from_bytes(bytes.fromhex(raw_total[2:]),
                                         "little")
                          if raw_total else None)
        print(json.dumps({
            "endpoint": args.endpoint,
            "chain": chain,
            "node_version": version,
            "best_block": block,
            "peers": health.get("peers"),
            "is_syncing": health.get("isSyncing"),
            "should_have_peers": health.get("shouldHavePeers"),
            "total_networks": total_networks,
        }, indent=2))
    finally:
        ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
