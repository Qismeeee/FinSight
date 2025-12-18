#!/usr/bin/env python3
"""
Query RAG once inside fin-ed container and print answer + citations.

Usage (inside container /app):
  python scripts/query_rag_once.py --question "Làm thế nào để lập ngân sách cá nhân?"
"""

import argparse
import asyncio
import os
import sys


def _mask(s: str, keep: int = 4) -> str:
    if not s:
        return ""
    if len(s) <= keep * 2:
        return "*" * len(s)
    return f"{s[:keep]}...{s[-keep:]}"


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--question", required=True, help="User question")
    parser.add_argument("--no-init", action="store_true", help="Do not auto-initialize RAG engine")
    args = parser.parse_args()

    # Ensure imports work when called from anywhere
    sys.path.insert(0, str(os.path.dirname(os.path.dirname(__file__))))

    from app.core.rag_engine_production import production_rag_engine
    from app.schemas.education import EducationQuery

    if not args.no_init and not production_rag_engine.is_initialized:
        await production_rag_engine.initialize()

    resp = await production_rag_engine.query(EducationQuery(question=args.question))

    print("=== RAG RESULT ===")
    print(resp.answer)
    print("")
    print(f"confidence_score={getattr(resp, 'confidence_score', None)}")
    citations = getattr(resp, "citations", []) or []
    print(f"citations={len(citations)}")
    for i, c in enumerate(citations[:5], 1):
        title = getattr(c, "title", None) or getattr(c, "source", None) or "unknown"
        chunk_id = getattr(c, "chunk_id", None)
        print(f"{i}. title={title} chunk_id={chunk_id}")

    # Quick env sanity (do NOT print raw keys)
    print("")
    print("=== ENV SANITY ===")
    print(f"OPENAI_API_KEY_set={bool(os.getenv('OPENAI_API_KEY'))} ({_mask(os.getenv('OPENAI_API_KEY',''))})")
    print(f"GOOGLE_API_KEY_set={bool(os.getenv('GOOGLE_API_KEY'))} ({_mask(os.getenv('GOOGLE_API_KEY',''))})")
    print(f"DEEPSEEK_API_KEY_set={bool(os.getenv('DEEPSEEK_API_KEY'))} ({_mask(os.getenv('DEEPSEEK_API_KEY',''))})")


if __name__ == "__main__":
    asyncio.run(main())


