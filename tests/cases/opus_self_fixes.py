"""23 Nov 2026: every change Assistant makes to his own code, abilities, skills or instructions is done by a subagent on
model "opus"; the voice or scheduled session only coordinates. The seed's instructions and self-improve skill say so."""
import io, os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def text(rel):
    with io.open(os.path.join(ROOT, *rel.split("/")), encoding="utf-8") as f:
        return f.read()


def run(check):
    ins = text("starter/brain/instructions.md")
    dev = ins.split("DEVELOPING YOURSELF", 1)[-1]
    check("DEVELOPING YOURSELF delegates self-edits to an opus subagent",
          'model "opus"' in dev and "subagent" in dev and "only coordinates" in dev, dev[:300])
    sk = text("starter/brain/skills/self-improve/SKILL.md")
    check("self-improve skill delegates edits to an opus subagent",
          "## Opus does the edits" in sk and 'model "opus"' in sk and "only coordinates" in sk, sk[:300])
    check("the opus rule comes before the steps that edit",
          0 <= sk.find("## Opus does the edits") < sk.find("## 2b. Without code"), "")
