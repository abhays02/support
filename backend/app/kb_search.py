import json
from pathlib import Path
from typing import List, Tuple
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import numpy as np

from app.models import KBEntry, RelatedIssue


class KBSearchEngine:
    def __init__(self, kb_path: str = None):
        if kb_path is None:
            kb_path = Path(__file__).parent.parent / "knowledge_base.json"
        
        self.entries: List[KBEntry] = []
        self.vectorizer = TfidfVectorizer(
            lowercase=True,
            stop_words='english',
            ngram_range=(1, 2),
            max_features=5000
        )
        self.tfidf_matrix = None
        self._load_kb(kb_path)
    
    def _load_kb(self, kb_path: str):
        with open(kb_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        self.entries = [KBEntry(**entry) for entry in data]
        
        documents = []
        for entry in self.entries:
            doc = f"{entry.title} {' '.join(entry.symptoms)} {' '.join(entry.tags)}"
            documents.append(doc)
        
        if documents:
            self.tfidf_matrix = self.vectorizer.fit_transform(documents)
    
    def search(self, query: str, top_k: int = 3) -> List[Tuple[KBEntry, float]]:
        if not self.entries or self.tfidf_matrix is None:
            return []
        
        query_vector = self.vectorizer.transform([query.lower()])
        similarities = cosine_similarity(query_vector, self.tfidf_matrix).flatten()
        
        top_indices = np.argsort(similarities)[::-1][:top_k]
        
        results = []
        for idx in top_indices:
            score = float(similarities[idx])
            if score > 0:
                results.append((self.entries[idx], score))
        
        return results
    
    def get_related_issues(self, query: str, top_k: int = 3) -> List[RelatedIssue]:
        search_results = self.search(query, top_k)
        
        related_issues = []
        for entry, score in search_results:
            related_issues.append(RelatedIssue(
                id=entry.id,
                title=entry.title,
                score=round(score, 3),
                suggested_steps=entry.suggested_steps,
                resolution_time=entry.resolution_time
            ))
        
        return related_issues


kb_engine = KBSearchEngine()
