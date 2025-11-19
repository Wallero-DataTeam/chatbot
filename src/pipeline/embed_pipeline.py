"""
Embedding pipeline: read preprocessed CSV, embed, store in Chroma.
"""

from typing import Dict, Any, Iterable, List
import csv

from sentence_transformers import SentenceTransformer
import chromadb

from nltk.tokenize import sent_tokenize
import nltk

try:
    nltk.data.find("tokenizers/punkt")
except Exception:
    nltk.download("punkt")


def _load_csv_rows(path: str) -> Iterable[Dict[str, Any]]:
    with open(path, "r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        for i, row in enumerate(reader):
            row["_row_index"] = i
            yield row


def get_embedding_model(model_name: str = "sentence-transformers/all-MiniLM-L6-v2"):
    return SentenceTransformer(model_name)


def get_embedding(model, text: str):
    return model.encode(text).tolist()


def init_chroma(path: str = "./local_chroma_db", name: str = "pipeline_logs"):
    client = chromadb.PersistentClient(path=path)
    collection = client.get_or_create_collection(
        name=name,
        metadata={"hnsw:space": "cosine"}
    )
    return client, collection


def embed_preprocessed_csv(
    preprocessed_csv_path: str,
    chroma_path: str = "./local_chroma_db",
    collection_name: str = "pipeline_logs",
    text_field: str = "Error_text",
    batch_size: int = 64,
):
    model = get_embedding_model()
    client, collection = init_chroma(path=chroma_path, name=collection_name)

    ids, embeddings, documents, metadatas = [], [], [], []

    for row in _load_csv_rows(preprocessed_csv_path):
        text = row.get(text_field) or ""
        emb = get_embedding(model, text)

        uid = f"row_{row['_row_index']}"

        ids.append(uid)
        embeddings.append(emb)
        documents.append(text)
        metadatas.append({
            "row_index": row["_row_index"],
            "pipeline_id": row.get("pipeline id"),
            "pipeline_name": row.get("pipeline Name"),
            "run_id": row.get("Run id"),
            "status": row.get("status"),
        })

        if len(ids) >= batch_size:
            collection.add(
                ids=ids,
                embeddings=embeddings,
                documents=documents,
                metadatas=metadatas,
            )
            ids, embeddings, documents, metadatas = [], [], [], []

    if ids:
        collection.add(
            ids=ids,
            embeddings=embeddings,
            documents=documents,
            metadatas=metadatas,
        )

    print(f"✔ Embedded and stored vectors in Chroma at {chroma_path}")


if __name__ == "__main__":
    INPUT = "data/processed/my_preprocessed_file.csv"
    embed_preprocessed_csv(INPUT)
