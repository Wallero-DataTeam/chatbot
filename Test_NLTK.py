# example_usage.py
"""
Demonstration of using pipeline_txt_connector to:
- print the first N parsed rows
- count failures for today
"""

# from pipeline_txt_connector import process_file, count_failed_on_date
# import datetime

# def print_first_rows(path: str, n: int = 10):
#     seen = 0
#     def handler(batch):
#         nonlocal seen
#         for row in batch:
#             print(
#                 "pipeline:", row.get("pipeline Name"),
#                 "| runId:", row.get("Run id"),
#                 "| status:", row.get("status"),
#                 "| start:", row.get("activity start time_dt")
#             )
#             seen += 1
#             if seen >= n:
#                 return
#     # Use small batch size so we can stop early if desired
#     process_file(path, handler=handler, batch_size=50)

# if __name__ == "__main__":
#     import argparse
#     parser = argparse.ArgumentParser()
#     parser.add_argument("--file", help="path to pipeline logs .txt", default="sample_pipeline_logs.txt")
#     parser.add_argument("--print", action="store_true", help="print first rows")
#     parser.add_argument("--count-failed", action="store_true", help="count failed today")
#     args = parser.parse_args()

#     if args.print:
#         print_first_rows(args.file, n=10)
#     if args.count_failed:
#         c = count_failed_on_date(args.file)
#         print("Failed today:", c)

from src.preprocessing.nltk_preprocessor import preprocess_file

input_file = "data/sample_pipeline_logs.txt"
output_file = "data/processed/my_preprocessed_file.csv"

preprocess_file(
    input_path=input_file,
    output_path=output_file,
    fields_to_preprocess=["Error"],    # You can add "pipeline Name" too
    batch_size=500
)
