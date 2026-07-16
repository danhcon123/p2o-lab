import argparse
import os
import re
import sys
import torch
import torch.nn as nn
import torch.optim as optim

from collections import Counter
from typing import List

import subprocess

# ---------------------------
# 1. Corpus Preprocessing
# ---------------------------
def preprocess(text: str, regex: str) -> List[str]:
    text = text.lower()
    text = re.sub(regex, '', text)
    return text.split()

# ---------------------------
# 2. Vocabulary Building
# ---------------------------
def build_vocab(tokens: List[str], min_count: int = 1):
    word_counts = Counter(tokens)
    vocab = [w for w, c in word_counts.items() if c >= min_count]
    word_to_ix = {word: i for i, word in enumerate(vocab)}
    ix_to_word = {i: word for word, i in word_to_ix.items()}
    return vocab, word_to_ix, ix_to_word

# ---------------------------
# 3. Context Window Sampling
# ---------------------------
def generate_cbow_data(tokens, context_size):
    data = []
    for i in range(context_size, len(tokens) - context_size):
        context = [tokens[j] for j in range(i - context_size, i + context_size + 1) if j != i]
        target = tokens[i]
        data.append((context, target))
    return data

def generate_skipgram_data(tokens, context_size):
    data = []
    for i in range(context_size, len(tokens) - context_size):
        target = tokens[i]
        context = [tokens[j] for j in range(i - context_size, i + context_size + 1) if j != i]
        for ctx_word in context:
            data.append((target, ctx_word))
    return data

# ---------------------------
# 4. Model Definitions
# ---------------------------
class CBOWModel(nn.Module):
    def __init__(self, vocab_size, embedding_dim, context_size):
        super().__init__()
        self.embeddings = nn.Embedding(vocab_size, embedding_dim)
        self.linear1 = nn.Linear(context_size * 2 * embedding_dim, 128)
        self.linear2 = nn.Linear(128, vocab_size)

    def forward(self, inputs):
        embeds = self.embeddings(inputs).view(1, -1)
        out = torch.relu(self.linear1(embeds))
        out = self.linear2(out)
        log_probs = torch.log_softmax(out, dim=1)
        return log_probs

class SkipgramModel(nn.Module):
    def __init__(self, vocab_size, embedding_dim):
        super().__init__()
        self.embeddings = nn.Embedding(vocab_size, embedding_dim)
        self.linear1 = nn.Linear(embedding_dim, 128)
        self.linear2 = nn.Linear(128, vocab_size)

    def forward(self, input_word):
        embeds = self.embeddings(input_word)
        out = torch.relu(self.linear1(embeds))
        out = self.linear2(out)
        log_probs = torch.log_softmax(out, dim=1)
        return log_probs

# ---------------------------
# 5. Training Loop
# ---------------------------
def train_cbow(model, data, word_to_ix, epochs, lr, device):
    loss_function = nn.NLLLoss()
    optimizer = optim.Adam(model.parameters(), lr=lr)
    model.to(device)
    for epoch in range(epochs):
        total_loss = 0
        for context, target in data:
            context_idxs = torch.tensor([word_to_ix[w] for w in context], dtype=torch.long).to(device)
            target_idx = torch.tensor([word_to_ix[target]], dtype=torch.long).to(device)
            model.zero_grad()
            log_probs = model(context_idxs)
            loss = loss_function(log_probs, target_idx)
            loss.backward()
            optimizer.step()
            total_loss += loss.item()
        print(f"Epoch {epoch+1}/{epochs}, Loss: {total_loss:.4f}")

def train_skipgram(model, data, word_to_ix, epochs, lr, device):
    loss_function = nn.NLLLoss()
    optimizer = optim.Adam(model.parameters(), lr=lr)
    model.to(device)
    for epoch in range(epochs):
        total_loss = 0
        for target, context in data:
            target_idx = torch.tensor([word_to_ix[target]], dtype=torch.long).to(device)
            context_idx = torch.tensor([word_to_ix[context]], dtype=torch.long).to(device)
            model.zero_grad()
            log_probs = model(target_idx)
            loss = loss_function(log_probs, context_idx)
            loss.backward()
            optimizer.step()
            total_loss += loss.item()
        print(f"Epoch {epoch+1}/{epochs}, Loss: {total_loss:.4f}")

# ---------------------------
# 6. Save Embeddings to .txt
# ---------------------------
def save_embeddings_txt(model, ix_to_word, out_path):
    embeddings = model.embeddings.weight.data.cpu().numpy()
    with open(out_path, "w", encoding="utf-8") as f:
        for idx, word in ix_to_word.items():
            vector_str = " ".join(map(str, embeddings[idx]))
            f.write(f"{word} {vector_str}\n")
    print(f"Saved embeddings to {out_path}")

# ---------------------------
# 7. Convert to .magnitude
# ---------------------------
def convert_to_magnitude(txt_path, magnitude_path):
    try:
        subprocess.run([
            sys.executable, "-m", "pymagnitude.converter",
            "-i", txt_path,
            "-o", magnitude_path
        ], check=True)
        print(f"Converted to Magnitude file: {magnitude_path}")
    except Exception as e:
        print(f"Error converting to Magnitude: {e}")

# ---------------------------
# 8. Main CLI
# ---------------------------
def main():
    parser = argparse.ArgumentParser(description="PyTorch Word2Vec (CBOW/Skip-gram) with Magnitude Export")
    parser.add_argument("--corpus", type=str, required=True, help="Path to input text corpus")
    parser.add_argument("--arch", type=str, choices=["cbow", "skipgram"], default="cbow", help="Architecture: cbow or skipgram")
    parser.add_argument("--embedding_dim", type=int, default=100, help="Embedding dimension (hyperparameter)")
    parser.add_argument("--context_size", type=int, default=2, help="Context window size")
    parser.add_argument("--epochs", type=int, default=5, help="Number of training epochs")
    parser.add_argument("--lr", type=float, default=0.001, help="Learning rate")
    parser.add_argument("--min_count", type=int, default=1, help="Minimum word frequency for vocab")
    parser.add_argument("--output", type=str, default="embeddings", help="Output file prefix")
    parser.add_argument("--device", type=str, default="cpu", help="Device: cpu or cuda")
    parser.add_argument("--regex", type=str, default=r'[^a-zäöüß\s]', help="Regex pattern for text preprocessing")
    args = parser.parse_args()

    # 1. Load and preprocess corpus
    with open(args.corpus, "r", encoding="utf-8") as f:
        text = f.read()
    tokens = preprocess(text, args.regex)
    print(f"Corpus loaded: {len(tokens)} tokens")

    # 2. Build vocab
    vocab, word_to_ix, ix_to_word = build_vocab(tokens, min_count=args.min_count)
    print(f"Vocabulary size: {len(vocab)}")

    # 3. Generate training data
    if args.arch == "cbow":
        data = generate_cbow_data(tokens, args.context_size)
        print(f"CBOW training pairs: {len(data)}")
        model = CBOWModel(len(vocab), args.embedding_dim, args.context_size)
        train_cbow(model, data, word_to_ix, args.epochs, args.lr, args.device)
    else:
        data = generate_skipgram_data(tokens, args.context_size)
        print(f"Skip-gram training pairs: {len(data)}")
        model = SkipgramModel(len(vocab), args.embedding_dim)
        train_skipgram(model, data, word_to_ix, args.epochs, args.lr, args.device)

    # 4. Save embeddings to .txt
    txt_path = f"{args.output}.txt"
    save_embeddings_txt(model, ix_to_word, txt_path)

    # 5. Convert to .magnitude (currently does not work due to issues with gensim)
    # magnitude_path = f"{args.output}.magnitude"
    # convert_to_magnitude(txt_path, magnitude_path)

if __name__ == "__main__":
    main()
