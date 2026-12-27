import functools, hashlib, json
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent


@functools.lru_cache(None)
def load():
    import onnxruntime as ort
    from tokenizers import Tokenizer

    folder = ROOT.parents[1] / "pretrained" / "ner035"
    for name, digest in json.loads((ROOT / "ner.json").read_bytes()).items():
        with (folder / name).open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
                raise FileNotFoundError("Unverified local NER assets")
    labels = json.loads((folder / "config.json").read_bytes())["id2label"]
    people = {int(i) for i, v in labels.items() if v.endswith("-PER")}
    if not people:
        raise ValueError("Missing PER labels")
    tok = Tokenizer.from_file(str(folder / "tokenizer.json"))
    tok.enable_truncation(max_length=256, stride=16)
    tok.enable_padding()
    opt = ort.SessionOptions()
    opt.intra_op_num_threads = 2
    sess = ort.InferenceSession(
        str(folder / "model_quantized.onnx"), opt, providers=["CPUExecutionProvider"]
    )
    return tok, sess, people


def infer(texts):
    if not texts:
        return []
    tok, sess, people = load()
    found = [False] * len(texts)
    chunks = [
        (i, part)
        for i, t in enumerate(texts)
        if t.strip()
        for enc in [tok.encode(t)]
        for part in [enc] + enc.overflowing
    ]
    for a in range(0, len(chunks), 16):
        batch = chunks[a : a + 16]
        m = max(len(e.ids) for _, e in batch)
        ids = np.zeros((len(batch), m), dtype=np.int64)
        mask = np.zeros_like(ids)
        for j, (_, e) in enumerate(batch):
            ids[j, : len(e.ids)] = e.ids
            mask[j, : len(e.ids)] = 1
        feed = dict(
            input_ids=ids, attention_mask=mask, token_type_ids=np.zeros_like(ids)
        )
        tags = sess.run(None, {k.name: feed[k.name] for k in sess.get_inputs()})[
            0
        ].argmax(-1)
        for (i, enc), row in zip(batch, tags):
            found[i] |= any(
                int(t) in people and not skip
                for t, skip in zip(row, enc.special_tokens_mask)
            )
    return found
