---
name: make-bot-ui
description: "Build a local webhook UI with a server-side secret and optional private network access."
---

Invoke explicitly with `$pstack:make-bot-ui`.

Work directly and sequentially by default. Never delegate unless the user explicitly requests agents for this task and the session allows it. Before any delegation read [the Codex protocol](../../CODEX.md). Inherit model and effort. Use only exposed tools. Stay within requested writes and sandbox permissions. External writes, commits, installs and destructive actions need specific authorization.

Check the requested project, working directory and applicable AGENTS.md rules. Keep read-only work in chat. Resolve resources from this loaded SKILL.md and sibling skills as `../<name>/SKILL.md`, including the `principle-` prefix for principles. Quote absolute tool paths and run from the target project. Never edit the installed plugin or start another CLI as a fallback.

Before each authorized new commit, including commit-and-push, read and follow [deslop](../deslop/SKILL.md) here. Review the exact patch, clean only safe in-scope code and verify the final candidate. Stop on failure or drift. Never edit or create a commit for review-only or push-only requests.

# Local webhook UI

Establish the user's target webhook contract, allowed actions, fields and expected response. Use a local stub when no approved endpoint exists. Treat incoming JSON as untrusted data.

1. Build a small page with explicit action buttons and visible pending, success and error states. Keep secrets and endpoint URLs out of browser code, chat, version control and logs. Read them on the server from a user-provisioned environment variable or approved secret store.
2. Bind to loopback by default. Restrict origin, authenticate users, check CSRF and validate the body against an allowlist. Never proxy arbitrary destinations. Send JSON to the fixed HTTPS endpoint with its documented authentication, an eight-second timeout and no automatic retries. Show failures and support deliberate retry with idempotency keys.
3. Test against a fake receiver including malformed input, timeout and duplicate clicks. Send one harmless live probe only with authorization. Report which endpoint type was tested.
4. For requested private access, use an existing authenticated private network and scope the listener and firewall to it. Check local and peer reachability before claiming success. Never install network software, publish the page or change host access without explicit permission.
