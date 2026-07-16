import os
import argparse
from pathlib import Path
from PyPDF2 import PdfReader

import nltk
from nltk.corpus import stopwords
from nltk.stem import WordNetLemmatizer

from nlp.bow import build_stopwords, make_regex_tokenizer, STEMMING, LEMMATIZING, NONE

# Download NLTK resources if not already downloaded
nltk.download('punkt')
nltk.download('stopwords')
nltk.download('wordnet')

def extract_text_from_pdf(pdf_path):
    """
    Extracts text from a single PDF file.
    """
    try:
        reader = PdfReader(pdf_path)
        text = ""
        for page in reader.pages:
            text += page.extract_text()
        return text
    except Exception as e:
        raise ValueError(f"Error reading {pdf_path}: {e}")

def preprocess_text(text, language="english", remove_stopwords=True, lemmatize=True):
    """
    Preprocesses the text: tokenization, stopword removal, and lemmatization.
    """
    # Tokenize the text
    # create tokenizer
    tokenizer = make_regex_tokenizer(r"[A-Za-zÄÖÜäöüß0-9-]+", LEMMATIZING if lemmatize else NONE)
    tokens = tokenizer(text.lower())

    if remove_stopwords:
        base_stopwords = set(stopwords.words(language))
        stopwords = build_stopwords(language, stopwords, base_stopwords)
        tokens = [word for word in tokens if word not in stopwords]

    return tokens

def process_pdfs_in_directory(directory, output_file, language="english", remove_stopwords=True, lemmatize=True):
    """
    Processes all PDF files in a directory and generates a corpus.
    """
    corpus = []
    pdf_files = list(Path(directory).rglob("*.pdf"))  # Recursively find all PDFs

    if not pdf_files:
        print(f"No PDF files found in directory: {directory}")
        return

    print(f"Found {len(pdf_files)} PDF files. Processing...")

    for pdf_file in pdf_files:
        print(f"Processing {pdf_file}...")
        text = extract_text_from_pdf(pdf_file)
        if text:
            tokens = preprocess_text(text, language, remove_stopwords, lemmatize)
            corpus.append(" ".join(tokens))  # Join tokens into a single string for each document

    # Save the corpus to the output file
    with open(output_file, "w", encoding="utf-8") as f:
        for document in corpus:
            f.write(document + "\n")

    print(f"Corpus saved to {output_file}")

def main():
    # Set up argument parsing
    parser = argparse.ArgumentParser(description="Process PDF files into a text corpus for Word2Vec training.")
    parser.add_argument("-d", "--directory", required=True, help="Path to the directory containing PDF files.")
    parser.add_argument("-o", "--output", required=True, help="Path to save the processed corpus.")
    parser.add_argument("--no-stopwords", action="store_true", help="Do not remove stopwords during preprocessing.")
    parser.add_argument("--no-lemmatize", action="store_true", help="Do not lemmatize words during preprocessing.")
    parser.add_argument("--language", type=str, default="english", help="Language for stopword removal and lemmatization.")

    args = parser.parse_args()

    # Process the PDFs
    process_pdfs_in_directory(
        directory=args.directory,
        output_file=args.output,
        language=args.language,
        remove_stopwords=not args.no_stopwords,
        lemmatize=not args.no_lemmatize
    )

if __name__ == "__main__":
    main()
