"""One fresh thread per attempt. Keep cumulative snapshots, never sum notifications."""
from pstack_protocol import require

COUNTERS = ("totalTokens", "inputTokens", "cachedInputTokens", "outputTokens", "reasoningOutputTokens")
MILLION = 1_000_000


def validate_prices(plan):
    budget = plan.setdefault("budget", {})
    prices = plan.setdefault("prices", {})
    require(isinstance(budget, dict) and budget.keys() <= {"tokens", "usd_micros"}
            and all(type(v) is int and 0 < v <= 10**15 for v in budget.values()), "invalid budget")
    require(isinstance(prices, dict) and ("usd_micros" not in budget or prices), "missing model prices")
    for model, rates in prices.items():
        require(model.strip() and model.isprintable() and isinstance(rates, dict)
                and {"input", "cached", "output"} <= rates.keys() <= {"input", "cached", "output", "write"}
                and all(type(v) is int and 0 <= v <= 10**12 for v in rates.values()),
                "expected model rates in integer micro-USD per million tokens")


def observe(attempt, usage, prices):
    total = usage.get("total") if isinstance(usage, dict) else None
    if not isinstance(total, dict):
        attempt["uncertain"] = True
        return
    counts = {k: total.get(k) for k in COUNTERS}
    counts["cacheWriteInputTokens"] = total.get("cacheWriteInputTokens", 0)
    if not all(type(v) is int and 0 <= v < 2**63 for v in counts.values()):
        attempt["uncertain"] = True
        return
    incoming, cached, writes = (counts[k] for k in ("inputTokens", "cachedInputTokens", "cacheWriteInputTokens"))
    output = counts["outputTokens"]
    if (cached + writes > incoming or counts["reasoningOutputTokens"] > output
            or counts["totalTokens"] != incoming + output or not counts["totalTokens"]):
        attempt["uncertain"] = True
        return
    previous = attempt.get("usage")
    if previous:
        if all(v <= previous[k] for k, v in counts.items()):
            return  # duplicate or older snapshot
        if any(v < previous[k] for k, v in counts.items()):
            attempt["uncertain"] = True
            return
    attempt["usage"] = counts
    rates = prices.get(attempt["model"])
    if not rates or (writes and "write" not in rates):
        attempt["estimated_usd_micros"] = None
        return
    cost = ((incoming - cached - writes) * rates["input"] + cached * rates["cached"]
            + writes * rates.get("write", 0) + output * rates["output"])
    attempt["estimated_usd_micros"] = (cost + MILLION - 1) // MILLION


def totals(attempts, budget):
    tokens = cost = unknown = unpriced = active = 0
    for item in attempts:
        usage = item.get("usage")
        running = item["status"] == "running"
        active += running
        if usage:
            tokens += usage["totalTokens"]
        estimate = item.get("estimated_usd_micros")
        if estimate is not None:
            cost += estimate
        if item.get("uncertain") or (not running and (not usage or not item.get("complete_usage"))):
            unknown += 1
        elif estimate is None and (usage or not running):
            unpriced += 1
    spent = {"tokens": tokens, "usd_micros": cost}
    remaining = {}
    stop = None
    for key, limit in budget.items():
        uncertain = unknown or (key == "usd_micros" and unpriced)
        remaining[key] = None if uncertain else max(0, limit - spent[key])
        if uncertain or spent[key] >= limit:
            stop = f"{key} budget " + ("unknown" if uncertain else "exhausted")
    return {"observed_tokens": tokens, "tokens": None if unknown or active else tokens,
            "estimated_usd_micros": None if unknown or unpriced or active else cost,
            "known_estimate_usd_micros": cost, "unknown_attempts": unknown,
            "unpriced_attempts": unpriced, "in_flight": active, "remaining": remaining, "stop": stop}


def usage_report(state):
    return totals((a for row in state["tasks"].values() for a in row["attempts"]), state.get("budget", {}))
