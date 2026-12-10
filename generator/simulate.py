"""Simulated IoT telemetry generator (a simulation, not real devices)."""
import json
import random
import uuid
from datetime import datetime, timedelta, timezone

# metric -> (unit, normal mean, normal std dev)
METRICS = {
    "temperature": ("C", 60.0, 5.0),
    "vibration": ("mm_s", 4.0, 1.0),
    "pressure": ("bar", 6.0, 0.5),
}
SITES = ["kolkata-plant", "pune-plant", "chennai-plant"]
FIRMWARE = ["1.0.3", "1.1.0", "2.0.1"]


def iso(ts):
    return ts.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def make_devices(n=20, seed=42):
    rng = random.Random(seed)
    return [
        {"device_id": f"dev-{i:03d}", "site": SITES[i % len(SITES)], "firmware": rng.choice(FIRMWARE)}
        for i in range(1, n + 1)
    ]


def make_event(device, metric, ts, rng, include_battery=False):
    unit, mean, std = METRICS[metric]
    event = {
        "event_id": str(uuid.UUID(int=rng.getrandbits(128))),
        "device_id": device["device_id"],
        "site": device["site"],
        "metric": metric,
        "value": round(rng.gauss(mean, std), 2),
        "unit": unit,
        "event_time": iso(ts),
        "firmware": device["firmware"],
    }
    if include_battery:  # schema drift: new field appears mid-run
        event["battery_pct"] = rng.randint(20, 100)
    return event


def generate_batch(devices, batch_no, minute_start, rng,
                   dup_rate=0.02, late_rate=0.05, bad_rate=0.01,
                   spike_device="dev-007", spike_batches=(5, 6, 7),
                   battery_from_batch=10):
    """One simulated minute of readings: one event per device per metric."""
    events = []
    for d in devices:
        for metric in METRICS:
            ts = minute_start + timedelta(seconds=rng.randint(0, 59))
            e = make_event(d, metric, ts, rng, include_battery=batch_no >= battery_from_batch)
            r = rng.random()
            if r < late_rate:  # late arrival: event happened 2-20 min ago
                e["event_time"] = iso(minute_start - timedelta(minutes=rng.randint(2, 20)))
            elif r < late_rate + bad_rate:  # bad reading
                e["value"] = rng.choice([None, -999])
            if d["device_id"] == spike_device and metric == "temperature" and batch_no in spike_batches:
                e["value"] = 100.0  # real anomaly (ground truth)
            events.append(e)
    n_dup = max(1, round(len(events) * dup_rate))
    events += [dict(e) for e in rng.sample(events, n_dup)]  # duplicates, same event_id
    rng.shuffle(events)  # out of order within the file
    return events


def to_json_lines(events):
    return "\n".join(json.dumps(e) for e in events) + "\n"