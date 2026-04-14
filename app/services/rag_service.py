"""RAG service — ChromaDB vector store for document Q&A."""
import logging
from typing import Any

logger = logging.getLogger(__name__)

# Lazy-load ChromaDB
_chroma_client = None
_embedder = None


def _get_chroma_client(persist_dir: str = "./chroma_data"):
    global _chroma_client
    if _chroma_client is None:
        import chromadb
        from chromadb.config import Settings
        _chroma_client = chromadb.PersistentClient(path=persist_dir, settings=Settings(anonymized_telemetry=False))
    return _chroma_client


def _get_embedder():
    """Lazy-load sentence-transformers embedder."""
    global _embedder
    if _embedder is None:
        from sentence_transformers import SentenceTransformer
        # Use a fast multilingual model that handles Japanese
        _embedder = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")
    return _embedder


def init_vector_store(persist_dir: str = "./chroma_data") -> Any:
    """Initialize ChromaDB persistent client."""
    return _get_chroma_client(persist_dir)


def _chunk_text(text: str, chunk_size: int = 500, overlap: int = 50) -> list[str]:
    """Split text into overlapping chunks for embedding."""
    if not text:
        return []
    # Simple paragraph + size chunking
    paragraphs = text.split("\n")
    chunks, current = [], ""
    for para in paragraphs:
        para = para.strip()
        if not para:
            continue
        if len(current) + len(para) < chunk_size:
            current += "\n" + para
        else:
            if current:
                chunks.append(current.strip())
            # Start new chunk with overlap
            current = (current[-overlap:] if overlap and current else "") + "\n" + para
    if current.strip():
        chunks.append(current.strip())
    return chunks


def add_documents(
    collection_name: str,
    texts: list[str],
    embeddings: list[list[float]] = None,
    persist_dir: str = "./chroma_data",
    metadata: list[dict] = None,
) -> str:
    """Add documents to ChromaDB vector store.
    
    Args:
        collection_name: name of the collection
        texts: raw text chunks
        embeddings: pre-computed embeddings (if None, computed automatically)
        persist_dir: ChromaDB data directory
        metadata: optional metadata per document
    
    Returns:
        collection name
    """
    if not texts:
        return collection_name

    client = _get_chroma_client(persist_dir)
    # Recreate or get existing collection
    try:
        client.delete_collection(collection_name)
    except Exception:
        pass
    collection = client.create_collection(
        name=collection_name,
        metadata={"description": f"RAG collection for {collection_name}"}
    )

    # Compute embeddings if not provided
    if embeddings is None:
        embedder = _get_embedder()
        embeddings = embedder.encode(texts, show_progress_bar=False).tolist()

    # Prepare metadata
    if metadata is None:
        metadata = [{"source": collection_name, "chunk_index": i} for i in range(len(texts))]

    ids = [f"doc_{i}" for i in range(len(texts))]

    collection.add(
        ids=ids,
        documents=texts,
        embeddings=embeddings,
        metadatas=metadata,
    )
    logger.info(f"Added {len(texts)} chunks to collection '{collection_name}'")
    return collection_name


def query_documents(
    collection_name: str,
    query_text: str = None,
    query_embedding: list[float] = None,
    top_k: int = 5,
    persist_dir: str = "./chroma_data",
) -> list[dict[str, Any]]:
    """Query vector store for similar documents.
    
    Args:
        collection_name: name of the collection
        query_text: natural language query (embedded automatically if no embedding)
        query_embedding: pre-computed query embedding
        top_k: number of results to return
        persist_dir: ChromaDB data directory
    
    Returns:
        list of result dicts with text, distance, metadata
    """
    client = _get_chroma_client(persist_dir)
    try:
        collection = client.get_collection(collection_name)
    except Exception:
        logger.warning(f"Collection '{collection_name}' not found")
        return []

    # Compute embedding if not provided
    if query_embedding is None:
        if not query_text:
            return []
        embedder = _get_embedder()
        query_embedding = embedder.encode([query_text], show_progress_bar=False)[0].tolist()

    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=top_k,
        include=["documents", "distances", "metadatas"],
    )

    output = []
    if results and results.get("documents"):
        for i, doc in enumerate(results["documents"][0]):
            output.append({
                "text": doc,
                "distance": results["distances"][0][i] if results.get("distances") else None,
                "metadata": results["metadatas"][0][i] if results.get("metadatas") else {},
            })
    return output


def query_collection(collection_name: str, query_text: str, top_k: int = 5, persist_dir: str = "./chroma_data") -> list[dict[str, Any]]:
    """Alias for query_documents — called by rag_tasks.py."""
    return query_documents(collection_name=collection_name, query_text=query_text, top_k=top_k, persist_dir=persist_dir)


def rag_query(
    collection_name: str,
    query_text: str,
    top_k: int = 5,
    persist_dir: str = "./chroma_data",
) -> str:
    """High-level RAG query: embed question, retrieve context, return concatenated text.
    
    Returns retrieved context text suitable for LLM prompt injection.
    """
    results = query_documents(
        collection_name=collection_name,
        query_text=query_text,
        top_k=top_k,
        persist_dir=persist_dir,
    )
    if not results:
        return "No relevant documents found."
    context_parts = []
    for r in results:
        ctx = r["text"]
        dist = r.get("distance", None)
        if dist is not None:
            ctx += f" [score: {1-dist:.3f}]"
        context_parts.append(ctx)
    header = f"Retrieved {len(results)} relevant chunks:\n"
    return header + "\n---\n".join(context_parts)
