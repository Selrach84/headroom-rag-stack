#!/usr/bin/env python3
"""
ab_quality.py — A/B proof that Headroom compression keeps answers.

Self-contained: builds a document with 8 distinctive FACTS planted at varying
depths, then for each fact-question builds context 3 ways at a MATCHED token budget:
  FULL      whole document (baseline; 100% recall, full cost)
  HEADROOM  query-relevance pruning (keep blocks scoring high vs the question)
  TRUNCATE  naive first-N-tokens, N = HEADROOM's token count (same budget)
Recall = is the exact answer string still present?

No API key, no external services. Deterministic. Run: python3 scripts/ab_quality.py
"""
import tiktoken
from headroom import create_scorer

enc = tiktoken.get_encoding("cl100k_base")
T = lambda s: len(enc.encode(s))

FACTS = [
    ("database failover threshold", "4200 milliseconds", 6),
    ("primary support email",       "ops-alpha@example.com", 23),
    ("Q3 revenue target",           "$184,500", 41),
    ("default retry count",         "7 attempts", 58),
    ("onboarding SLA",              "3 business days", 74),
    ("encryption algorithm",        "XChaCha20-Poly1305", 91),
    ("escalation phone line",       "+1-555-0142", 107),
    ("data retention window",       "395 days", 118),
]
TOPICS = ["logistics","billing","scheduling","branding","catering","parking","wifi",
          "history","mascot","newsletter","carpool","plants","music","lighting","snacks",
          "elevator","signage","recycling","fitness","library","garden","awards","travel"]

def build_doc():
    secs, fact_at = [], {pos: (k, v) for k, v, pos in FACTS}
    for i in range(120):
        t = TOPICS[i % len(TOPICS)]
        body = [f"## Section {i}: {t}",
                f"This section covers {t} guidelines and routine notes about {t} for the office.",
                f"Team members should review {t} procedures during onboarding and quarterly refreshers.",
                f"Historical context for {t} is maintained for reference and audit purposes only.",
                f"Questions about {t} can be raised in the weekly {t} sync or the shared wiki page.",
                f"The {t} working group meets monthly to keep these {t} notes current and accurate."]
        if i in fact_at:
            k, v = fact_at[i]
            body.append(f"IMPORTANT: The {k} is {v}. Record this exactly.")
        secs.append("\n".join(body))
    return "\n\n".join(secs)

def split_blocks(md):
    blocks, cur = [], []
    for line in md.splitlines():
        if line.startswith("##") and cur:
            blocks.append("\n".join(cur)); cur = [line]
        else:
            cur.append(line)
    if cur: blocks.append("\n".join(cur))
    return [b for b in blocks if b.strip()]

def headroom_prune(doc, query, scorer, keep_frac=0.35):
    blocks = split_blocks(doc)
    scores = [float(getattr(scorer.score(b, query), "score", 0.0)) for b in blocks]
    top = max(scores) if scores else 0.0
    cutoff = max(0.05, keep_frac * top)
    kept = [b for i, (b, s) in enumerate(zip(blocks, scores)) if i == 0 or s >= cutoff]
    return "\n\n".join(kept)

def truncate_to(doc, n):
    return enc.decode(enc.encode(doc)[:n])

def main():
    doc = build_doc(); full = T(doc)
    scorer = create_scorer(tier="bm25")   # lexical: sharp keep/drop separation
    qs = [(f"What is the {k}?", v) for k, v, _ in FACTS]
    hr_hit = tr_hit = hr_tok = tr_tok = 0
    print(f"Document: {full:,} tokens, {len(FACTS)} facts at depths {[p for *_, p in FACTS]} of 120 sections\n")
    print(f"{'question':<34}{'answer':<22}{'FULL':>5}{'HEADR':>7}{'TRUNC':>7}")
    for q, ans in qs:
        hr = headroom_prune(doc, q, scorer); n = T(hr); tr = truncate_to(doc, n)
        hr_tok += n; tr_tok += n
        ho, to = ans in hr, ans in tr
        hr_hit += ho; tr_hit += to
        print(f"{q[:33]:<34}{ans[:21]:<22}{'  ✓':>5}{('  ✓' if ho else '  ✗'):>7}{('  ✓' if to else '  ✗'):>7}")
    n = len(qs)
    print("\n" + "=" * 58)
    print(f"{'method':<14}{'recall':>12}{'avg tokens':>14}")
    print(f"{'FULL':<14}{f'{n}/{n} 100%':>12}{full:>14,}")
    print(f"{'HEADROOM':<14}{f'{hr_hit}/{n} {round(hr_hit/n*100)}%':>12}{round(hr_tok/n):>14,}")
    print(f"{'TRUNCATE':<14}{f'{tr_hit}/{n} {round(tr_hit/n*100)}%':>12}{round(tr_tok/n):>14,}")
    print("\nVERDICT:", "✅ Headroom keeps answers at a fraction of tokens; truncation loses them."
          if hr_hit > tr_hit and hr_hit >= n * 0.9 else "⚠️ inspect — recall not clearly better")

if __name__ == "__main__":
    main()
