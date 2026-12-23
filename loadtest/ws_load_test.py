"""WebSocket load test. Run it from your computer against a local or deployed server.

  python loadtest/ws_load_test.py --url wss://your-api.onrender.com/ws/matches/demo --clients 50 --duration 120

Latency compares each event's server timestamp with your clock, so keep your clock synced.
The "fan-out spread" (first client to last client) does not depend on clocks at all.
"""
import argparse
import asyncio
import json
import time
from collections import defaultdict
from datetime import datetime

from websockets.asyncio.client import connect

arrivals = defaultdict(list)  # sequence -> time each steady client received it
latencies, recoveries = [], []
problems = {"missing": 0, "duplicate": 0, "out_of_order": 0}
connected = failed = 0


def check(last, seq):
    if last is None:
        return
    if seq == last:
        problems["duplicate"] += 1
    elif seq < last:
        problems["out_of_order"] += 1
    elif seq > last + 1:
        problems["missing"] += seq - last - 1


async def listen(ws, until, state, measure):
    while (left := until - time.time()) > 0:
        try:
            raw = await asyncio.wait_for(ws.recv(), timeout=left)
        except asyncio.TimeoutError:
            return
        now, event = time.time(), json.loads(raw)
        if event["type"] == "match_snapshot":
            state["last"] = event["sequence"]
            continue
        check(state["last"], event["sequence"])
        state["last"] = event["sequence"]
        age = now - datetime.fromisoformat(event["timestamp"]).timestamp()
        if measure and event["type"] == "ball_update":
            latencies.append(age)
            arrivals[event["sequence"]].append(now)
        if "resumed" in state and age < 2:  # first live event after coming back
            recoveries.append(now - state.pop("resumed"))


async def watch(args, deadline, flaky):
    global connected, failed
    state = {"last": None}
    try:
        ws = await connect(args.url, open_timeout=10)
    except Exception:
        failed += 1
        return
    connected += 1
    try:
        async with ws:
            await listen(ws, time.time() + args.leave_after if flaky else deadline, state, not flaky)
        if flaky and state["last"] is not None:  # drop off, miss some balls, come back with ?since=
            await asyncio.sleep(args.offline)
            state["resumed"] = time.time()
            async with await connect(f"{args.url}?since={state['last']}", open_timeout=10) as back:
                await listen(back, deadline, state, False)
    except Exception as err:
        print("client error:", type(err).__name__)


def pick(values, fraction):
    return sorted(values)[min(len(values) - 1, int(len(values) * fraction))] if values else float("nan")


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", required=True)
    parser.add_argument("--clients", type=int, default=50)
    parser.add_argument("--duration", type=int, default=120)
    parser.add_argument("--flaky", type=int, default=5, help="how many clients drop off and reconnect")
    parser.add_argument("--leave-after", type=int, default=30)
    parser.add_argument("--offline", type=int, default=10)
    args = parser.parse_args()
    deadline = time.time() + args.duration
    await asyncio.gather(*[watch(args, deadline, i < args.flaky) for i in range(args.clients)])

    spread = [max(t) - min(t) for t in arrivals.values() if len(t) > 1]
    print(f"\nConnected {connected}/{args.clients} (failed {failed})")
    print(f"Balls measured: {len(arrivals)} on {args.clients - args.flaky} steady clients")
    print(f"Latency ms  p50 {pick(latencies, .5) * 1000:.0f}  p95 {pick(latencies, .95) * 1000:.0f}  max {max(latencies, default=float('nan')) * 1000:.0f}")
    print(f"Fan-out spread ms  p95 {pick(spread, .95) * 1000:.0f}  max {max(spread, default=float('nan')) * 1000:.0f}")
    print(f"Problems: {problems}")
    print(f"Reconnect recovery s: {[round(r, 2) for r in recoveries]} ({len(recoveries)}/{args.flaky} recovered)")
    ok = latencies and max(latencies) < 1 and not any(problems.values()) and connected == args.clients
    print("RESULT:", "PASS" if ok else "CHECK THE NUMBERS ABOVE")


asyncio.run(main())
