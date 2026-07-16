import re
from pathlib import Path
import argparse

import pandas as pd
import numpy as np
from sklearn.feature_extraction.text import CountVectorizer, TfidfTransformer
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS

from typing import Any, AnyStr, Union, Callable

from nltk.stem import PorterStemmer, WordNetLemmatizer # pyright: ignore[reportMissingTypeStubs]
from nltk.corpus import stopwords # pyright: ignore[reportMissingTypeStubs]
import nltk # pyright: ignore[reportMissingTypeStubs]

nltk.download("stopwords")
nltk.download("punkt")
nltk.download("wordnet")

def extract_columns(df: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    missing = [c for c in columns if c not in df.columns]
    if missing:
        raise ValueError(f"CSV must contain column(s): {missing}")
    return df[columns].fillna("")

def read_csv(filename: Path, casescolname: str, labelcolname : Union[str,None] = None):
    file = Path(filename)

    if not file.exists():
        raise FileNotFoundError(f"File not found: {file}")

    df = pd.read_csv(file, sep=";", dtype=str)

    try:
        texts = df[casescolname]
    except KeyError:
        raise ValueError(f"CSV does not contain cases column {casescolname}.")

    if labelcolname:        
        labels = extract_columns(df, [labelcolname])
    else:
        labels = pd.Series(dtype=str)
    
    return (texts, labels)

STEMMING = "stem"
LEMMATIZING = "lem"
NONE = "none"
NORMALIZE_CHOICES = [STEMMING, LEMMATIZING, NONE]

###############################################################################
# Tokenizers
###############################################################################
DEFAULT_REGEX = r"[A-Za-zÄÖÜäöüß0-9-]+"
def make_regex_tokenizer(pattern : str, normalizerType : str) -> Callable[[str], list[str|bytes]]:
    regex = re.compile(pattern)

    if normalizerType == STEMMING:
        stemmer = PorterStemmer()
        return lambda text: [stemmer.stem(t) for t in regex.findall(text.lower())]

    elif normalizerType == LEMMATIZING:
        lemmatizer = WordNetLemmatizer()
        return lambda text: [lemmatizer.lemmatize(t) for t in regex.findall(text.lower())]

    else:  # none
        return lambda text: regex.findall(text.lower())
    
###############################################################################
# Stopword handling
###############################################################################
def get_stopwords(language: str) -> list[str]:
    if language == "english":
        return ENGLISH_STOP_WORDS

    elif language == "german":
        return stopwords.words("german")

    else:
        raise ValueError(f"Unsupported language {language}.")

def build_stopwords(normalizerType : str, useStopwords : Any, base : list[str]) -> Union[list[str],None]:
    if not useStopwords:
        return None

    if normalizerType == STEMMING:
        stemmer = PorterStemmer()
        return [stemmer.stem(w) for w in base]

    elif normalizerType == LEMMATIZING:
        lemmatizer = WordNetLemmatizer()
        return [lemmatizer.lemmatize(w) for w in base]

    return base

###############################################################################
# Printing BoW as dots or x
###############################################################################
def print_bow_matrix_x(vocabulary, matrix, max_rows : int = 10):
    header = ""
    for i in range(0,len(vocabulary),10):
        header += f"{i // 10:<10}"  # Divide by 10 to get the leading digit and align it
    print(f"  {header}")
    for i, row in enumerate(matrix[:max_rows].toarray()):
        row_str = "".join((f"{val}" if val > 0 else ".") for val in row)
        print(f"{i}|{row_str}")

def print_cooccurrence(vocabulary, matrix, max_terms=20, binary=True):
    """
    Term-term co-occurrence: how often two words appear in the same document.
    Computed as X^T . X on the (optionally binarized) BoW matrix.
    """

    X = matrix
    if binary:
        X = (X > 0).astype(int)          # presence, not raw counts

    co = (X.T @ X).toarray()             # (terms x terms)
    np.fill_diagonal(co, 0)              # ignore self co-occurrence

    n = min(max_terms, len(X.feature_names))
    terms = X.feature_names[:n]

    # header
    header = "".ljust(12) + "".join(t[:6].ljust(7) for t in terms)
    print("CO-OCCURRENCE (top {} terms):".format(n))
    print(header)

    for i in range(n):
        row = "".join(
            (str(co[i, j]) if co[i, j] > 0 else ".").ljust(7)
            for j in range(n)
        )
        print(terms[i][:11].ljust(12) + row)

###############################################################################
# Output types (single source of truth)
###############################################################################
def print_tfidf_matrix(vocabulary, matrix, max_rows=10, decimals=2):
    """
    Transform the existing BoW count matrix into TF-IDF weights and print
    the first `max_rows` rows. 
    """
    transformer = TfidfTransformer()
    tfidf = transformer.fit_transform(matrix)

    for i, row in enumerate(tfidf[:max_rows]):
        values = dict(zip(row.indices, row.data))   # col -> tfidf value
        row_str = " ".join(
            (f"{values[c]:.{decimals}f}" if c in values else ".".ljust(decimals + 2))
            for c in range(row.shape[1])
        )
        print(f"{i}| {row_str}")

def print_vocabulary(vocabulary, matrix, decimals):
    df = np.asarray((matrix > 0).sum(axis=0)).ravel()
    transformer = TfidfTransformer()
    transformer.fit(matrix)
    idf = transformer.idf_
    n_docs = matrix.shape[0]


    print(f"VOCABULARY ({len(vocabulary)} terms, {n_docs} documents):")
    print(f"{'idx':>4} | {'term':<20} | {'df':>5} | {'idf':>8}")
    print("-" * 46)
    for i, word in enumerate(vocabulary):
        print(f"{i:>4} | {word:<20} | {df[i]:>5} | {idf[i]:>8.{decimals}f}")


###############################################################################
# Output types (single source of truth)
###############################################################################
MATRIX = "matrix"
VOCABULARY = "vocabulary"
COOCCURRENCE = "cooccurrence"
TFIDF = "tfidf"
OUTPUT_CHOICES = [MATRIX, VOCABULARY, COOCCURRENCE, TFIDF]


def parse_args():
    parser = argparse.ArgumentParser(description="Bag-of-Words CLI utility")

    parser.add_argument("filename", help="CSV file (semicolon-separated)")
    parser.add_argument("--rows", "-r", type=int, default=10, help="Max rows to print")
    parser.add_argument("--language", "-L", choices=["english", "german"], default="english")
    parser.add_argument("--tokenizer", "-t", default=DEFAULT_REGEX, help="Regex for tokenization")
    parser.add_argument("--stopwords", "-s", action="store_true", help="Enable stopword removal")
    parser.add_argument("--normalize", "-n", choices=NORMALIZE_CHOICES, default="none")
    parser.add_argument("--documentcolumnname", "-d", default="Document", help="Name of text Column")
    parser.add_argument("--type","-T", choices=OUTPUT_CHOICES, action="append",dest="types", help="(repeatable) types of output")
    parser.add_argument("--outfile","-o", default=None, help="basename of outfile (stdout if ommitted)")

    return parser.parse_args()  

def bow(texts : pd.Series[Any], regex : str, doNormalize : str, language : str, useStopwords : list[str]):

    # create tokenizer callable
    tokenizer = make_regex_tokenizer(regex, doNormalize)

    # get and build stopwords (optional)
    base_stopwords = get_stopwords(language)
    stopwords = build_stopwords(doNormalize, useStopwords, base_stopwords)

    # vectorize texts
    vectorizer = CountVectorizer(tokenizer=tokenizer, stop_words=stopwords)
    matrix = vectorizer.fit_transform(texts)
    vocabulary = vectorizer.get_feature_names_out().tolist()
    return (vocabulary, matrix)

def main():
    args = parse_args()

    # read file and extract relevant text column
    texts, _ = read_csv(args.filename, args.documentcolumnname)

    # create vocabulary and matrix
    vocabulary, matrix = bow(texts, args.tokenizer, 
        args.normalize, args.language, args.stopwords)
    
    # output
    dispatch = {
        MATRIX: lambda: print_bow_matrix_x(vocabulary, matrix, args.rows),
        VOCABULARY: lambda: print_vocabulary(vocabulary, matrix, decimals=3),
        COOCCURRENCE: lambda: print_cooccurrence(vocabulary, matrix,max_terms=args.rows),
        TFIDF: lambda: print_tfidf_matrix(vocabulary, matrix, args.rows),
    }
    # default to matrix if user gave no --type
    output_types = args.types or [MATRIX]
    for out in output_types:
        print(f"\n===== {out.upper()} =====")
        dispatch[out]()

if __name__ == "__main__":
    main()