import argparse
from pathlib import Path
from pymagnitude import Magnitude

def load_model(model_path: str) -> Magnitude:
    try:
        vectors = Magnitude(model_path)
        return vectors
    except Exception as e:
        print(f"Error loading model: {e}")
        exit(1)

def parse_analogy_question(question: str) -> tuple[str, str, str]:
    """
    Parse the analogy question in the format 'word1:word2, word3:?'
    and return the words as a tuple (word1, word2, word3).
    """
    try:
        parts = question.split(',')
        relation = parts[0].split(':')
        word1 = relation[0].strip()
        word2 = relation[1].strip()
        word3 = parts[1].replace('?', '').strip()
        return word1, word2, word3
    except Exception as e:
        raise ValueError(f"Invalid analogy format. Please use the format 'word1:word2, word3:?'. Error: {e}")
    
def analogy_question(vectors, word1, word2, word3) -> list[tuple[str, float]]:
    """
    Given a relation word1:word2, find the word that matches word3
    """
    try:
        result_vector = vectors.query(word1) - vectors.query(word2) + vectors.query(word3)
        similar_words = vectors.similar_to_vector(result_vector, topn=5)
        return similar_words
    except KeyError as e:
        raise ValueError(f"Error: {e}. One of the words is not in the vocabulary.")

def parse_args():
    parser = argparse.ArgumentParser(description="Word2Vec Analogy Solver")
    parser.add_argument("-m","--model", type=Path, default="GoogleNews-vectors-negative300.bin.gz", help="Path to the pretrained Word2Vec model")
    parser.add_argument("-a", "--analogy", help="Analogy question in the format 'word1:word2, word3:?'")
    parser.add_argument("-n", "--neighbourhood", help="Get the most similar words to a given word")
    return parser.parse_args()

def main():
    args = parse_args()
    vectors = load_model(args.model)

    # Parse the analogy question
    if args.analogy:
        try:
            word1, word2, word3 = parse_analogy_question(args.analogy)
            # Solve the analogy
            result_vector = vectors.query(word1) - vectors.query(word2) + vectors.query(word3)
            # Find similar words
            similar_words = vectors.similar_to_vector(result_vector, topn=5)
            print(f"The words that match '{word3}' are: {similar_words}")
        except Exception as e:
            print(f"Invalid analogy format. Please use the format 'word1:word2, word3:?'. Error: {e}")

    # Get neighbourhood of a word
    if args.neighbourhood:
        try:
            word = args.neighbourhood
            similar_words = vectors.similar_to_vector(vectors.query(word), topn=5)
            print(f"The most similar words to '{word}' are: {similar_words}")
        except Exception as e:
            raise ValueError(f"Error: {e}. The word is not in the vocabulary.")

if __name__ == "__main__":
    main()