"""Page-aware document indexing and transparent lexical retrieval."""
from collections import Counter
from dataclasses import dataclass
from math import log
import re

STOP = set("""a an the and or in on of to for is are was were be been it this that
what which who where when why how can could should would does do did with from
by as about at tell me please document pdf explain find show information
der die das den dem des ein eine einer eines und oder in im am auf von vom mit
für ist sind war waren wie was wer wann wo warum welche welcher welches kann
können soll bitte mir über zum zur nicht""".split())

def tokenize(text: str) -> list[str]:
    return [w for w in re.findall(r"[^\W_]+", text.casefold(), re.UNICODE)
            if w not in STOP and len(w) > 1]

@dataclass(frozen=True)
class Chunk:
    page: int
    text: str

def chunk_pages(pages: list[str], size: int = 160, overlap: int = 32) -> list[Chunk]:
    if not 0 <= overlap < size:
        raise ValueError("Overlap must be smaller than chunk size")
    result = []
    for number, page in enumerate(pages, 1):
        words = page.split()
        for start in range(0, len(words), size - overlap):
            result.append(Chunk(number, " ".join(words[start:start + size])))
            if start + size >= len(words):
                break
    return result

class DocumentIndex:
    """BM25 ranks evidence by term frequency, length and rarity."""
    def __init__(self, pages: list[str]):
        self.chunks = chunk_pages(pages)
        self.freqs = [Counter(tokenize(c.text)) for c in self.chunks]
        self.lengths = [sum(f.values()) for f in self.freqs]
        self.avg_length = sum(self.lengths) / max(len(self.chunks), 1) or 1
        self.df = Counter(term for counts in self.freqs for term in counts)

    def search(self, question: str, limit: int = 4) -> list[tuple[Chunk, float]]:
        terms = set(tokenize(question))
        if not terms or not self.chunks:
            return []
        scored = []
        n = len(self.chunks)
        for chunk, freq, length in zip(self.chunks, self.freqs, self.lengths):
            score = 0.0
            for term in terms:
                tf = freq[term]
                if tf:
                    idf = log(1 + (n - self.df[term] + 0.5) / (self.df[term] + 0.5))
                    score += idf * tf * 2.2 / (tf + 1.2 * (0.25 + 0.75 * length / self.avg_length))
            if score > 0:
                scored.append((chunk, score))
        # Favor varied evidence: at most two overlapping chunks from each page.
        selected, counts = [], Counter()
        for chunk, score in sorted(scored, key=lambda item: item[1], reverse=True):
            if counts[chunk.page] >= 2:
                continue
            selected.append((chunk, score))
            counts[chunk.page] += 1
            if len(selected) == limit:
                break
        return selected

def evidence_answer(question: str, hits: list[tuple[Chunk, float]]) -> str:
    """Return verbatim matching sentences; never invent missing information."""
    if not hits:
        return "No matching evidence was found. Try using a more specific term from the document."
    terms = set(tokenize(question))
    candidates = []
    seen = set()
    for chunk, _ in hits:
        for sentence in re.split(r"(?<=[.!?])\s+", chunk.text):
            sentence = sentence.strip()
            matches = len(terms.intersection(tokenize(sentence)))
            if matches and sentence not in seen:
                candidates.append((matches, chunk.page, sentence))
                seen.add(sentence)
    candidates.sort(key=lambda item: item[0], reverse=True)
    if not candidates:
        return "No matching passage was found."
    return "\n\n".join(f"{sentence} [p. {page}]" for _, page, sentence in candidates[:3])
