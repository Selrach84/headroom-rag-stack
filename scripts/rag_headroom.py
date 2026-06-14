#!/usr/bin/env python3
"""
rag_headroom.py — portable RAG + Headroom funnel over any folder of .md files.

Stage 1  RAG (built-in BM25)        : N docs -> top-K relevant docs
Stage 2  Headroom relevance scorer  : each doc -> only query-relevant blocks

No external RAG service needed — a small BM25 retriever is included so the repo
runs out of the box. To plug your own retriever (e.g. an embedding/graph RAG),
replace rag_paths() to return a list of file paths for a query.

Usage:
  python3 scripts/rag_headroom.py "your question" ./sample_docs --k 4 [--report]
"""
import sys, os, re, glob, math, argparse
from collections import Counter

def toks(s):
    try:
        import tiktoken
        return len(tiktoken.get_encoding("cl100k_base").encode(s))
    except Exception:
        return max(1, len(s) // 4)

# ---------- Stage 1: built-in BM25 retrieval (swap this for your own RAG) ----------
def _tok(s): return re.findall(r"[a-z0-9]+", s.lower())

def rag_paths(query, folder, k):
    files = [f for f in glob.glob(os.path.join(folder, "**/*.md"), recursive=True)]
    docs = {f: open(f, encoding="utf-8", errors="replace").read() for f in files}
    if not docs:
        return []
    toks_by = {f: _tok(t) for f, t in docs.items()}
    N = len(docs); avgdl = sum(len(t) for t in toks_by.values()) / N
    df = Counter()
    for tl in toks_by.values():
        for term in set(tl): df[term] += 1
    q = _tok(query); k1, b = 1.5, 0.75
    scores = {}
    for f, tl in toks_by.items():
        tf = Counter(tl); dl = len(tl); s = 0.0
        for term in q:
            if term not in tf: continue
            idf = math.log(1 + (N - df[term] + 0.5) / (df[term] + 0.5))
            s += idf * (tf[term] * (k1 + 1)) / (tf[term] + k1 * (1 - b + b * dl / avgdl))
        scores[f] = s
    return [f for f, _ in sorted(scores.items(), key=lambda x: -x[1])[:k]]

# ---------- Stage 2: Headroom query-relevance pruning ----------
def split_blocks(md):
    blocks, cur = [], []
    for line in md.splitlines():
        if line.startswith("#") and cur:
            blocks.append("\n".join(cur)); cur = [line]
        else:
            cur.append(line)
    if cur: blocks.append("\n".join(cur))
    return [b for b in blocks if b.strip()]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("query")
    ap.add_argument("folder")
    ap.add_argument("--k", type=int, default=4)
    ap.add_argument("--keep-frac", type=float, default=0.35)
    ap.add_argument("--report", action="store_true")
    a = ap.parse_args()

    from headroom import create_scorer
    scorer = create_scorer(tier="bm25")

    paths = rag_paths(a.query, a.folder, a.k)
    rows, out_blocks, raw_tot, out_tot = [], [], 0, 0
    for f in paths:
        md = open(f, encoding="utf-8", errors="replace").read()
        rt = toks(md); raw_tot += rt
        blocks = split_blocks(md)
        scores = [float(getattr(scorer.score(b, a.query), "score", 0.0)) for b in blocks]
        top = max(scores) if scores else 0.0
        cutoff = max(0.05, a.keep_frac * top)
        kept = [b for i, (b, s) in enumerate(zip(blocks, scores)) if i == 0 or s >= cutoff]
        pruned = "\n".join(kept) if kept else (blocks[0] if blocks else md)
        ct = toks(pruned); out_tot += ct
        rows.append((os.path.relpath(f, a.folder), rt, ct, len(blocks), len(kept)))
        out_blocks.append(f"### {os.path.basename(f)}\n{pruned}")

    print(f"# RAG+Headroom context — query: {a.query!r}  (folder: {a.folder})")
    if not a.report:
        print("\n\n".join(out_blocks)); print("\n" + "=" * 56)
    print("TOKEN ACCOUNTING (raw -> pruned, blocks kept)")
    for name, rt, ct, nb, nk in rows:
        pct = round((rt - ct) / rt * 100, 1) if rt else 0
        print(f"  {name[:40]:<40} {rt:>6,}->{ct:>5,} ({pct:>5}%)  {nk}/{nb} blk")
    red = round((raw_tot - out_tot) / raw_tot * 100, 1) if raw_tot else 0
    print("-" * 56)
    print(f"  retrieved raw        : {raw_tot:>8,} tokens")
    print(f"  after Headroom prune : {out_tot:>8,} tokens   ({red}% saved within retrieved set)")

if __name__ == "__main__":
    main()
