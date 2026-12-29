"""21 Nov 2026: what every call of a voice session carries. Measured: 15 tool definitions of 130k characters (~32k tokens)
re-read on every step, of which Artifact (59k), SendFeedback, ScheduleWakeup, ReportFindings and ListAgents were used
once or never in 123 sessions; and the Headroom proxy, which removed 2.6% of the tokens but made one call in ten a
second or more slower. A session leaves those tools out, talks to Claude directly unless settings ask for the proxy,
and refreshes before the prompt cache runs out in a pause."""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    src = open(os.path.join(ROOT, "app", "features", "models", "claude-code", "index.js"), encoding="utf-8").read()
    line = src.split("const UNUSED_TOOLS = [")[1].split("]")[0] if "const UNUSED_TOOLS = [" in src else ""
    tools = {t.strip().strip("'\"") for t in line.split(",") if t.strip()}
    check("tools a voice session never uses are left out of every call",
          {"Artifact", "SendFeedback", "ScheduleWakeup", "ReportFindings", "ListAgents", "AskUserQuestion", "Workflow",
           # (14 Dec 2026: the built-ins the week before never called once, their definitions loaded for nothing)
           "CronCreate", "CronDelete", "CronList", "DesignSync", "EnterWorktree", "ExitWorktree", "NotebookEdit", "PushNotification",
           "RemoteTrigger", "McpTaskCheck"} <= tools
          and "'--disallowedTools', [...UNUSED_TOOLS, ...off.map(" in src, str(sorted(tools)))
    check("...but never the ones he relies on", not ({"Bash", "PowerShell", "Read", "Edit", "Write", "Agent", "Skill", "ToolSearch"} & tools), "")
    check("the Headroom proxy only when settings ask for it", "const useProxy = () => opts().proxy === true;" in src
          and "!direct && useProxy()" in src, "")
    check("a session's start-up time is logged (the prompt, or the 20 s fallback)",
          "claude prompt after" in src and "20 s fallback" in src, "")
