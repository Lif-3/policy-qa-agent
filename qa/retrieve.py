"""Split policy documents into sections and rank them with BM25.

No vector database: a few dozen sections fit in memory, BM25 is fast,
explainable, and good enough for policy wording. Swap in embeddings when
the corpus grows."""
import math
import os
import re
from dataclasses import dataclass
from pathlib import Path

STOP = set("a an the and or of to in on for at by is are be with as it its this that what how do does can i my we our you your "
           "if when which who will may must not no from per than more any all up".split())


@dataclass(frozen=True)
class Chunk:
    id: str        # "leave#sick-leave"
    doc: str       # "Leave Policy"
    section: str   # "Sick leave"
    text: str


def _slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def tokenize(s: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+", s.lower()) if t not in STOP]


def load_chunks(folder: str | Path | None = None) -> list[Chunk]:
    folder = Path(folder or os.getenv("DOCS_DIR", Path(__file__).resolve().parent.parent / "docs"))
    chunks: list[Chunk] = []
    for path in sorted(folder.glob("*.md")):
        title, section, lines = path.stem, None, []
        for line in path.read_text(encoding="utf-8").splitlines() + ["## "]:
            if line.startswith("# "):
                title = line[2:].strip()
            elif line.startswith("## "):
                if section and "".join(lines).strip():
                    chunks.append(Chunk(f"{path.stem}#{_slug(section)}", title, section, " ".join(l.strip() for l in lines if l.strip())))
                section, lines = line[3:].strip(), []
            else:
                lines.append(line)
    return chunks


class Index:
    def __init__(self, chunks: list[Chunk], k1: float = 1.5, b: float = 0.75):
        self.chunks, self.k1, self.b = chunks, k1, b
        self.docs = [tokenize(f"{c.doc} {c.section} {c.section} {c.text}") for c in chunks]
        self.avgdl = sum(map(len, self.docs)) / max(len(self.docs), 1)
        df: dict[str, int] = {}
        for d in self.docs:
            for t in set(d):
                df[t] = df.get(t, 0) + 1
        n = len(self.docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def search(self, query: str, k: int = 5) -> list[tuple[Chunk, float]]:
        q = tokenize(query)
        scored = []
        for chunk, d in zip(self.chunks, self.docs):
            s = 0.0
            for t in q:
                tf = d.count(t)
                if tf:
                    s += self.idf[t] * tf * (self.k1 + 1) / (tf + self.k1 * (1 - self.b + self.b * len(d) / self.avgdl))
            if s > 0:
                scored.append((chunk, round(s, 3)))
        return sorted(scored, key=lambda x: -x[1])[:k]
