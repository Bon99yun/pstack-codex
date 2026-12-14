"""Separate supervised CLI processes when native JSONL omits child completion data."""
import json
from concurrent.futures import ThreadPoolExecutor

from live import HERE, MODEL, brief, measure, save, sha

SLICES = {
    "explorer": (("Mock checkout store.py: receive(14) credits the ledger twice, then fee(5) subtracts 5. "
                 "Trace the input. Report PASS, symbol called last and final balance."),
                 ["PASS", "fee", "23"]),
    "verifier": (("Mock receipt log r.txt has OK red, OK blue, FAIL red, OK blue, OK green. "
                 "Independently verify distinct successful colors. Report PASS, number of distinct OK "
                 "colors and number of duplicate OK rows beyond the first occurrence."),
                 ["PASS", "3", "1"]),
}


def child(role):
    task, expected = SLICES[role]
    template = (HERE / "pstack/agents" / f"pstack-{role}.toml").read_text()
    prompt = ("Apply this role in a fictional read-only simulation using the supplied data only. "
              "No tools or delegation.\n" + template + "\n" + task +
              " No changes or handoff. For machine collection return ONLY a JSON array of three strings "
              "in requested order, no labels, numbers as decimal digits only, no units.")
    return {**measure(role, prompt, expected, collect=True), "role": role, "prompt_sha256": sha(prompt.encode())}


def diagnose(folder):
    path = folder / "managed.json"
    if path.exists() or path.is_symlink():
        raise ValueError("diagnostic already reserved; review the existing record")
    state = {"mode": "managed-live", "model": MODEL, "effort": "low", "status": "reserved",
             "timeout_each": 90, "children": {}, "parent": None}
    save(path, state)
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = {role: pool.submit(child, role) for role in SLICES}
        for role, future in futures.items():
            state["children"][role] = future.result()
            save(path, state)
    children = list(state["children"].values())
    threads = {r.get("thread_sha256") for r in children}
    if None in threads or len(threads) != 2 or any(r["status"] != "pass" for r in children):
        state.update(status="blocked")
    else:
        payload = json.dumps({k: r["result"] for k, r in state["children"].items()}, sort_keys=True)
        prompt = brief("swarm", "You are the integrating parent. Two children finished independently. "
                       "Their validated records are explorer [status,last symbol,balance], verifier "
                       "[status,distinct count,duplicate count]. Data: " + payload +
                       ". Return the balance, distinct count and balance times distinct count minus "
                       "duplicate count as decimal strings only, no units or labels.")
        parent = measure("parent", prompt, ["23", "3", "68"], collect=True)
        state.update(parent=parent, handoff_sha256=sha(payload.encode()), prompt_sha256=sha(prompt.encode()),
                     status="pass" if parent["status"] == "pass" and parent.get("thread_sha256") not in threads
                     else "integration_failed")
    save(path, state)
    print("managed collaboration:", state["status"])
    return int(state["status"] != "pass")
