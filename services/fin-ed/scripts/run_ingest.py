#!/usr/bin/env python3
"""
Quick script to run document ingestion with correct DATABASE_URL.
Bypasses .env file for easier local testing.

Usage:
    cd services/fin-ed
    python scripts/run_ingest.py
"""

import os
import sys

# Set environment variables BEFORE importing anything else
os.environ['DATABASE_URL'] = 'postgresql+asyncpg://finsight:finsight123@localhost:5555/finsight'
os.environ['SECRET_KEY'] = 'development-secret-key-at-least-32-chars-long'

# Now import and run
if __name__ == "__main__":
    from ingest_knowledge_docs import ingest_documents
    import asyncio
    asyncio.run(ingest_documents())
