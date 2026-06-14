# Architecture

Two engines, two sources of context bloat — complementary, not redundant.

## Components

| # | Layer | Component | Job | Token impact |
|---|-------|-----------|-----|--------------|
| 1 | Knowledge retrieval | RAG (BM25 built-in, or your own) | Pick top-K relevant docs from a large collection | 80–300x fewer than reading all |
| 2 | Combined funnel | `rag_headroom.py` | RAG selects docs → Headroom query-prunes within each | up to ~97% on large docs |
| 3 | Operational compressor | Headroom proxy | Compress tool outputs / reads / web / history pre-LLM | ~88% (logs/JSON), ~68% high-entropy |
| 4 | Reversible (CCR) | Headroom MCP `headroom_retrieve` | Store original; model pulls full content back on demand | safety net, no info loss |
| 5 | Quality gate | `ab_quality.py` | A/B recall: prune vs truncation | 100% recall @ ½ tokens |
| 6 | Routing | `ANTHROPIC_BASE_URL` per agent | Route agent traffic through proxy | enables 3 + 4 |

## Two axes of bloat

| Source | Owner | Why not the other |
|--------|-------|-------------------|
| Knowledge (docs/notes) | RAG | Headroom can't know which of N docs matter |
| Operational output (tool results, logs, reads, history) | Headroom | RAG never sees these — generated mid-session |

## Request lifecycle

```
question
   │
   ▼
[1] RAG ──► top-K doc paths              (N docs → K)        ~95x
   │
   ▼
[2] read ──► Headroom relevance-prune    big docs 97% cut; tight docs kept whole
   │
   ▼
agent reasons, runs tools (bash/read/grep/web)
   │
   ▼
[3] tool output ──► Headroom proxy ──► compressed ──► model   ~88%
   │                     │
   │               (original cached)
   ▼                     ▼
answer            [4] headroom_retrieve  ← full detail on demand
```

## Why it stays correct
- Last 4 messages (active turn) never compressed.
- User prompts, system, code = byte-exact.
- Only **aged** tool outputs compressed.
- CCR `headroom_retrieve` recovers originals losslessly.
- `ab_quality.py` proves 100% answer recall at half tokens (truncation = 50%).

## Notes
- Savings are content-dependent: repetitive logs/JSON ~88–97%, high-entropy ~68%, 98% = best case.
- On tight RAG results, intra-doc pruning is ~0% **by design** — it won't cut relevant content.
