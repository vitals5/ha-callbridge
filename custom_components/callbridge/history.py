from time import time


def prune(data):
    cutoff = time() - data["settings"]["retention_days"] * 86400
    data["history"] = [row for row in data["history"][-500:] if row["time"] > cutoff]


def diagnostics(data):
    prune(data)
    return {
        "device_count": len(data["devices"]),
        "calls": [
            {k: r[k] for k in ("tier", "wake_ms", "result", "rtt_ms", "codec")}
            for r in data["history"]
        ],
    }
