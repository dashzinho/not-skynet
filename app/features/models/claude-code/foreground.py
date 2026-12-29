"""PreToolUse hook of the conversation's own session, on the tool that starts a helper (Agent, once named Task).

14 Dec 2026: in the week before, 7 of 29 helpers were started in the foreground, and the conversation was held until
each of them returned: nothing he said in that time was answered. A helper the conversation itself starts without
run_in_background: true is sent back once, with the way to start it. Nothing else is touched: a helper's own helper
(the event carries agent_id only inside a subagent, as engine/guard/guard.py reads it), every other tool, a run nobody attends
(mind/side.js is given other settings).

26 Dec 2026: "I literally cannot use him anymore until he is finished." That long work is handed over was only asked of
him. So once an answer has taken STEPS steps and SECONDS seconds, the next step of the work itself is sent back too: it
goes to a helper with what is known, and they can talk to him. Counted in the session's own record; not for what
nobody is waiting for (a scheduled task, the end of a background job).

This hook only ever adds a refusal of that one call, and a fault in it refuses nothing (unlike the guard, which
refuses what it cannot check): a broken hook here must not stop every helper."""
import datetime, json, os, sys

SAYS = ("Started like this, the helper would hold the conversation until it returns: nothing they say meanwhile would be answered. "
        "Make the same call again with run_in_background: true, and tell them in one short sentence that it is being looked into; "
        "its result comes to you when it is done.")

STEPS, SECONDS = 4, 15
OVER = ("This has become long work, and they cannot talk to you while you do it. Do not go on with it yourself: hand the rest over now (the Agent tool "
        "with run_in_background: true; one already at work on it gets it with SendMessage), with everything you know so far, what they asked and what done "
        "looks like. Then say in one short sentence that it is being done, and end your turn. Its result comes to you.")


def long_already(path):
    """Has the answer in progress taken its steps and its seconds? Read from the end of the session's record."""
    with open(path, "rb") as f:
        f.seek(0, 2); f.seek(max(0, f.tell() - 1500000)); lines = f.read().decode("utf-8", "replace").splitlines()
    steps = set()
    for l in reversed(lines):
        try:
            o = json.loads(l)
        except ValueError:
            continue
        c = (o.get("message") or {}).get("content") if isinstance(o, dict) and not o.get("isSidechain") else None
        if o.get("type") == "assistant" and isinstance(c, list):
            steps |= {x.get("id") for x in c if isinstance(x, dict) and x.get("type") == "tool_use" and x.get("name") != "ToolSearch"}
        elif o.get("type") == "user" and c and not o.get("isMeta") and not (isinstance(c, list) and any(isinstance(x, dict) and x.get("type") == "tool_result" for x in c)):
            text = c if isinstance(c, str) else " ".join(str(x.get("text") or "") for x in c if isinstance(x, dict))
            if "[Scheduled task" in text or "<task-notification>" in text:
                return False
            asked = datetime.datetime.fromisoformat(str(o.get("timestamp")).replace("Z", "+00:00"))
            return len(steps) > STEPS and (datetime.datetime.now(datetime.timezone.utc) - asked).total_seconds() > SECONDS      # (the step asked about is in the record already)
    return False


def main():
    if os.environ.get("ASSISTANT") != "1":
        return
    d = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace"))      # (UTF-8, read as bytes: engine/guard/guard_io.py)
    if not isinstance(d, dict) or d.get("agent_id"):
        return
    if d.get("tool_name") not in ("Agent", "Task"):
        if long_already(str(d.get("transcript_path") or "")):
            sys.stdout.write(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": OVER}}))
        return
    inp = d.get("tool_input")
    if not isinstance(inp, dict) or inp.get("run_in_background") is True or str(inp.get("run_in_background")).strip().lower() == "true":
        return
    sys.stdout.write(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": SAYS}}))


try:
    main()
except Exception:
    pass
sys.exit(0)
