"""22 Nov 2026: Assistant is going to be installed by other people, and the notes the app adds to requests assumed the
person is "he" ("[He said stop...]", "worth his attention", "On his screen"), while the seed instructions say "they".
Now every note the model reads takes the person's pronouns from profile.json ("pronouns": he / she), else "they",
and recaps label the person by first name. This keeps it that way."""
import json, os, re, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# the lines that build text for the model: none may say he/his/him on its own any more
MODEL_FACING = re.compile(r"(prefix\.push|sendSilently\(|sendRequest\(|permissionDecisionReason|raise AppError|\"next\":|ABILITIES \(|"
                          r"On .* screen: your pop-up|return `.* in \$\{cur\.app\}|His profile|recentTurns\()")
WORDS = re.compile(r"(?<![\w$.{'\"])(?:he|He|his|His|him|himself)\b(?![\w}'\"])")


def run(check):
    bad = []
    for rel in ("app/core/engine/plugs/abilities.js", "app/core/memory/record/index.js", "app/features/models/opencode/index.js", "app/core/mind/replies.js", "app/core/mind/requests.js",
                "app/core/engine/run/schedule.js", "app/features/screen/desktop.js", "app/features/screen/display.js", "app/core/engine/guard/guard.py", "app/features/abilities/apps/appkit.py"):
        for i, line in enumerate(open(os.path.join(ROOT, rel), encoding="utf-8"), 1):
            if MODEL_FACING.search(line) and WORDS.search(re.sub(r"#.*$|//.*$", "", line)):
                bad.append(f"{rel}:{i}")
    check("no text for the model assumes 'he' (it comes from the profile, else 'they')", not bad, ", ".join(bad[:8]))

    out = {}
    for pr in ("he/him", "she/her", "", "they"):
        home = tempfile.mkdtemp(prefix="assistant-pron-")
        os.makedirs(os.path.join(home, "config"))
        json.dump({"name": "Ana Silva", "pronouns": pr}, open(os.path.join(home, "config", "profile.json"), "w"))
        env = {**os.environ, "NOTSKYNET_HOME": home}
        js = subprocess.run(["node", "-e", "const w=require('./app/core/engine/settings/paths').person(); console.log(`${w.He} ${w.is} in Chrome; ${w.he} prefer${w.s} facts; ${w.label}`)"],
                            capture_output=True, text=True, cwd=ROOT, env=env, encoding="utf-8").stdout.strip()
        py = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, 'app/core/engine/settings'); import notskynet_paths as P; w = P.person(); print(f\"{w['He']} {w['is']} in Chrome; {w['he']} prefer{w['s']} facts\")"],
                            capture_output=True, text=True, cwd=ROOT, env=env, encoding="utf-8").stdout.strip()
        out[pr or "(none)"] = (js, py)
    check("pronouns from the profile, 'they' when none, with the verbs agreeing (app and Python parts alike)",
          out["he/him"] == ("He is in Chrome; he prefers facts; Ana", "He is in Chrome; he prefers facts")
          and out["she/her"][0].startswith("She is in Chrome; she prefers facts")
          and out["(none)"] == ("They are in Chrome; they prefer facts; Ana", "They are in Chrome; they prefer facts")
          and out["they"][1] == "They are in Chrome; they prefer facts", str(out))
