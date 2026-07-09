import argparse

from sklearn.multioutput import MultiOutputClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report

import nlp.bow as bow

def train_multioutput(matrix, labels_df, test_size=0.25, random_state=42):
    """
    Train a MultiOutputClassifier wrapping LogisticRegression on the BoW matrix.
    One LogisticRegression is fitted per label column.
    """
    X = matrix
    y = labels_df

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=test_size, random_state=random_state
    )

    clf = MultiOutputClassifier(
        LogisticRegression(max_iter=1000, class_weight="balanced")
    )
    clf.fit(X_train, y_train)

    print("\n===== TRAINING RESULTS =====")
    print(f"Overall mean accuracy: {clf.score(X_test, y_test):.3f}")

    y_pred = clf.predict(X_test)
    for i, col in enumerate(y.columns):
        print(f"\n--- Label column: {col} ---")
        print(classification_report(
            y_test.iloc[:, i], y_pred[:, i], zero_division=0
        ))

    return clf

###############################################################################
# Output types (single source of truth)
###############################################################################
OUTPUT_CHOICES = [bow.MATRIX, bow.VOCABULARY, bow.COOCCURRENCE, bow.TFIDF]

def parse_args():
    parser = argparse.ArgumentParser(description="Bag-of-Words CLI utility")

    parser.add_argument("filename", help="CSV file (semicolon-separated)")

    parser.add_argument("--language", "-L", choices=["english", "german"], default="english")
    parser.add_argument("--tokenizer", "-t", default=bow.DEFAULT_REGEX, help="Regex for tokenization")
    parser.add_argument("--stopwords", "-s", action="store_true", help="Enable stopword removal")
    parser.add_argument("--normalize", "-n", choices=bow.NORMALIZE_CHOICES, default="none")

    parser.add_argument("--documentcolumnname", "-d", default="Document", help="Name of document column")
    parser.add_argument("--labelcolumnname","-l", default="Label", help="Name of label column")

    parser.add_argument("--split","-S", default=0.25, type=float, help="split training/test, default = 0.25")
    parser.add_argument("--randomseed","-R", default=42, type=int, help="random seed, default = 42")

    parser.add_argument("--outfile","-o", default=None, help="basename of outfile (stdout if ommitted)")

    return parser.parse_args()  

def main():
    args = parse_args()

    # read file and extract relevant text column
    texts, labels = bow.read_csv(args.filename, args.documentcolumnname, args.labelcolumnname)
    
    vocabulary, matrix = bow.bow(texts, args.tokenizer, args.normalize, args.language, args.stopwords)

    train_multioutput(matrix,labels,args.split, args.randomseed)

if __name__ == "__main__":
    main()