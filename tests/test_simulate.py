import random
from collections import Counter
from datetime import datetime, timezone
from generator.simulate import make_devices, generate_batch

START = datetime(2026, 12, 10, 9, 0, tzinfo=timezone.utc)
REQUIRED = {"event_id", "device_id", "site", "metric", "value", "unit", "event_time", "firmware"}

def batch(no, seed=1):
    return generate_batch(make_devices(), no, START, random.Random(seed))

def test_every_event_has_required_fields():
    assert all(REQUIRED <= set(e) for e in batch(0))

def test_batch_size_includes_one_duplicate():
    events = batch(0)
    assert len(events) == 61
    assert max(Counter(e["event_id"] for e in events).values()) >= 2

def test_battery_field_appears_only_from_batch_10():
    assert not any("battery_pct" in e for e in batch(9))
    assert all("battery_pct" in e for e in batch(10))

def test_spike_injected_on_dev_007():
    assert any(e["device_id"] == "dev-007" and e["metric"] == "temperature"
               and e["value"] == 100.0 for e in batch(5))

def test_same_seed_gives_same_data():
    assert batch(3, seed=42) == batch(3, seed=42)