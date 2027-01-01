"""PostToolUse hook on WebFetch: a site that turned the page reader away is said to be open another way, there and then.

Many sites answer a program with "403 Forbidden" and a person with the page. The helpers that met one tried other sites
or gave up, with the person's own browser among their tools: of 71 refusals in two weeks one led to it. "Too many
requests" is not this: that site is to be left alone for a while. A fault here says nothing and stops nothing."""
import json, re, sys

SAYS = ("This site turns away the page reader, not the person. Read the page in their own browser, now and without asking: the claude-in-chrome tools "
        "(ToolSearch loads them), a new tab, its text, then close that tab. Only this page and what the task needs, as a person would read it; a check that asks "
        "for a human, or a sign-in, is theirs: stop there and say so. Without those tools, or with no browser connected: say in your report that the site "
        "refused the reader and that a general-purpose helper with the browser can read it.")


def refused(d):
    r = d.get("tool_response")
    text = r if isinstance(r, str) else json.dumps(r if r is not None else "", ensure_ascii=False)
    # (the reader's own first words, or its code: never what stands further down on a page)
    return isinstance(r, dict) and r.get("code") in (401, 403) or bool(re.match(r"""[\s\[{"':,\w]{0,80}?The server returned HTTP 40[13]\b""", text))


if __name__ == "__main__":
    try:
        d = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace"))
        if d.get("tool_name") == "WebFetch" and refused(d):
            print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": SAYS}}))
    except Exception:
        pass
