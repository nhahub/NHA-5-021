"""Install the pinned, publicly available base models once before serving queries."""
from hashlib import file_digest
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import urlopen
import shutil

MODEL = Path(__file__).resolve().parents[1] / "models" / "research-rag-v1"
BASE = MODEL / "base"
EMBED = "all-MiniLM-L6-v2/resolve/751bff37182d3f1213fa05d7196b954e230abad9/"
GEN = "flan-t5-small/resolve/311454e83bc784267fd7eef5940ee854144abbec/"
RANK = "ms-marco-MiniLM-L-6-v2/resolve/a09144355adeed5f58c8ed011d209bf8ee5a1fec/"
FILES = {
    "rank-tokenizer.json": (RANK + "tokenizer.json", "d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66"),
    "rank.onnx": (RANK + "onnx/model_quantized.onnx", "e9d8ebf845c413e981c175bfe49a3bfa9b3dcce2a3ba54875ee5df5a58639fbe"),
    "embed-tokenizer.json": (EMBED + "tokenizer.json", "da0e79933b9ed51798a3ae27893d3c5fa4a201126cef75586296df9b4d2c62a0"),
    "embed.onnx": (EMBED + "onnx/model_quantized.onnx", "afdb6f1a0e45b715d0bb9b11772f032c399babd23bfc31fed1c170afc848bdb1"),
    "gen-tokenizer.json": (GEN + "tokenizer.json", "d7af4599a1914d04aaf44839418757f40ccca4c78033edeba369484978378335"),
    "encoder.onnx": (GEN + "onnx/encoder_model_quantized.onnx", "968ce399b8dcdfd4c36833db51e9f78f327f7272ee9e2777fc2b3c8693208e90"),
    "decoder.onnx": (GEN + "onnx/decoder_model_quantized.onnx", "7f090cbd1281a9c896a070b424ceb18df45da6e78d16895a14c72387708db216"),
}

def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()

def install():
    BASE.mkdir(parents=True, exist_ok=True)
    for name, (remote, expected) in FILES.items():
        path = BASE / name
        if path.is_file() and digest(path) == expected:
            continue
        with NamedTemporaryFile(dir=BASE, delete=False) as out:
            temp = Path(out.name)
        try:
            with urlopen("https://huggingface.co/Xenova/" + remote, timeout=120) as response, temp.open("wb") as out:
                shutil.copyfileobj(response, out)
            if digest(temp) != expected:
                raise ValueError(f"Unexpected SHA-256 for {name}")
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)
        print("Verified", name)

if __name__ == "__main__":
    install()
