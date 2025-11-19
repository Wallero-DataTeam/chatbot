from src.chatbot.query_engine import query_logs

PREP = "data/processed/my_preprocessed_file.csv"

res = query_logs("SQL timeout database connection", PREP, n_results=3)

for r in res:
    print(r["metadata"])

# from src.pipeline.embed_pipeline import embed_preprocessed_csv
# embed_preprocessed_csv("data/processed/my_preprocessed_file.csv")
