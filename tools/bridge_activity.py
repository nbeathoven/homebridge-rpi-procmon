"""Compare Linux TCP receive counters across Homebridge child bridges."""

import argparse
import re
import subprocess
import time
from datetime import datetime


def connections(output, ports):
    """Parse ss header/detail pairs. Keep concurrent sockets to one peer separate."""
    current = None
    for line in output.splitlines():
        if not line.strip():
            continue
        if not line[0].isspace():
            current = None
            fields = line.split()
            if len(fields) < 4:
                continue
            local, remote = fields[2:4]
            port = int(local.rsplit(":", 1)[1])
            if port in ports:
                host, source = remote.rsplit(":", 1)
                # The kernel cookie distinguishes a reconnect reusing the same ports.
                cookie = next((f for f in fields if f.startswith("sk:")), "")
                current = (port, host, source, local, cookie)
        elif current:
            counters = dict(re.findall(r"\b(bytes_received|lastrcv):(\d+)", line))
            yield current, {name: int(value) for name, value in counters.items()}
            current = None


def snapshot(ports):
    output = subprocess.check_output(
        ["ss", "-Htine", "state", "established"], text=True
    )
    return dict(connections(output, ports))


def change(before, after, key):
    if key not in after:
        return "closed"
    if key not in before:
        return "new"
    start = before[key].get("bytes_received")
    end = after[key].get("bytes_received")
    if start is None or end is None or end < start:
        return "unknown"
    return str(end - start)


def report(before, after, ports, show_peers):
    aliases = {}
    print("port peer received_bytes_delta last_receive_age")
    for port in sorted(set(ports)):
        keys = sorted(k for k in before.keys() | after.keys() if k[0] == port)
        if not keys:
            print(port, "no established connections in either sample")
        for key in keys:
            host = key[1]
            alias = aliases.setdefault(host, f"peer-{len(aliases) + 1}")
            age = after.get(key, {}).get("lastrcv")
            print(port, host if show_peers else alias, change(before, after, key),
                  "unknown" if age is None else f"{age / 1000:.1f}s")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ports", type=int, nargs="+", help="child bridge TCP ports")
    parser.add_argument("--seconds", type=int, default=75, help="sample interval")
    parser.add_argument("--show-peers", action="store_true", help="show private addresses")
    args = parser.parse_args()
    if args.seconds < 1 or any(not 1 <= port <= 65535 for port in args.ports):
        parser.error("use a positive interval and ports from 1 to 65535")

    print("First sample", datetime.now().astimezone().isoformat(), flush=True)
    before = snapshot(args.ports)
    time.sleep(args.seconds)
    after = snapshot(args.ports)
    print("Second sample", datetime.now().astimezone().isoformat())
    report(before, after, args.ports, args.show_peers)


if __name__ == "__main__":
    main()
