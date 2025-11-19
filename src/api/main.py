from fastapi import FastAPI
from pydantic import BaseModel
from src.chatbot.query_engine import query_logs

app = FastAPI()


class QueryRequest(BaseModel):
    query: str
    n_results: int = 3


@app.post("/query")
def query_endpoint(body: QueryRequest):
    preprocessed_csv_path = "data/processed/my_preprocessed_file.csv"
    results = query_logs(
        query=body.query,
        csv_path=preprocessed_csv_path,
        n_results=body.n_results,
    )
    return {"results": results}
