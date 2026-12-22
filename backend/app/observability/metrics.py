import threading
from collections import defaultdict

_LOCK = threading.Lock()
_ACTIVE_LIVE_SESSIONS = 0
_LIVE_QUEUE_DEPTH = 0
_ERRORS_BY_CODE: dict[str, int] = defaultdict(int)
_LLM_COST_BY_ORG: dict[str, float] = defaultdict(float)
_CAPTION_LATENCY_BUCKETS: tuple[int, ...] = (100, 250, 500, 1000, 2000, 4000, 8000, 16000)
_CAPTION_BUCKET_COUNTS: list[int] = [0] * len(_CAPTION_LATENCY_BUCKETS)
_CAPTION_LATENCY_COUNT = 0
_CAPTION_LATENCY_SUM = 0.0


def set_active_live_sessions(delta: int) -> None:
    global _ACTIVE_LIVE_SESSIONS
    with _LOCK:
        _ACTIVE_LIVE_SESSIONS = max(0, _ACTIVE_LIVE_SESSIONS + delta)


def set_live_queue_depth(depth: int) -> None:
    global _LIVE_QUEUE_DEPTH
    with _LOCK:
        _LIVE_QUEUE_DEPTH = max(0, depth)


def observe_caption_latency_ms(latency_ms: float) -> None:
    global _CAPTION_LATENCY_COUNT, _CAPTION_LATENCY_SUM
    with _LOCK:
        _CAPTION_LATENCY_COUNT += 1
        _CAPTION_LATENCY_SUM += max(0.0, latency_ms)
        for idx, bound in enumerate(_CAPTION_LATENCY_BUCKETS):
            if latency_ms <= bound:
                _CAPTION_BUCKET_COUNTS[idx] += 1


def inc_error(code: str) -> None:
    with _LOCK:
        _ERRORS_BY_CODE[code] += 1


def add_llm_cost(org_id: str, cost_usd: float) -> None:
    with _LOCK:
        _LLM_COST_BY_ORG[org_id] += max(0.0, cost_usd)


def render_prometheus_metrics() -> str:
    with _LOCK:
        lines = [
            "# HELP meetmind_live_sessions_active Active live WebSocket sessions",
            "# TYPE meetmind_live_sessions_active gauge",
            f"meetmind_live_sessions_active {_ACTIVE_LIVE_SESSIONS}",
            "# HELP meetmind_live_queue_depth Latest live frame queue depth",
            "# TYPE meetmind_live_queue_depth gauge",
            f"meetmind_live_queue_depth {_LIVE_QUEUE_DEPTH}",
            "# HELP meetmind_caption_latency_ms Live caption latency in milliseconds",
            "# TYPE meetmind_caption_latency_ms histogram",
        ]
        for bound, count in zip(_CAPTION_LATENCY_BUCKETS, _CAPTION_BUCKET_COUNTS, strict=True):
            lines.append(f'meetmind_caption_latency_ms_bucket{{le="{bound}"}} {count}')
        lines.append(f'meetmind_caption_latency_ms_bucket{{le="+Inf"}} {_CAPTION_LATENCY_COUNT}')
        lines.append(f"meetmind_caption_latency_ms_sum {_CAPTION_LATENCY_SUM:.2f}")
        lines.append(f"meetmind_caption_latency_ms_count {_CAPTION_LATENCY_COUNT}")
        lines.append("# HELP meetmind_errors_total Application error counts by code")
        lines.append("# TYPE meetmind_errors_total counter")
        for code, count in sorted(_ERRORS_BY_CODE.items()):
            lines.append(f'meetmind_errors_total{{code="{code}"}} {count}')
        lines.append("# HELP meetmind_llm_cost_usd_total Cumulative LLM cost in USD by org")
        lines.append("# TYPE meetmind_llm_cost_usd_total counter")
        for org_id, cost in sorted(_LLM_COST_BY_ORG.items()):
            lines.append(f'meetmind_llm_cost_usd_total{{org_id="{org_id}"}} {cost:.6f}')
        return "\n".join(lines) + "\n"
