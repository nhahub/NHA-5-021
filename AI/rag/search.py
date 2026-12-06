"""Hybrid ranking with a corpus-fitted vocabulary and learned nonnegative feature weights."""
import numpy as np
from AI.rag.corpus import terms

class Search:
    def __init__(self, passages, windows, vectors, idf, question_vectors):
        self.windows = windows
        self.passages = passages
        self.vectors = vectors
        self.question_vectors = question_vectors
        self.parents = [w["passage"] for w in windows]
        self.idf = idf
        self.words = [terms(w["text"]) for w in windows]
        self.titles = [terms(p["title"]) for p in passages]

    def features(self, question, embedding):
        query = terms(question)
        weights = {t: self.idf.get(t, 8.) for t in query}
        total = sum(weights.values()) or 1.
        def coverage(words):
            return sum(weights[t] for t in query.intersection(words)) / total
        titles = [coverage(title) for title in self.titles]
        return np.column_stack((
            self.vectors @ embedding,
            [coverage(words) for words in self.words],
            [titles[w["passage"]] for w in self.windows],
            (self.question_vectors @ embedding)[self.parents],
        ))
