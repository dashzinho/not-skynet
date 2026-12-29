"""Memory questions the brain must keep answering. BRAIN_HOME/checks.jsonl, one per line: {"q": ..., "expect": text or
[texts, any of which will do]}. A question passes when an expected text is in what the search brings back for it."""
import json

from . import store
from .search import ready, search, words


def load():
    path = store.home() / "checks.jsonl"
    out = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines() if path.exists() else []:
        try:
            c = json.loads(line)
            if isinstance(c["q"], str) and c["expect"]:
                out.append(c)
        except (ValueError, KeyError, TypeError):       # (a damaged line stops nothing)
            continue
    return out


def after(asked, old, now):
    """The questions, now that a line is no longer true: one that wants to hear what only the old line said is as wrong as
    that was, and would keep the wrong answer alive."""
    out, was, now = [], old.lower(), now.lower()
    for c in asked:
        wants, its = c["expect"] if isinstance(c["expect"], list) else [c["expect"]], set(words(c["q"]))
        # (a single word may stand there by chance: then the question has to be about that line)
        gone = [e for e in wants if e.lower() in was and e.lower() not in now and (" " in e.strip() or 2 * len(its & set(words(old))) >= len(its))]
        left = [e for e in wants if e not in gone]
        out += [c] if not gone else [{**c, "expect": left}] if left else []
    return out


def text(asked):
    return "".join(json.dumps(c, ensure_ascii=False) + "\n" for c in asked)


def passes(check, k=5, types=None, all_pages=None, items=None):
    expect = check["expect"] if isinstance(check["expect"], list) else [check["expect"]]
    found = "\n".join(f"{h['page']}\n{h['text']}" for h in search(check["q"], k, types, all_pages, items)).lower()
    return any(e.lower() in found for e in expect)


def run():
    items, all_checks = ready(store.pages()), load()
    return all_checks, [c for c in all_checks if not passes(c, items=items)]
