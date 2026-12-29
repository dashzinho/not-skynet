"""17 Dec 2026: the self-test had failed on GitHub at every push for a week, always at the same check: an unattended
run writing the record was refused, but by the change gate ("the raw record is never edited"), not by the guard for
runs nobody attends. On that machine the temporary folder is named the short way (a user folder written as eight letters, a tilde and a digit): the
guard made the written path real (the long name) and compared it with the instance's folders as they were given
(the short one), so nothing was "under" them. The same holds for any instance folder reached by another name (a
junction, a short name, a link): for such an instance the unattended guard did not see writes to the record, to the
hooks' own settings or to the app's list of work, and only the other gates stood.

Here: an instance folder reached through a junction, the hooks run as the harness runs them."""
import json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MARKS = ("NOTSKYNET_UNATTENDED", "NOTSKYNET_WALL", "NOTSKYNET_SELF", "NOTSKYNET_WORKER", "NOTSKYNET_DISPLAY_DIR", "NOTSKYNET_KEY", "NOTSKYNET_SIGN_PUB")


def run(check):
    real = tempfile.mkdtemp(prefix="assistant-realhome-")
    alias = real + "-alias"
    made = subprocess.run(["cmd", "/c", "mklink", "/J", alias, real], capture_output=True, text=True)
    if made.returncode or not os.path.isdir(alias):
        check("an instance folder can be reached by another name here (a junction)", False, (made.stderr or made.stdout)[-200:]); return
    try:
        base = {k: v for k, v in os.environ.items() if k not in MARKS}
        base.update(ASSISTANT="1", NOTSKYNET_HOME=alias, PYTHONPATH=os.path.join(ROOT, "app", "core", "engine", "settings"), NOTSKYNET_UNATTENDED="1")

        def hook(payload):
            r = subprocess.run([sys.executable, os.path.join(ROOT, "app", "core", "engine", "guard", "guard.py")], input=json.dumps(payload), capture_output=True, text=True,
                               encoding="utf-8", errors="replace", env=base, cwd=alias, timeout=60)
            try:
                return "deny: " + json.loads(r.stdout)["hookSpecificOutput"]["permissionDecisionReason"]
            except Exception:
                return "allow" + (" !" + r.stderr[-200:] if r.stderr.strip() else "")

        where = subprocess.run([sys.executable, "-c", "import json, notskynet_paths as P; print(json.dumps([P.RAW, P.data('work.json'), P.data('queue.json'), P.data('run')]))"],
                               capture_output=True, text=True, env=base, cwd=alias).stdout.strip()
        raw, work, queue, runs = json.loads(where)
        Wr = lambda p: {"tool_name": "Write", "tool_input": {"file_path": p.replace(chr(92), "/"), "content": "x"}}
        for label, p in (("the record", os.path.join(raw, "2026-12-10.jsonl")), ("the app's list of work", work), ("the queue", queue),
                         ("the hooks' own settings", os.path.join(runs, "routine-guards.json"))):
            for how, path in (("by the name it was given", p), ("by its real name", p.replace(alias, real))):
                res = hook(Wr(path))
                check(f"an unattended run is refused {label}, {how}, by the guard for such runs", res.startswith("deny: This ") and "Nobody attends this run" in res, res[:90])
    finally:
        try:
            os.rmdir(alias)                                  # the junction only: what it points at is left alone
        except OSError:
            pass
