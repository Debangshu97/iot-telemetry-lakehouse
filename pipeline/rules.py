RANGES = {"temperature": (-40, 150), "vibration": (0, 50), "pressure": (0, 20)}
THRESHOLDS = {"temperature": 85.0, "vibration": 9.0, "pressure": 8.5}


def dq_reason(event):
    """Same rules as silver: returns why a row is rejected, or None if it is valid."""
    if event.get("device_id") is None:
        return "missing_device_id"
    if event.get("event_time") is None:
        return "bad_event_time"
    if event.get("value") is None:
        return "null_value"
    value = float(event["value"])
    if value == -999:
        return "sentinel_-999"
    if event.get("metric") not in RANGES:
        return "unknown_metric"
    lo, hi = RANGES[event["metric"]]
    if not lo <= value <= hi:
        return "out_of_range"
    return None


def is_anomaly(metric, max_value):
    return max_value > THRESHOLDS[metric]