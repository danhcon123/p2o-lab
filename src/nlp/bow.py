import re
from pathlib import Path
import argparse

import pandas as pd
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS


from nltk.stem import PorterStemmer, WordNetLemmatizer
from nltk.corpus import stopwords
import nltk

nltk.download("stopwords")
nltk.download("punkt")
nltk.download("wordnet")

STEMMING = "stem"
LEMMATIZING = "lem"
NONE = "none"
NORMALIZE_CHOICES = [STEMMING, LEMMATIZING, NONE]

###############################################################################
# Tokenizers
###############################################################################
DEFAULT_REGEX = r"[A-Za-zÄÖÜäöüß0-9-]+"
def make_regex_tokenizer(pattern, normalizer):
    regex = re.compile(pattern)

    if normalizer == STEMMING:
        stemmer = PorterStemmer()
        return lambda text: [stemmer.stem(t) for t in regex.findall(text.lower())]

    elif normalizer == LEMMATIZING:
        lemmatizer = WordNetLemmatizer()
        return lambda text: [lemmatizer.lemmatize(t) for t in regex.findall(text.lower())]

    else:  # none
        return lambda text: regex.findall(text.lower())
    
###############################################################################
# Stopword handling
###############################################################################

def build_stopwords(language, normalizer, use_stopwords, base):
    if not use_stopwords:
        return None

    if normalizer == STEMMING:
        stemmer = PorterStemmer()
        return [stemmer.stem(w) for w in base]

    elif normalizer == LEMMATIZING:
        lemmatizer = WordNetLemmatizer()
        return [lemmatizer.lemmatize(w) for w in base]

    return list(base_stopwords)

###############################################################################
# Printing BoW as dots or x
###############################################################################
def print_bow_matrix_x(feature_names, matrix, max_rows=10):
    for i, row in enumerate(matrix[:max_rows].toarray()):
        row_str = "".join(("x" if val > 0 else ".") for val in row)
        print(f"{i}|{row_str}")


def parse_args():
    parser = argparse.ArgumentParser(description="Bag-of-Words CLI utility")

    parser.add_argument("filename", help="CSV file (semicolon-separated)")
    parser.add_argument("--rows", "-r", type=int, default=10, help="Max rows to print")
    parser.add_argument("--language", "-l", choices=["english", "german"], default="english")
    parser.add_argument("--tokenizer", "-t", default=DEFAULT_REGEX, help="Regex for tokenization")
    parser.add_argument("--stopwords", "-s", action="store_true", help="Enable stopword removal")
    parser.add_argument("--normalize", "-n", choices=NORMALIZE_CHOICES, default="none")
    parser.add_argument("--columnname", "-c", default="Causes", help="Name of text Column")

    return parser.parse_args()  

def main():
    args = parse_args()

    file = Path(args.filename)
    if not file.exists():
        raise FileNotFoundError(f"File not found: {file}")

    df = pd.read_csv(file, sep=";", dtype=str)
    try:
        texts = df[args.columnname]
    except KeyError:
        raise ValueError(f"CSV must contain column {args.columnname}.")
    
    if args.language == "english":
        base_stopwords = ENGLISH_STOP_WORDS
    elif args.language == "german":
        base_stopwords = stopwords.words("german")
    else:
        base_stopwords = set()   # TODO: add German list later

    tokenizer = make_regex_tokenizer(args.tokenizer, args.normalize)

    # Build stopwords (optional)
    stopwords = build_stopwords(args.language, args.normalize, args.stopwords, base_stopwords)

    vectorizer = CountVectorizer(tokenizer=tokenizer, stop_words=stopwords)
    matrix = vectorizer.fit_transform(texts)

    feature_names = vectorizer.get_feature_names_out().tolist()

    print("FEATURES:")
    print(feature_names)
    print("\nMATRIX:")
    print_bow_matrix_x(feature_names, matrix, args.rows)

if __name__ == "__main__":
    main()