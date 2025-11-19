# nltk_preprocessor.py
"""
NLTK-based preprocessing utilities for pipeline log text
WITHOUT argparse — you call functions directly.
"""

from typing import List, Dict, Any, Optional, Tuple
import re
import csv
import os

# NLTK imports
import nltk
from nltk.tokenize import word_tokenize
from nltk.corpus import stopwords
from nltk.stem import WordNetLemmatizer
from nltk import pos_tag

import nltk
nltk.download('punkt_tab')
nltk.download('averaged_perceptron_tagger_eng')
# ----------- NLTK RESOURCE CHECK -----------
def ensure_nltk_resources():
    try:
        nltk.data.find("tokenizers/punkt")
    except:
        nltk.download("punkt")

    try:
        nltk.data.find("corpora/wordnet")
    except:
        nltk.download("wordnet")

    try:
        nltk.data.find("corpora/stopwords")
    except:
        nltk.download("stopwords")

    try:
        nltk.data.find("taggers/averaged_perceptron_tagger")
    except:
        nltk.download("averaged_perceptron_tagger")


# ---------- CLEANING + TOKENIZATION ----------
ISO_RE = re.compile(
    r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?'
)
SIMPLE_DT_RE = re.compile(r'\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}')
UUID_RE = re.compile(r'\b[0-9a-f]{8}\b(?:-[0-9a-f]{4}){0,4}\b')
RUN_ID_RE = re.compile(r'\brun[_-]?\d+\b', re.IGNORECASE)
ALPHA_RE = re.compile(r'.*[A-Za-z].*')

lemmatizer = WordNetLemmatizer()


def clean_text(text: str) -> str:
    text = ISO_RE.sub(" ", text)
    text = SIMPLE_DT_RE.sub(" ", text)
    text = UUID_RE.sub(" ", text)
    text = RUN_ID_RE.sub(" ", text)
    text = re.sub(r'[:=,\(\)\[\]\{\}|<>/\\\-]', ' ', text)
    text = re.sub(r'\s+', ' ', text).strip()
    return text


def nltk_preprocess_text(text: str) -> Tuple[List[str], str]:
    text = text.lower()
    text = clean_text(text)

    tokens = word_tokenize(text)

    stop_words = set(stopwords.words("english"))
    filtered = []

    for token in tokens:
        if len(token) < 2:
            continue
        if token.isdigit():
            continue
        if not ALPHA_RE.match(token):
            continue
        if token in stop_words:
            continue
        filtered.append(token)

    pos_tags = pos_tag(filtered)

    lemmas = []
    for word, pos in pos_tags:
        if pos.startswith("J"):
            p = "a"
        elif pos.startswith("V"):
            p = "v"
        elif pos.startswith("R"):
            p = "r"
        else:
            p = "n"

        lemma = lemmatizer.lemmatize(word, pos=p)
        if len(lemma) >= 2:
            lemmas.append(lemma)

    return lemmas, " ".join(lemmas)


# ---------- APPLY TO PARSED ROWS ----------
def preprocess_row(row: Dict[str, Any], fields: List[str]) -> Dict[str, Any]:
    new_row = dict(row)

    for f in fields:
        raw = str(row.get(f, "") or "")
        tokens, cleaned_text = nltk_preprocess_text(raw)
        new_row[f + "_tokens"] = tokens
        new_row[f + "_text"] = cleaned_text

    return new_row


# ---------- FILE LEVEL PREPROCESS ----------
def preprocess_file(
    input_path: str,
    output_path: str,
    fields_to_preprocess: List[str] = ["Error"],
    batch_size: int = 1000
):
    ensure_nltk_resources()

    from src.connectors.pipeline_txt_connector import process_file

    out_file = open(output_path, "w", newline="", encoding="utf-8")
    csv_writer = None
    header_written = False

    def handler(batch):
        nonlocal csv_writer, header_written

        processed = [preprocess_row(row, fields_to_preprocess) for row in batch]

        if not header_written:
            headers = list(processed[0].keys())
            csv_writer = csv.DictWriter(out_file, fieldnames=headers)
            csv_writer.writeheader()
            header_written = True

        for row in processed:
            row = {k: (",".join(v) if isinstance(v, list) else v) for k, v in row.items()}
            csv_writer.writerow(row)

    process_file(input_path, handler, batch_size=batch_size)
    out_file.close()

    print(f"Preprocessed file written to: {output_path}")
