from app.config import Settings, get_settings
from app.embeddings.hash_embedder import HashEmbedder
from app.embeddings.interface import Embedder
from app.embeddings.sentence_transformer import SentenceTransformerEmbedder


def build_embedder(settings: Settings | None = None) -> Embedder:
    resolved = settings or get_settings()
    if resolved.embedding_backend == "sentence_transformers":
        return SentenceTransformerEmbedder(model_name=resolved.embedding_model, dimension=384)
    return HashEmbedder(dimension=384)
