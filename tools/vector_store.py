import chromadb
from sentence_transformers import SentenceTransformer
from config import CHROMA_DIR, EMBEDDING_MODEL, TOP_K_RETRIEVAL

_client = None
_embedding_model = None

def _get_client():
    global _client
    if _client is None:
        _client = chromadb.PersistentClient(path=str(CHROMA_DIR))
    return _client

def _get_model():
    global _embedding_model
    if _embedding_model is None:
        print(f"[CHROMA] Loading embedding model '{EMBEDDING_MODEL}'")
        _embedding_model = SentenceTransformer(EMBEDDING_MODEL)
        print(f"[CHROMA] Model loaded (dim={_embedding_model.get_embedding_dimension()})")
    return _embedding_model

def get_collection_name(ticker, form_type, fiscal_year):
    return f"{ticker.upper()}_{form_type.replace('-', '').upper()}_{fiscal_year}"


def collection_exists(name):
    try:
        return _get_client().get_collection(name).count() > 0
    except Exception:
        return False

def upsert_chunks(collection_name, chunks):
    if not chunks:
        print(f"[CHROMA] No chunks to upsert for '{collection_name}'")
        return 0

    collection = _get_client().get_or_create_collection(name=collection_name, metadata={"hnsw:space": "cosine"})
    texts = [c["text"] for c in chunks]
    ids = [f"{collection_name}_{c['chunk_index']}" for c in chunks]
    metadatas = [{"section": c.get("section", ""), "chunk_index": c.get("chunk_index", 0)} for c in chunks]

    print(f"[CHROMA] Encoding {len(texts)} chunks for '{collection_name}'")
    embeddings = _get_model().encode(texts, batch_size=64, show_progress_bar=True, convert_to_numpy=True).tolist()
    collection.upsert(documents=texts, embeddings=embeddings, ids=ids, metadatas=metadatas)

    print(f"[CHROMA] Collection '{collection_name}' now has {collection.count()} vectors")
    return len(texts)

def query_collection(collection_name, query, n_results=TOP_K_RETRIEVAL):
    try:
        collection = _get_client().get_collection(collection_name)
    except Exception:
        print(f"[CHROMA] Collection '{collection_name}' not found, skipping retrieval")
        return []

    count = collection.count()
    if count == 0:
        return []

    query_embedding = _get_model().encode(query, convert_to_numpy=True).tolist()
    results = collection.query(query_embeddings=[query_embedding], n_results=min(n_results, count), include=["documents"])
    return results.get("documents", [[]])[0]

def delete_collection(name):
    try:
        _get_client().delete_collection(name)
        print(f"[CHROMA] Deleted collection '{name}'")
    except Exception:
        pass