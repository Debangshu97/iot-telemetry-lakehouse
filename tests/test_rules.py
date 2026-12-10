from pipeline.rules import dq_reason, is_anomaly

GOOD = {"device_id": "dev-001", "event_time": "2026-12-10T09:00:00Z",
        "metric": "temperature", "value": 61.2}

def test_good_event_passes():
    assert dq_reason(GOOD) is None

def test_null_and_sentinel_are_rejected():
    assert dq_reason({**GOOD, "value": None}) == "null_value"
    assert dq_reason({**GOOD, "value": -999}) == "sentinel_-999"

def test_out_of_range_and_unknown_metric():
    assert dq_reason({**GOOD, "value": 500}) == "out_of_range"
    assert dq_reason({**GOOD, "metric": "humidity"}) == "unknown_metric"

def test_spike_is_valid_but_anomalous():
    assert dq_reason({**GOOD, "value": 100.0}) is None
    assert is_anomaly("temperature", 100.0)
    assert not is_anomaly("temperature", 70.0)