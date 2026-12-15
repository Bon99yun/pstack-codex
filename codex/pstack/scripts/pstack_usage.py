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
    for task in plan["tasks"]:
        for key in ("tokens", "usd_micros"):
            field = "reserve_" + key
            if field in task:
                require(key in budget and type(task[field]) is int and 0 < task[field] <= budget[key],
                        f"{field} requires a matching budget and a positive integer within it")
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


def settlement(attempt):
    """A crash after dispatch may have incurred usage even before the first notification."""
    if attempt["status"] == "running":
        return "in_flight"
    if attempt.get("submitted") is False:
        return "released"
    if attempt.get("usage") and attempt.get("complete_usage") and not attempt.get("uncertain"):
        return "settled"
    return "unknown"


def totals(attempts, budget):
    tokens = cost = unknown = unpriced = active = 0
    outstanding = dict.fromkeys(budget, 0)
    tracked = False
    for item in attempts:
        usage = item.get("usage")
        status = settlement(item)
        running = status == "in_flight"
        active += running
        used = usage["totalTokens"] if usage else 0
        tokens += used
        estimate = item.get("estimated_usd_micros")
        cost += estimate or 0
        if item.get("uncertain") or status == "unknown":
            unknown += 1
        elif estimate is None and (usage or status == "settled"):
            unpriced += 1
        # A cumulative snapshot consumes the hold, never add the full hold to
        # the same tokens. A missing final keeps the unreported portion locked.
        reservation = item.get("reservation", {})
        tracked |= bool(reservation)
        for key, amount in reservation.items():
            if key in budget and (running or status == "unknown"
                                  or (key == "usd_micros" and estimate is None and status != "released")):
                observed = used if key == "tokens" else (estimate or 0)
                outstanding[key] += max(0, amount - observed)
    spent = {"tokens": tokens, "usd_micros": cost}
    remaining = {}
    stop = None
    for key, limit in budget.items():
        uncertain = unknown or (key == "usd_micros" and unpriced)
        left = limit - spent[key] - outstanding[key]
        remaining[key] = None if uncertain else max(0, left)
        if uncertain or spent[key] >= limit or left < 0:
            stop = f"{key} budget " + ("unknown" if uncertain else "exhausted")
    report = {"observed_tokens": tokens, "tokens": None if unknown or active else tokens,
              "estimated_usd_micros": None if unknown or unpriced or active else cost,
              "known_estimate_usd_micros": cost, "unknown_attempts": unknown,
              "unpriced_attempts": unpriced, "in_flight": active, "remaining": remaining, "stop": stop}
    if tracked:
        report.update(reserved=outstanding, over_budget={k: max(0, spent[k] - v) for k, v in budget.items()})
    return report


def usage_report(state):
    return totals((a for row in state["tasks"].values() for a in row["attempts"]), state.get("budget", {}))


def reservation_for(task, usage):
    if usage["stop"]:
        return None
    hold = {}
    for key, remaining in usage["remaining"].items():
        # Without a per-attempt estimate the only safe default is exclusive
        # access to the remaining allowance. Existing plans need no new keys.
        amount = task.get("reserve_" + key, remaining)
        if remaining is None or not amount or amount > remaining:
            return None
        hold[key] = amount
    return hold


def validate_ledger(state):
    """Accept pre-reservation attempts. Reject inconsistent holds before any resume."""
    for row in state["tasks"].values():
        for item in row["attempts"]:
            if "reservation" not in item and "submitted" not in item:
                continue
            hold = item.get("reservation")
            require(isinstance(hold, dict) and hold.keys() == state["budget"].keys()
                    and all(type(v) is int and 0 < v <= state["budget"][k] for k, v in hold.items())
                    and type(item.get("submitted")) is bool, "invalid attempt reservation")
            if not item["submitted"]:
                require(not (item.get("usage") or item.get("turn_id") or item.get("complete_usage")
                        or item.get("estimated_usd_micros") is not None
                        or item["status"] in {"succeeded", "issues", "blocked"}),
                        "unsubmitted attempt contains model evidence")
