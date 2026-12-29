"""26 Dec 2026: a VS Code task or debug run asks once and then runs unasked while its definition is unchanged. What
they said yes to, and which folders the tool opened itself, is kept in vscode-opened.json. That file is a record of a
yes like the others: he may read it, and may not write, move or delete it (nor the .new file it is written through)."""
import os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    for d in ("app/core/engine/guard", "app/core/engine/settings"):
        sys.path.insert(0, os.path.join(ROOT, d))
    import guard_records as R
    f = "D:/made-up/.notskynet/state/apps/vscode-opened.json"
    check("an edit tool may not write the record", bool(R.tool_reason(f)), R.tool_reason(f))
    check("nor the file it is written through", bool(R.tool_reason(f + ".new")), R.tool_reason(f + ".new"))
    for what, cmd in (("a redirect into it", f'echo {{}} > "{f}"'), ("deleting it", f'rm "{f}"'), ("deleting it in PowerShell", f'Remove-Item "{f}"'),
                      ("moving another file over it", f'mv /tmp/x.json "{f}"'), ("writing the .new file", f'echo {{}} > "{f}.new"')):
        check(f"a command may not change it: {what}", bool(R.cmd_reason(cmd)), R.cmd_reason(cmd))
    check("reading it stays free", not R.cmd_reason(f'cat "{f}"'), R.cmd_reason(f'cat "{f}"'))
    check("the tool's own command is not held", not R.cmd_reason('python app/features/abilities/vscode/vscode.py task "build"'), "")
    check("another file of the app's state is not held", not R.tool_reason("D:/made-up/.notskynet/state/apps/vscode-notes.json"), "")
