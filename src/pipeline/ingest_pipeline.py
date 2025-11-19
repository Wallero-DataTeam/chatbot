"""
Ingestion pipeline:
1. Read raw pipeline log .txt (CSV-like).
2. Parse rows.
3. Preprocess selected text fields with NLTK.
4. Write preprocessed CSV.
"""

from typing import List
from preprocessing.nltk_preprocessor import preprocess_file


def run_ingestion(
    raw_log_path: str,
    preprocessed_csv_path: str,
    fields_to_preprocess: List[str] = ["Error"],
    batch_size: int = 1000
):
    preprocess_file(
        input_path=raw_log_path,
        output_path=preprocessed_csv_path,
        fields_to_preprocess=fields_to_preprocess,
        batch_size=batch_size,
    )


if __name__ == "__main__":
    # Example direct usage
    RAW_FILE = "data/sample_pipeline_logs.txt"
    OUT_FILE = "data/processed/my_preprocessed_file.csv"

    run_ingestion(RAW_FILE, OUT_FILE, fields_to_preprocess=["Error"])
