"""The source of the app, the harnesses and the brain as one text, for the cases that check a behaviour is wired in."""
import glob, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def app_source():
    files = glob.glob(os.path.join(ROOT, "app", "**", "*.js"), recursive=True)
    return "\n".join(open(f, encoding="utf-8").read() for f in files if "node_modules" not in f)
