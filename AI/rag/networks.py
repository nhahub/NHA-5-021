"""CPU inference for the frozen sentence encoder and evidence-conditioned text generator."""
import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer
from AI.rag.assets import BASE

def session(name):
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    options.inter_op_num_threads = 1
    return ort.InferenceSession(str(BASE / name), options, providers=["CPUExecutionProvider"])

class Embedder:
    def __init__(self):
        self.model = session("embed.onnx")
        self.tokenizer = Tokenizer.from_file(str(BASE / "embed-tokenizer.json"))
        self.tokenizer.enable_truncation(max_length=200)
        self.tokenizer.enable_padding(pad_id=0, pad_token="[PAD]")

    def encode(self, texts):
        chunks = []
        for start in range(0, len(texts), 12):
            batch = self.tokenizer.encode_batch(texts[start:start + 12])
            ids = np.array([r.ids for r in batch], dtype=np.int64)
            mask = np.array([r.attention_mask for r in batch], dtype=np.int64)
            hidden, = self.model.run(["last_hidden_state"], {
                "input_ids": ids, "attention_mask": mask, "token_type_ids": np.zeros_like(ids)
            })
            pooled = (hidden * mask[:, :, None]).sum(axis=1) / mask.sum(axis=1, keepdims=True)
            chunks.append(pooled / np.maximum(np.linalg.norm(pooled, axis=1, keepdims=True), 1e-9))
        return np.vstack(chunks).astype(np.float32)

class Reranker:
    def __init__(self):
        self.model = session("rank.onnx")
        self.tokenizer = Tokenizer.from_file(str(BASE / "rank-tokenizer.json"))
        self.tokenizer.enable_truncation(max_length=256)
        self.tokenizer.enable_padding(pad_id=0, pad_token="[PAD]")

    def score(self, question, contexts):
        scores = []
        for start in range(0, len(contexts), 8):
            batch = self.tokenizer.encode_batch([(question, c) for c in contexts[start:start+8]])
            inputs = {name: np.array([getattr(b, field) for b in batch], dtype=np.int64)
                      for name, field in (("input_ids", "ids"), ("attention_mask", "attention_mask"),
                                          ("token_type_ids", "type_ids"))}
            logits, = self.model.run(["logits"], inputs)
            scores.extend(logits.ravel().tolist())
        return np.array(scores)

class Reader:
    def __init__(self):
        self.encoder = session("encoder.onnx")
        self.decoder = session("decoder.onnx")
        self.tok = Tokenizer.from_file(str(BASE / "gen-tokenizer.json"))
        self.tok.no_padding()
        self.tok.enable_truncation(max_length=512)

    def generate(self, prompts, limit):
        batch = self.tok.encode_batch(prompts)
        ids = np.zeros((len(prompts), max(len(b.ids) for b in batch)), dtype=np.int64)
        mask = np.zeros_like(ids)
        for row, sequence in enumerate(batch):
            ids[row, :len(sequence.ids)] = sequence.ids
            mask[row, :len(sequence.ids)] = 1
        hidden, = self.encoder.run(["last_hidden_state"], {"input_ids": ids, "attention_mask": mask})
        output = np.zeros((len(prompts), 1), dtype=np.int64)
        ended = np.zeros(len(prompts), dtype=bool)
        for _ in range(limit):
            logits, = self.decoder.run(["logits"], {
                "encoder_attention_mask": mask, "input_ids": output,
                "encoder_hidden_states": hidden,
            })
            next_ids = np.where(ended, 0, logits[:, -1, :].argmax(axis=1))
            output = np.column_stack((output, next_ids))
            ended |= next_ids == 1
            if ended.all():
                break
        return [s.strip() for s in self.tok.decode_batch(output.tolist(), skip_special_tokens=True)]
