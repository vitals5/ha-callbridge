DOMAIN = "callbridge"
BASE = "/api/callbridge"
DEFAULTS = dict(
    language="auto",
    codec="opus",
    jitter_ms=80,
    retention_days=30,
    relay_base_url="",
    max_duration_s=300,
    max_calls=3,
)
