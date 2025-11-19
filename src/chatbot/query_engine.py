"""
🔥 ULTIMATE PIPELINE QUERY ENGINE v6 (FINAL + WARNING SUPPORT)
--------------------------------------------------------------
Supports:
- Count queries
- Status synonyms including WARNING
- Flexible date parsing
- Exact date filters
- Combined queries: date + status + pipeline + cause
- Semantic error search using ChromaDB
- Aggregations: most common error, most failed pipeline, top errors
- CSV normalization for status / status_norm
"""

from typing import Dict, Any, List
import csv
import re
import datetime
from dateutil import parser as dateparser
from collections import Counter
import chromadb
from sentence_transformers import SentenceTransformer


# ============================================================
# EMBEDDINGS
# ============================================================
def get_embedding_model(model_name="sentence-transformers/all-MiniLM-L6-v2"):
    return SentenceTransformer(model_name)

def get_embedding(model, text: str):
    return model.encode(text).tolist()


# ============================================================
# CHROMA DB
# ============================================================
def init_chroma(path="./local_chroma_db", name="pipeline_logs"):
    client = chromadb.PersistentClient(path=path)
    col = client.get_or_create_collection(
        name=name,
        metadata={"hnsw:space": "cosine"}
    )
    return client, col


# ============================================================
# STATUS NORMALIZATION
# ============================================================
STATUS_MAP = {
    "failed": [
        "fail", "failed", "failure", "error", "errors"
    ],
    "succeeded": [
        "success", "succeeded", "successful", "completed"
    ],
    "running": [
        "running", "inprogress", "in progress", "processing",
        "queued", "executing", "started", "in-process"
    ],
    "warning": [
        "warning", "warn", "warnings", "partial",
        "partially completed", "partially-completed",
        "partial success", "partial failure"
    ]
}


def normalize_status_query(query: str):
    q = query.lower()
    for norm, keywords in STATUS_MAP.items():
        if any(k in q for k in keywords):
            return norm
    return None


def normalize_csv_status(value: str):
    v = value.lower().strip()
    for norm, keywords in STATUS_MAP.items():
        if v in keywords:
            return norm
    return v  # fallback


# ============================================================
# LOAD CSV + NORMALIZE STATUSES
# ============================================================
def load_csv_rows(csv_path: str) -> List[Dict[str, Any]]:
    with open(csv_path, "r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    for r in rows:
        if "status_norm" in r and r["status_norm"].strip():
            r["status_norm"] = normalize_csv_status(r["status_norm"])
        elif "status" in r and r["status"].strip():
            r["status_norm"] = normalize_csv_status(r["status"])
        else:
            r["status_norm"] = ""

    return rows


# ============================================================
# DATE EXTRACTION
# ============================================================
def extract_date_from_query(q: str):
    q = q.lower()

    # Handle "on november 27"
    match = re.search(r"on ([a-z0-9\- ]+)", q)
    if match:
        try:
            return dateparser.parse(match.group(1), fuzzy=True).date()
        except:
            pass

    # Generic fuzzy match
    try:
        return dateparser.parse(q, fuzzy=True).date()
    except:
        return None


# ============================================================
# INTENT DETECTION
# ============================================================
def detect_intent(query: str):

    q = query.lower()

    intent = {
        "is_count": False,
        "status": normalize_status_query(q),
        "pipeline_name": None,
        "date_exact": extract_date_from_query(q),
        "date_filter": None,
        "error_search": False,
        "cause_filter": None,
        "ask_most_common_error": False,
        "ask_most_failed_pipeline": False,
        "ask_error_summary": False
    }

    if "how many" in q or "count" in q:
        intent["is_count"] = True

    m = re.search(r"pipeline\s+([A-Za-z0-9_]+)", q)
    if m:
        intent["pipeline_name"] = m.group(1)

    if "today" in q:
        intent["date_filter"] = "today"
    if "yesterday" in q:
        intent["date_filter"] = "yesterday"
    if "last 7 days" in q:
        intent["date_filter"] = "last_7"

    # Cause detection
    if "due to" in q or "because of" in q:
        cause = re.split("due to|because of", q)[1].strip()
        intent["cause_filter"] = cause
        intent["error_search"] = True

    # semantic error search triggers
    if any(w in q for w in ["timeout", "exception", "connection", "udf", "slow", "error"]):
        intent["error_search"] = True

    if "most common error" in q:
        intent["ask_most_common_error"] = True
    if "most failed pipeline" in q:
        intent["ask_most_failed_pipeline"] = True
    if "top errors" in q or "error summary" in q:
        intent["ask_error_summary"] = True

    return intent


# ============================================================
# FILTERING
# ============================================================
def filter_rows(rows, intent):

    result = rows

    if intent["status"]:
        result = [r for r in result if r["status_norm"] == intent["status"]]

    if intent["pipeline_name"]:
        result = [r for r in result if intent["pipeline_name"].lower() in r["pipeline Name"].lower()]

    # Exact date
    if intent["date_exact"]:
        d = intent["date_exact"]
        result = [r for r in result if r["Pipeline trigger time_dt"][:10] == str(d)]

    today = datetime.date.today()

    if intent["date_filter"] == "today":
        result = [r for r in result if r["Pipeline trigger time_dt"][:10] == str(today)]

    if intent["date_filter"] == "yesterday":
        y = today - datetime.timedelta(days=1)
        result = [r for r in result if r["Pipeline trigger time_dt"][:10] == str(y)]

    if intent["date_filter"] == "last_7":
        week = today - datetime.timedelta(days=7)
        result = [
            r for r in result
            if week <= datetime.date.fromisoformat(r["Pipeline trigger time_dt"][:10]) <= today
        ]

    if intent["cause_filter"]:
        cause = intent["cause_filter"].lower()
        result = [r for r in result if cause in r["Error_text"].lower()]

    return result


# ============================================================
# SEMANTIC ERROR SEARCH
# ============================================================
def error_semantic_search(query, collection, model, rows, n_results):
    q_emb = get_embedding(model, query)
    out = collection.query(query_embeddings=[q_emb], n_results=n_results)
    metas = out.get("metadatas", [[]])[0]
    return [rows[int(m["row_index"])] for m in metas]


# ============================================================
# AGGREGATIONS
# ============================================================
def compute_most_common_error(rows):
    errors = [r["Error_text"] for r in rows if r["Error_text"]]
    if not errors:
        return {"most_common_error": None}
    return {"most_common_error": Counter(errors).most_common(1)[0]}

def compute_most_failed_pipeline(rows):
    failed = [r["pipeline Name"] for r in rows if r["status_norm"] == "failed"]
    if not failed:
        return {"most_failed_pipeline": None}
    return {"most_failed_pipeline": Counter(failed).most_common(1)[0]}

def compute_error_summary(rows):
    errors = [r["Error_text"] for r in rows if r["Error_text"]]
    return {"error_summary": Counter(errors).most_common(10)}


# ============================================================
# MAIN QUERY FUNCTION
# ============================================================
def query_logs(
    query: str,
    csv_path: str,
    chroma_path="./local_chroma_db",
    collection_name="pipeline_logs",
    n_results=5
):
    model = get_embedding_model()
    _, collection = init_chroma(chroma_path, collection_name)
    rows = load_csv_rows(csv_path)
    intent = detect_intent(query)

    # Aggregations
    if intent["ask_most_common_error"]:
        return compute_most_common_error(rows)
    if intent["ask_most_failed_pipeline"]:
        return compute_most_failed_pipeline(rows)
    if intent["ask_error_summary"]:
        return compute_error_summary(rows)

    # Semantic Search
    if intent["error_search"] and not intent["is_count"] and not intent["cause_filter"]:
        return error_semantic_search(query, collection, model, rows, n_results)

    # Structured filtering
    filtered = filter_rows(rows, intent)

    # Count
    if intent["is_count"]:
        return [{"count": len(filtered)}]

    return filtered[:n_results]
