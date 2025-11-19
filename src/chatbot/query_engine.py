# """
# Query engine:
# - Query Chroma by natural language.
# - Fetch raw row from preprocessed CSV via row_index metadata.
# """

# from typing import Dict, Any, List
# import csv
# import chromadb
# from sentence_transformers import SentenceTransformer


# def get_embedding_model(model_name: str = "sentence-transformers/all-MiniLM-L6-v2"):
#     return SentenceTransformer(model_name)


# def get_embedding(model, text: str):
#     return model.encode(text).tolist()


# def init_chroma(path: str = "./local_chroma_db", name: str = "pipeline_logs"):
#     client = chromadb.PersistentClient(path=path)
#     collection = client.get_or_create_collection(
#         name=name,
#         metadata={"hnsw:space": "cosine"},
#     )
#     return client, collection


# def get_row_by_index(preprocessed_csv_path: str, row_index: int) -> Dict[str, Any]:
#     with open(preprocessed_csv_path, "r", encoding="utf-8", newline="") as f:
#         reader = csv.DictReader(f)
#         for i, row in enumerate(reader):
#             if i == row_index:
#                 return row
#     return {}


# def query_logs(
#     query: str,
#     preprocessed_csv_path: str,
#     chroma_path: str = "./local_chroma_db",
#     collection_name: str = "pipeline_logs",
#     n_results: int = 3,
# ) -> List[Dict[str, Any]]:
#     model = get_embedding_model()
#     _, collection = init_chroma(path=chroma_path, name=collection_name)

#     q_emb = get_embedding(model, query)

#     res = collection.query(
#         query_embeddings=[q_emb],
#         n_results=n_results,
#     )

#     docs = res.get("documents", [[]])[0]
#     metas = res.get("metadatas", [[]])[0]

#     results = []
#     for doc, meta in zip(docs, metas):
#         row_index = meta.get("row_index")
#         raw_row = get_row_by_index(preprocessed_csv_path, int(row_index)) if row_index is not None else {}
#         results.append({
#             "query": query,
#             "matched_text": doc,
#             "metadata": meta,
#             "raw_row": raw_row,
#         })

#     return results


# if __name__ == "__main__":
#     PREP = "data/processed/my_preprocessed_file.csv"
#     out = query_logs("SQL timeout during connection", PREP)
#     for r in out:
#         print("\n--- Match ---")
#         print("Matched:", r["matched_text"])
#         print("Pipeline:", r["metadata"].get("pipeline_name"))
#         print("Status:", r["metadata"].get("status"))



# """
# Smart Query Engine for Pipeline Logs
# ------------------------------------
# Supports:
# - Count queries (e.g., "How many pipelines failed today?")
# - Status queries (failed / succeeded / running)
# - Error-based semantic search using ChromaDB
# - Pipeline name filtering
# - Date-range filtering
# """

# from typing import Dict, Any, List
# import csv
# import re
# import datetime
# import chromadb
# from sentence_transformers import SentenceTransformer


# # ------------------------------------------------------
# # Load embedding model
# # ------------------------------------------------------
# def get_embedding_model(model_name: str = "sentence-transformers/all-MiniLM-L6-v2"):
#     return SentenceTransformer(model_name)


# def get_embedding(model, text: str):
#     return model.encode(text).tolist()


# # ------------------------------------------------------
# # Chroma DB Setup
# # ------------------------------------------------------
# def init_chroma(path: str = "./local_chroma_db", name: str = "pipeline_logs"):
#     client = chromadb.PersistentClient(path=path)
#     collection = client.get_or_create_collection(
#         name=name,
#         metadata={"hnsw:space": "cosine"},
#     )
#     return client, collection


# # ------------------------------------------------------
# # Load the CSV
# # ------------------------------------------------------
# def load_csv_rows(path: str) -> List[Dict[str, Any]]:
#     with open(path, "r", encoding="utf-8", newline="") as f:
#         reader = csv.DictReader(f)
#         return list(reader)


# # ------------------------------------------------------
# # Detect intent from natural language
# # ------------------------------------------------------
# def detect_intent(query: str) -> Dict[str, Any]:
#     q = query.lower()

#     intent = {
#         "is_count": False,
#         "status": None,
#         "pipeline_name": None,
#         "date_filter": None,
#         "error_search": False,
#     }

#     # Count intent
#     if "how many" in q or "count" in q:
#         intent["is_count"] = True

#     # Status intent
#     if "fail" in q:
#         intent["status"] = "failed"
#     elif "success" in q or "succeeded" in q:
#         intent["status"] = "succeeded"
#     elif "running" in q:
#         intent["status"] = "running"

#     # Date filters
#     if "today" in q:
#         intent["date_filter"] = "today"
#     elif "yesterday" in q:
#         intent["date_filter"] = "yesterday"

#     # Pipeline specific
#     match = re.search(r"pipeline\s+(\w+)", q)
#     if match:
#         intent["pipeline_name"] = match.group(1).strip()

#     # Error-based search
#     if "error" in q or "timeout" in q or "exception" in q:
#         intent["error_search"] = True

#     return intent


# # ------------------------------------------------------
# # Apply filters using intent
# # ------------------------------------------------------
# def filter_rows(rows: List[Dict[str, Any]], intent: dict) -> List[Dict[str, Any]]:
#     filtered = rows

#     # Status match
#     if intent["status"]:
#         filtered = [r for r in filtered
#                     if r.get("status_norm", "").lower() == intent["status"]]

#     # Pipeline name
#     if intent["pipeline_name"]:
#         filtered = [r for r in filtered
#                     if intent["pipeline_name"].lower() in r.get("pipeline Name", "").lower()]

#     # Date filter (based on Pipeline trigger time_dt)
#     today = datetime.date.today()
#     if intent["date_filter"] == "today":
#         filtered = [r for r in filtered
#                     if r["Pipeline trigger time_dt"][:10] == str(today)]
#     elif intent["date_filter"] == "yesterday":
#         y = today - datetime.timedelta(days=1)
#         filtered = [r for r in filtered
#                     if r["Pipeline trigger time_dt"][:10] == str(y)]

#     return filtered


# # ------------------------------------------------------
# # Error semantic search using Chroma
# # ------------------------------------------------------
# def error_semantic_search(query: str, collection, model, rows, n_results=3):
#     q_emb = get_embedding(model, query)

#     res = collection.query(
#         query_embeddings=[q_emb],
#         n_results=n_results,
#     )

#     docs = res.get("documents", [[]])[0]
#     metas = res.get("metadatas", [[]])[0]

#     enriched = []
#     for doc, meta in zip(docs, metas):
#         idx = int(meta["row_index"])
#         enriched.append(rows[idx])

#     return enriched


# # ------------------------------------------------------
# # Main natural-language query function
# # ------------------------------------------------------
# def query_logs(
#     query: str,
#     preprocessed_csv_path: str,
#     chroma_path: str = "./local_chroma_db",
#     collection_name: str = "pipeline_logs",
#     n_results: int = 3,
# ):
#     model = get_embedding_model()
#     _, collection = init_chroma(path=chroma_path, name=collection_name)

#     rows = load_csv_rows(preprocessed_csv_path)
#     intent = detect_intent(query)

#     # 1️⃣ If error semantic search required
#     if intent["error_search"] and not intent["is_count"]:
#         return error_semantic_search(query, collection, model, rows, n_results)

#     # 2️⃣ Apply status / pipeline / date filters
#     filtered = filter_rows(rows, intent)

#     # 3️⃣ Count query
#     if intent["is_count"]:
#         return [{"count": len(filtered)}]

#     # 4️⃣ Default: return filtered rows
#     return filtered[:n_results]


# ------------------------------------------------------
# Example run
# ------------------------------------------------------
# if __name__ == "__main__":
#     PREP = "data/processed/my_preprocessed_file.csv"

#     tests = [
#         "How many pipelines failed today?",
#         "Show failed pipelines",
#         "How many succeeded yesterday?",
#         "List failed pipelines with SQL timeout error",
#         "Which pipeline had timeout?",
#     ]

#     for t in tests:
#         print("\n-------------------------")
#         print("Query:", t)
#         print("Result:", query_logs(t, PREP))





# """
# Ultimate Smart Query Engine for Pipeline Logs
# ---------------------------------------------
# Supports:
# - Count queries
# - Status queries (failed / succeeded / running)
# - Date filters: today, yesterday, last 7 days
# - Pipeline name filtering
# - Error semantic search using ChromaDB
# - Aggregations: most common error, most failed pipeline
# - Works directly with your preprocessed CSV
# """

# from typing import Dict, Any, List
# import csv
# import re
# import datetime
# from collections import Counter
# import chromadb
# from sentence_transformers import SentenceTransformer


# # ------------------------------------------------------
# # Embeddings
# # ------------------------------------------------------
# def get_embedding_model(model_name: str = "sentence-transformers/all-MiniLM-L6-v2"):
#     return SentenceTransformer(model_name)


# def get_embedding(model, text: str):
#     return model.encode(text).tolist()


# # ------------------------------------------------------
# # Chroma Setup
# # ------------------------------------------------------
# def init_chroma(path: str = "./local_chroma_db", name: str = "pipeline_logs"):
#     client = chromadb.PersistentClient(path=path)
#     collection = client.get_or_create_collection(
#         name=name,
#         metadata={"hnsw:space": "cosine"},
#     )
#     return client, collection


# # ------------------------------------------------------
# # Load CSV
# # ------------------------------------------------------
# def load_csv_rows(path: str) -> List[Dict[str, Any]]:
#     with open(path, "r", encoding="utf-8", newline="") as f:
#         reader = csv.DictReader(f)
#         return list(reader)


# # ------------------------------------------------------
# # Intent Detection
# # ------------------------------------------------------
# def detect_intent(query: str) -> Dict[str, Any]:
#     q = query.lower()

#     intent = {
#         "is_count": False,
#         "status": None,
#         "pipeline_name": None,
#         "date_filter": None,
#         "error_search": False,
#         "ask_most_common_error": False,
#         "ask_most_failed_pipeline": False,
#         "ask_error_summary": False,
#     }

#     # Count
#     if "how many" in q or "count" in q:
#         intent["is_count"] = True

#     # Status
#     if "fail" in q:
#         intent["status"] = "failed"
#     elif "success" in q or "succeeded" in q:
#         intent["status"] = "succeeded"
#     elif "running" in q:
#         intent["status"] = "running"

#     # Date filters
#     if "today" in q:
#         intent["date_filter"] = "today"
#     elif "yesterday" in q:
#         intent["date_filter"] = "yesterday"
#     elif "last 7 days" in q or "past week" in q:
#         intent["date_filter"] = "last_7"

#     # Pipeline name capture
#     match = re.search(r"(pipeline|pipelines?)\s+([A-Za-z0-9_]+)", q)
#     if match:
#         intent["pipeline_name"] = match.group(2).strip()

#     # Error-related
#     if "error" in q or "exception" in q or "timeout" in q:
#         intent["error_search"] = True

#     # Most common error
#     if "most common error" in q or "top error" in q:
#         intent["ask_most_common_error"] = True

#     # Most failed pipeline
#     if "most failed pipeline" in q or "pipeline fails most" in q:
#         intent["ask_most_failed_pipeline"] = True

#     # Error summary
#     if "error summary" in q or "list errors" in q or "top errors" in q:
#         intent["ask_error_summary"] = True

#     return intent


# # ------------------------------------------------------
# # Apply filters
# # ------------------------------------------------------
# def filter_rows(rows: List[Dict[str, Any]], intent: dict) -> List[Dict[str, Any]]:
#     result = rows

#     # Filter by status
#     if intent["status"]:
#         result = [r for r in result if r.get("status_norm", "").lower() == intent["status"]]

#     # Pipeline name
#     if intent["pipeline_name"]:
#         result = [r for r in result if intent["pipeline_name"].lower() in r.get("pipeline Name", "").lower()]

#     # Date filters
#     today = datetime.date.today()

#     if intent["date_filter"] == "today":
#         result = [r for r in result if r["Pipeline trigger time_dt"][:10] == str(today)]

#     elif intent["date_filter"] == "yesterday":
#         y = today - datetime.timedelta(days=1)
#         result = [r for r in result if r["Pipeline trigger time_dt"][:10] == str(y)]

#     elif intent["date_filter"] == "last_7":
#         week_ago = today - datetime.timedelta(days=7)
#         result = [
#             r for r in result
#             if week_ago <= datetime.date.fromisoformat(r["Pipeline trigger time_dt"][:10]) <= today
#         ]

#     return result


# # ------------------------------------------------------
# # Semantic Error Search using Chroma
# # ------------------------------------------------------
# def error_semantic_search(query, collection, model, rows, n_results=3):
#     q_emb = get_embedding(model, query)
#     res = collection.query(query_embeddings=[q_emb], n_results=n_results)

#     metas = res.get("metadatas", [[]])[0]
#     out = []
#     for m in metas:
#         idx = int(m["row_index"])
#         out.append(rows[idx])

#     return out


# # ------------------------------------------------------
# # Aggregations
# # ------------------------------------------------------
# def compute_most_common_error(rows):
#     errors = [r["Error_text"] for r in rows if r["Error_text"]]
#     if not errors:
#         return {"most_common_error": None}
#     counter = Counter(errors)
#     return {"most_common_error": counter.most_common(1)[0]}


# def compute_most_failed_pipeline(rows):
#     failed = [r["pipeline Name"] for r in rows if r["status_norm"] == "failed"]
#     if not failed:
#         return {"most_failed_pipeline": None}
#     counter = Counter(failed)
#     return {"most_failed_pipeline": counter.most_common(1)[0]}


# def compute_error_summary(rows):
#     errors = [e for e in (r["Error_text"] for r in rows) if e]
#     if not errors:
#         return {"error_summary": []}
#     counter = Counter(errors)
#     return {"error_summary": counter.most_common(10)}


# # ------------------------------------------------------
# # Main Query Function
# # ------------------------------------------------------
# def query_logs(
#     query: str,
#     preprocessed_csv_path: str,
#     chroma_path: str = "./local_chroma_db",
#     collection_name: str = "pipeline_logs",
#     n_results: int = 5,
# ):
#     model = get_embedding_model()
#     _, collection = init_chroma(chroma_path, collection_name)

#     rows = load_csv_rows(preprocessed_csv_path)
#     intent = detect_intent(query)

#     # Special Intents
#     if intent["ask_most_common_error"]:
#         return compute_most_common_error(rows)

#     if intent["ask_most_failed_pipeline"]:
#         return compute_most_failed_pipeline(rows)

#     if intent["ask_error_summary"]:
#         return compute_error_summary(rows)

#     # Error semantic search
#     if intent["error_search"] and not intent["is_count"]:
#         return error_semantic_search(query, collection, model, rows, n_results)

#     # Generic intent-based filtering
#     filtered = filter_rows(rows, intent)

#     # Count response
#     if intent["is_count"]:
#         return [{"count": len(filtered)}]

#     # Normal Row return
#     return filtered[:n_results]


# ------------------------------------------------------
# Manual Test
# ------------------------------------------------------
# if __name__ == "__main__":
#     PREP = "data/processed/my_preprocessed_file.csv"
#     print(query_logs("What is most common error?", PREP))
#     print(query_logs("How many pipelines failed today?", PREP))
#     print(query_logs("Show failed pipelines with SQL timeout", PREP))





# """
# 🔥 ULTIMATE PIPELINE QUERY ENGINE v4
# ------------------------------------
# Supports:
# - Count queries
# - All status synonyms (failed/success/inprogress/running)
# - Flexible date parsing (Nov 27, 2025-11-27, 27 November)
# - Exact date filters: "on november 27 how many failures"
# - Combined queries with date + cause + status
# - Semantic error search using ChromaDB
# - “Most common error”, “Most failed pipeline”, “Top errors”
# - Cause-based queries: “due to UDF execution slow”
# """

# from typing import Dict, Any, List
# import csv
# import re
# import datetime
# from dateutil import parser as dateparser
# from collections import Counter
# import chromadb
# from sentence_transformers import SentenceTransformer


# # ============================================================
# # EMBEDDINGS
# # ============================================================
# def get_embedding_model(model_name="sentence-transformers/all-MiniLM-L6-v2"):
#     return SentenceTransformer(model_name)

# def get_embedding(model, text: str):
#     return model.encode(text).tolist()


# # ============================================================
# # CHROMA SETUP
# # ============================================================
# def init_chroma(path="./local_chroma_db", name="pipeline_logs"):
#     client = chromadb.PersistentClient(path=path)
#     collection = client.get_or_create_collection(
#         name=name,
#         metadata={"hnsw:space": "cosine"}
#     )
#     return client, collection


# # ============================================================
# # LOAD CSV
# # ============================================================
# def load_csv_rows(csv_path: str) -> List[Dict[str, Any]]:
#     with open(csv_path, "r", encoding="utf-8") as f:
#         return list(csv.DictReader(f))


# # ============================================================
# # STATUS NORMALIZATION
# # ============================================================
# STATUS_MAP = {
#     "failed": ["failed", "fail", "failure", "error"],
#     "succeeded": ["success", "succeeded", "completed"],
#     "running": ["running", "inprogress", "in progress", "processing", "queued", "executing", "started"],
# }

# def normalize_status(query: str):
#     q = query.lower()
#     for norm, words in STATUS_MAP.items():
#         if any(w in q for w in words):
#             return norm
#     return None


# # ============================================================
# # DATE PARSER
# # ============================================================
# def extract_date_from_query(query: str):
#     """
#     Extract dates from natural language:
#     - "on november 27"
#     - "on 27 nov 2025"
#     - "2025-11-27"
#     - "nov 27"
#     """

#     q = query.lower()

#     # Find "on <date>" pattern
#     match = re.search(r"on ([a-z0-9\- ]+)", q)
#     if match:
#         date_text = match.group(1)
#         try:
#             d = dateparser.parse(date_text, dayfirst=False).date()
#             return d
#         except:
#             pass

#     # Try direct date detection
#     try:
#         d = dateparser.parse(q, fuzzy=True).date()
#         return d
#     except:
#         pass

#     return None


# # ============================================================
# # INTENT DETECTION
# # ============================================================
# def detect_intent(query: str):

#     q = query.lower()

#     intent = {
#         "is_count": False,
#         "status": normalize_status(q),
#         "pipeline_name": None,
#         "date_exact": extract_date_from_query(query),
#         "date_filter": None,
#         "error_search": False,
#         "cause_filter": None,
#         "ask_most_common_error": False,
#         "ask_most_failed_pipeline": False,
#         "ask_error_summary": False
#     }

#     # Count queries
#     if "how many" in q or "count" in q:
#         intent["is_count"] = True

#     # Pipeline name
#     pipe = re.search(r"pipeline ([a-zA-Z0-9_]+)", q)
#     if pipe:
#         intent["pipeline_name"] = pipe.group(1)

#     # Relative dates
#     if "today" in q:
#         intent["date_filter"] = "today"
#     if "yesterday" in q:
#         intent["date_filter"] = "yesterday"
#     if "last 7 days" in q:
#         intent["date_filter"] = "last_7"

#     # Cause detection
#     if "due to" in q or "because of" in q:
#         cause = re.split("due to|because of", q)[1].strip()
#         intent["cause_filter"] = cause
#         intent["error_search"] = True

#     # Semantic error search triggers
#     if any(k in q for k in ["timeout", "exception", "udf", "memory", "connection", "network", "slow"]):
#         intent["error_search"] = True

#     # Aggregations
#     if "most common error" in q:
#         intent["ask_most_common_error"] = True
#     if "most failed pipeline" in q:
#         intent["ask_most_failed_pipeline"] = True
#     if "error summary" in q or "top errors" in q:
#         intent["ask_error_summary"] = True

#     return intent


# # ============================================================
# # FILTERING LOGIC
# # ============================================================
# def filter_rows(rows, intent):

#     result = rows

#     # Status
#     if intent["status"]:
#         result = [r for r in result if r["status_norm"] == intent["status"]]

#     # Pipeline Name
#     if intent["pipeline_name"]:
#         result = [r for r in result if intent["pipeline_name"].lower() in r["pipeline Name"].lower()]

#     # Exact Date
#     if intent["date_exact"]:
#         d = intent["date_exact"]
#         result = [r for r in result if r["Pipeline trigger time_dt"][:10] == str(d)]

#     # Relative date filters
#     today = datetime.date.today()

#     if intent["date_filter"] == "today":
#         result = [r for r in result if r["Pipeline trigger time_dt"][:10] == str(today)]

#     if intent["date_filter"] == "yesterday":
#         y = today - datetime.timedelta(days=1)
#         result = [r for r in result if r["Pipeline trigger time_dt"][:10] == str(y)]

#     if intent["date_filter"] == "last_7":
#         week = today - datetime.timedelta(days=7)
#         result = [
#             r for r in result
#             if week <= datetime.date.fromisoformat(r["Pipeline trigger time_dt"][:10]) <= today
#         ]

#     # Cause-based filtering
#     if intent["cause_filter"]:
#         cause = intent["cause_filter"].lower()
#         result = [r for r in result if cause in r["Error_text"].lower()]

#     return result


# # ============================================================
# # SEMANTIC ERROR SEARCH
# # ============================================================
# def error_semantic_search(query, collection, model, rows, n_results=5):
#     q_emb = get_embedding(model, query)
#     out = collection.query(query_embeddings=[q_emb], n_results=n_results)
#     metas = out.get("metadatas", [[]])[0]
#     return [rows[int(m["row_index"])] for m in metas]


# # ============================================================
# # AGGREGATIONS
# # ============================================================
# def compute_most_common_error(rows):
#     errors = [r["Error_text"] for r in rows if r["Error_text"]]
#     if not errors:
#         return {"error": None}
#     c = Counter(errors)
#     return {"most_common_error": c.most_common(1)[0]}

# def compute_most_failed_pipeline(rows):
#     failed = [r["pipeline Name"] for r in rows if r["status_norm"] == "failed"]
#     if not failed:
#         return {"pipeline": None}
#     c = Counter(failed)
#     return {"most_failed_pipeline": c.most_common(1)[0]}

# def compute_error_summary(rows):
#     errors = [r["Error_text"] for r in rows if r["Error_text"]]
#     if not errors:
#         return {"errors": []}
#     c = Counter(errors)
#     return {"error_summary": c.most_common(10)}


# # ============================================================
# # MAIN QUERY FUNCTION
# # ============================================================
# def query_logs(query: str,
#                csv_path: str,
#                chroma_path="./local_chroma_db",
#                collection_name="pipeline_logs",
#                n_results=5):

#     model = get_embedding_model()
#     _, collection = init_chroma(chroma_path, collection_name)
#     rows = load_csv_rows(csv_path)
#     intent = detect_intent(query)

#     # High-level aggregations
#     if intent["ask_most_common_error"]:
#         return compute_most_common_error(rows)

#     if intent["ask_most_failed_pipeline"]:
#         return compute_most_failed_pipeline(rows)

#     if intent["ask_error_summary"]:
#         return compute_error_summary(rows)

#     # Semantic search only
#     if intent["error_search"] and not intent["is_count"] and not intent["cause_filter"]:
#         return error_semantic_search(query, collection, model, rows, n_results)

#     # Structured filtering
#     filtered = filter_rows(rows, intent)

#     # Count query
#     if intent["is_count"]:
#         return [{"count": len(filtered)}]

#     return filtered[:n_results]


# """
# 🔥 ULTIMATE PIPELINE QUERY ENGINE v5 (FINAL)
# --------------------------------------------
# Supports:
# - Count queries
# - ALL status synonyms (inprogress, in progress, running, queued, executing)
# - Flexible date parsing (Nov 27, 2025-11-27, 27 November)
# - Exact date filters: "on november 27 how many failures"
# - Combined queries: date + status + cause
# - Cause-based queries: “due to UDF execution slow”
# - Semantic error search using ChromaDB
# - Aggregations: “most common error”, “most failed pipeline”, “top errors”
# - Fully CSV-normalized: status_norm always normalized
# """

# from typing import Dict, Any, List
# import csv
# import re
# import datetime
# from dateutil import parser as dateparser
# from collections import Counter
# import chromadb
# from sentence_transformers import SentenceTransformer


# # ============================================================
# # EMBEDDINGS
# # ============================================================
# def get_embedding_model(model_name="sentence-transformers/all-MiniLM-L6-v2"):
#     return SentenceTransformer(model_name)

# def get_embedding(model, text: str):
#     return model.encode(text).tolist()


# # ============================================================
# # CHROMA
# # ============================================================
# def init_chroma(path="./local_chroma_db", name="pipeline_logs"):
#     client = chromadb.PersistentClient(path=path)
#     col = client.get_or_create_collection(
#         name=name,
#         metadata={"hnsw:space": "cosine"}
#     )
#     return client, col


# # ============================================================
# # STATUS NORMALIZATION (CSV + QUERY)
# # ============================================================
# STATUS_MAP = {
#     "failed": ["failed", "fail", "failure", "error"],
#     "succeeded": ["success", "succeeded", "completed"],
#     "running": ["running", "inprogress", "in progress", "processing", "queued", "executing", "started"],
# }

# def normalize_status_query(query: str):
#     q = query.lower()
#     for norm, keywords in STATUS_MAP.items():
#         if any(k in q for k in keywords):
#             return norm
#     return None


# def normalize_csv_status(value: str):
#     v = value.lower().strip()
#     for norm, keywords in STATUS_MAP.items():
#         if v in keywords:
#             return norm
#     return v


# # ============================================================
# # LOAD CSV + NORMALIZE STATUSES
# # ============================================================
# def load_csv_rows(csv_path: str) -> List[Dict[str, Any]]:
#     with open(csv_path, "r", encoding="utf-8") as f:
#         rows = list(csv.DictReader(f))

#     for r in rows:
#         # Normalize status_norm (preferred field)
#         if "status_norm" in r and r["status_norm"].strip():
#             r["status_norm"] = normalize_csv_status(r["status_norm"])
#         # Fallback: use raw status column
#         elif "status" in r and r["status"].strip():
#             r["status_norm"] = normalize_csv_status(r["status"])
#         else:
#             r["status_norm"] = ""

#     return rows


# # ============================================================
# # DATE EXTRACTION
# # ============================================================
# def extract_date_from_query(q: str):
#     q = q.lower()

#     # Pattern: "on november 27"
#     match = re.search(r"on ([a-z0-9\- ]+)", q)
#     if match:
#         try:
#             return dateparser.parse(match.group(1), fuzzy=True).date()
#         except:
#             pass

#     # Generic fuzzy match
#     try:
#         return dateparser.parse(q, fuzzy=True).date()
#     except:
#         return None


# # ============================================================
# # INTENT DETECTION
# # ============================================================
# def detect_intent(query: str):

#     q = query.lower()

#     intent = {
#         "is_count": False,
#         "status": normalize_status_query(q),
#         "pipeline_name": None,
#         "date_exact": extract_date_from_query(q),
#         "date_filter": None,
#         "error_search": False,
#         "cause_filter": None,
#         "ask_most_common_error": False,
#         "ask_most_failed_pipeline": False,
#         "ask_error_summary": False
#     }

#     # Count detection
#     if "how many" in q or "count" in q:
#         intent["is_count"] = True

#     # Extract pipeline name
#     m = re.search(r"pipeline\s+([A-Za-z0-9_]+)", q)
#     if m:
#         intent["pipeline_name"] = m.group(1)

#     # Date filters
#     if "today" in q:
#         intent["date_filter"] = "today"
#     if "yesterday" in q:
#         intent["date_filter"] = "yesterday"
#     if "last 7 days" in q:
#         intent["date_filter"] = "last_7"

#     # Cause detection
#     if "due to" in q or "because of" in q:
#         cause = re.split("due to|because of", q)[1].strip()
#         intent["cause_filter"] = cause
#         intent["error_search"] = True

#     # Semantic triggers
#     if any(x in q for x in ["timeout", "exception", "connection", "udf", "slow", "error"]):
#         intent["error_search"] = True

#     # Aggregations
#     if "most common error" in q:
#         intent["ask_most_common_error"] = True
#     if "most failed pipeline" in q:
#         intent["ask_most_failed_pipeline"] = True
#     if "error summary" in q or "top errors" in q:
#         intent["ask_error_summary"] = True

#     return intent


# # ============================================================
# # FILTERING
# # ============================================================
# def filter_rows(rows, intent):

#     result = rows

#     # Status
#     if intent["status"]:
#         result = [r for r in result if r["status_norm"] == intent["status"]]

#     # Pipeline name
#     if intent["pipeline_name"]:
#         result = [r for r in result if intent["pipeline_name"].lower() in r["pipeline Name"].lower()]

#     # Exact date filter
#     if intent["date_exact"]:
#         d = intent["date_exact"]
#         result = [r for r in result if r["Pipeline trigger time_dt"][:10] == str(d)]

#     # Relative dates
#     today = datetime.date.today()

#     if intent["date_filter"] == "today":
#         result = [r for r in result if r["Pipeline trigger time_dt"][:10] == str(today)]

#     if intent["date_filter"] == "yesterday":
#         y = today - datetime.timedelta(days=1)
#         result = [r for r in result if r["Pipeline trigger time_dt"][:10] == str(y)]

#     if intent["date_filter"] == "last_7":
#         week_ago = today - datetime.timedelta(days=7)
#         result = [
#             r for r in result
#             if week_ago <= datetime.date.fromisoformat(r["Pipeline trigger time_dt"][:10]) <= today
#         ]

#     # Cause filter
#     if intent["cause_filter"]:
#         cause = intent["cause_filter"].lower()
#         result = [r for r in result if cause in r["Error_text"].lower()]

#     return result


# # ============================================================
# # SEMANTIC ERROR SEARCH
# # ============================================================
# def error_semantic_search(query, collection, model, rows, n_results):
#     q_emb = get_embedding(model, query)
#     out = collection.query(query_embeddings=[q_emb], n_results=n_results)
#     metas = out.get("metadatas", [[]])[0]
#     return [rows[int(m["row_index"])] for m in metas]


# # ============================================================
# # AGGREGATIONS
# # ============================================================
# def compute_most_common_error(rows):
#     errors = [r["Error_text"] for r in rows if r["Error_text"]]
#     if not errors:
#         return {"most_common_error": None}
#     c = Counter(errors)
#     return {"most_common_error": c.most_common(1)[0]}

# def compute_most_failed_pipeline(rows):
#     failed = [r["pipeline Name"] for r in rows if r["status_norm"] == "failed"]
#     if not failed:
#         return {"most_failed_pipeline": None}
#     c = Counter(failed)
#     return {"most_failed_pipeline": c.most_common(1)[0]}

# def compute_error_summary(rows):
#     errors = [r["Error_text"] for r in rows if r["Error_text"]]
#     c = Counter(errors)
#     return {"error_summary": c.most_common(10)}


# # ============================================================
# # MAIN QUERY API
# # ============================================================
# def query_logs(
#     query: str,
#     csv_path: str,
#     chroma_path="./local_chroma_db",
#     collection_name="pipeline_logs",
#     n_results=5
# ):
#     model = get_embedding_model()
#     _, collection = init_chroma(chroma_path, collection_name)
#     rows = load_csv_rows(csv_path)
#     intent = detect_intent(query)

#     # High-level aggregations
#     if intent["ask_most_common_error"]:
#         return compute_most_common_error(rows)
#     if intent["ask_most_failed_pipeline"]:
#         return compute_most_failed_pipeline(rows)
#     if intent["ask_error_summary"]:
#         return compute_error_summary(rows)

#     # Semantic search when not a count query
#     if intent["error_search"] and not intent["is_count"] and not intent["cause_filter"]:
#         return error_semantic_search(query, collection, model, rows, n_results)

#     # Structured filtering
#     filtered = filter_rows(rows, intent)

#     # Count result
#     if intent["is_count"]:
#         return [{"count": len(filtered)}]

#     return filtered[:n_results]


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
