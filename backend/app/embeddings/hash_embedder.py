import hashlib
import math
import re

_TOKEN_RE = re.compile(r"[a-z0-9]+")


class HashEmbedder:
    def __init__(self, dimension: int = 384, model_name: str = "hash-ngram-384-v1") -> None:
        self.dimension = dimension
        self.model_name = model_name

    def embed(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for text in texts:
            vec = [0.0] * self.dimension
            tokens = _TOKEN_RE.findall(text.lower())
            features = list(tokens)
            for idx in range(len(tokens) - 1):
                features.append(f"{tokens[idx]}_{tokens[idx + 1]}")
            for token in features:
                digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
                bucket = int.from_bytes(digest[:4], "big") % self.dimension
                sign = 1.0 if (digest[4] & 1) == 0 else -1.0
                vec[bucket] += sign
            norm = math.sqrt(sum(val * val for val in vec))
            if norm > 0.0:
                vec = [round(val / norm, 6) for val in vec]
            vectors.append(vec)
        return vectors
