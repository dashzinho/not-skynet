"""1 Dec 2026: "stage and app over their idle memory budget" was carried for three nights on samples from 24-25 Nov
(the stage leak and a heavy app, both gone since; idle the stage sits near 700 MB, the app near 120). The health
report said nothing when every part was within budget, so the review could never close it. Now it says so, says
when there was nothing to judge, and dates the last sample over budget."""
import datetime as dt, json, os, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    tmp = tempfile.mkdtemp(prefix="assistant-idle-")
    os.environ["NOTSKYNET_HOME"] = tmp
    sys.path.insert(0, os.path.join(ROOT, "app", "core", "engine", "settings"))
    import importlib, notskynet_paths
    importlib.reload(notskynet_paths)
    import selfreport as S
    importlib.reload(S)
    logs = os.path.join(tmp, "state", "logs"); os.makedirs(logs, exist_ok=True)
    since = dt.datetime.now() - dt.timedelta(days=1)
    path = os.path.join(logs, "parts.jsonl")
    write = lambda rows: open(path, "w", encoding="utf-8").write("\n".join(json.dumps(r) for r in rows) + "\n")
    now = int(time.time())

    write([{"t": now, "idle": False, "parts": {"stage": {"mb": 1300, "cpu": 5}}}])
    text = "\n".join(S.parts_lines(since))
    check("no idle samples is said, not left silent", "no samples" in text, text)

    write([{"t": now - 600 * i, "idle": True, "parts": {"stage": {"mb": 700, "cpu": 2}, "app": {"mb": 120, "cpu": 1}}} for i in range(5)])
    text = "\n".join(S.parts_lines(since))
    check("every part within its idle budget is said, so an old open item can be closed", "every part within its idle budget (5 idle samples)" in text, text)

    write([{"t": now - 60, "idle": True, "parts": {"stage": {"mb": 1300, "cpu": 2}}, "over": ["stage"]}])
    text = "\n".join(S.parts_lines(since))
    check("a part over budget is dated by its last sample", "stage (1 samples, last " in text and "within" not in text, text)
