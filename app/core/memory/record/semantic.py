"""Semantic search: finds passages by meaning ("that trouble with the boiler last spring" finds "plumber, hot water"),
with a small local embedding model on this PC (free and private). It switches itself on once a model is there:

    <product>/model/embed/model.onnx + tokenizer.json     (a sentence-embedding model, e.g. bge-small or MiniLM)
    PY app/core/memory/record/semantic.py --setup                      downloads one (about 130 MB), only when he says so

The vectors are an index in state/index (derived: delete it and it is rebuilt), updated incrementally by a hash of
each passage, so only new or changed passages are embedded."""
import hashlib, json, os, sys

import notskynet_paths as P  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

MODEL_DIR = os.path.join(P.MODEL, "embed")
INDEX = os.path.join(P.INDEX, "semantic.npz")
REPO = "BAAI/bge-small-en-v1.5"          # what --setup downloads (ONNX export in the repo's onnx/ folder)
_model = None


def available():
    return os.path.exists(os.path.join(MODEL_DIR, "model.onnx")) and os.path.exists(os.path.join(MODEL_DIR, "tokenizer.json"))


def _load():
    global _model
    if _model is None:
        import onnxruntime as ort
        from tokenizers import Tokenizer
        tok = Tokenizer.from_file(os.path.join(MODEL_DIR, "tokenizer.json"))
        tok.enable_truncation(max_length=256)
        tok.enable_padding()
        sess = ort.InferenceSession(os.path.join(MODEL_DIR, "model.onnx"), providers=["CPUExecutionProvider"])
        _model = (tok, sess, {i.name for i in sess.get_inputs()})
    return _model


def embed(texts):
    import numpy as np
    tok, sess, names = _load()
    out = []
    for i in range(0, len(texts), 32):
        enc = tok.encode_batch(list(texts[i:i + 32]))
        ids = np.array([e.ids for e in enc], dtype=np.int64)
        mask = np.array([e.attention_mask for e in enc], dtype=np.int64)
        feed = {"input_ids": ids, "attention_mask": mask}
        if "token_type_ids" in names:
            feed["token_type_ids"] = np.zeros_like(ids)
        h = sess.run(None, feed)[0]                       # [batch, tokens, dim]
        v = (h * mask[..., None]).sum(1) / np.maximum(mask.sum(1, keepdims=True), 1)
        out.append(v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-9))
    return np.concatenate(out) if out else np.zeros((0, 1))


def _h(text):
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:16]


def rank(query, items, k):
    """passages by meaning: [(score, item)], best first. Empty when no model is installed."""
    if not available() or not items:
        return []
    import numpy as np
    keys = [_h(it["title"] + "\n" + it["text"]) for it in items]
    cache = {}
    try:
        z = np.load(INDEX, allow_pickle=False)
        cache = dict(zip(z["keys"].tolist(), z["vecs"]))
    except Exception:
        pass
    todo = [i for i, k_ in enumerate(keys) if k_ not in cache]
    if todo:
        vecs = embed([items[i]["title"] + "\n" + items[i]["text"] for i in todo])
        for i, v in zip(todo, vecs):
            cache[keys[i]] = v
        try:
            os.makedirs(P.INDEX, exist_ok=True)
            keep = set(keys)
            ks = [k_ for k_ in cache if k_ in keep]
            np.savez(INDEX, keys=np.array(ks), vecs=np.stack([cache[k_] for k_ in ks]))
        except Exception:
            pass
    q = embed([query])[0]
    m = np.stack([cache[k_] for k_ in keys])
    s = m @ q
    order = np.argsort(-s)[:k]
    return [(float(s[i]), items[i]) for i in order if s[i] > 0.3]


def setup():
    from huggingface_hub import hf_hub_download
    os.makedirs(MODEL_DIR, exist_ok=True)
    for remote, local in (("onnx/model.onnx", "model.onnx"), ("tokenizer.json", "tokenizer.json")):
        p = hf_hub_download(REPO, remote)
        import shutil
        shutil.copy(p, os.path.join(MODEL_DIR, local))
    print(f"Semantic search is on ({REPO}).")


if __name__ == "__main__":
    if "--setup" in sys.argv:
        setup()
    else:
        print("on" if available() else f"off: no model in {MODEL_DIR} (run with --setup to download {REPO})")
