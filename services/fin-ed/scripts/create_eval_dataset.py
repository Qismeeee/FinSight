#!/usr/bin/env python3
"""
Evaluation Dataset Creator - Interactive tool for creating RAG evaluation datasets.

Helps annotate queries with:
- Expected relevant chunk IDs
- Expected answer text
- Category labels

Usage:
    python -m scripts.create_eval_dataset --output data/eval_dataset.jsonl
    python -m scripts.create_eval_dataset --output data/eval_dataset.jsonl --interactive
"""

import asyncio
import argparse
import json
import sys
from pathlib import Path
from typing import List, Dict, Any, Optional

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.core.config import get_settings
from app.core.retrieval.pgvector_store import PgVectorStore
from app.core.retrieval.hybrid_retriever import HybridRetriever
from app.core.embeddings.gemma_onnx_embedder import GemmaONNXEmbedder
from app.core.reranker.cross_encoder_onnx import CrossEncoderONNXReranker

import logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class EvalDatasetCreator:
    """Interactive evaluation dataset creator."""
    
    def __init__(self, database_url: str):
        """Initialize creator with database connection."""
        self.database_url = database_url
        self.vector_store = PgVectorStore(database_url=database_url)
        self.embedder = None
        self.retriever = None
    
    async def initialize(self):
        """Initialize components."""
        await self.vector_store.connect()
        
        # Initialize embedder
        self.embedder = GemmaONNXEmbedder()
        self.embedder.initialize()
        
        # Initialize reranker
        reranker = CrossEncoderONNXReranker()
        reranker.initialize()
        
        # Initialize retriever for search assistance
        self.retriever = HybridRetriever(
            vector_store=self.vector_store,
            embedder=self.embedder,
            reranker=reranker
        )
        
        logger.info("Dataset creator initialized")
    
    async def close(self):
        """Cleanup resources."""
        await self.vector_store.close()
    
    async def search_chunks(self, query: str, top_k: int = 10) -> List[Dict]:
        """
        Search for relevant chunks to help with annotation.
        
        Args:
            query: Search query
            top_k: Number of results
            
        Returns:
            List of chunks with IDs and text
        """
        results = await self.retriever.retrieve(query=query, top_k=top_k)
        
        chunks = []
        for result in results:
            chunks.append({
                'id': result.chunk_id,
                'text': result.text[:200] + '...' if len(result.text) > 200 else result.text,
                'score': result.final_score,
                'document_title': result.metadata.get('document_title', 'Unknown')
            })
        
        return chunks
    
    async def create_example_interactive(self) -> Optional[Dict[str, Any]]:
        """
        Create a single evaluation example interactively.
        
        Returns:
            Evaluation example dict or None if cancelled
        """
        print("\n" + "="*80)
        print("CREATE EVALUATION EXAMPLE")
        print("="*80)
        
        # Get query
        query = input("\nEnter query (or 'quit' to exit): ").strip()
        if query.lower() in ['quit', 'exit', 'q']:
            return None
        
        if not query:
            print("Query cannot be empty")
            return None
        
        # Search for relevant chunks
        print(f"\nSearching for relevant chunks...")
        chunks = await self.search_chunks(query, top_k=20)
        
        print(f"\nFound {len(chunks)} chunks:")
        for i, chunk in enumerate(chunks):
            print(f"\n[{i}] ID: {chunk['id']} | Score: {chunk['score']:.3f}")
            print(f"    Doc: {chunk['document_title']}")
            print(f"    Text: {chunk['text']}")
        
        # Select relevant chunks
        print("\nEnter relevant chunk IDs (comma-separated, e.g., 0,2,5):")
        print("Or enter chunk IDs directly (e.g., 123,456,789):")
        selection = input("Relevant chunks: ").strip()
        
        expected_chunk_ids = []
        if selection:
            try:
                # Try parsing as indices first
                indices = [int(x.strip()) for x in selection.split(',')]
                
                # Check if these are indices or direct IDs
                if all(0 <= idx < len(chunks) for idx in indices):
                    # These are indices
                    expected_chunk_ids = [chunks[idx]['id'] for idx in indices]
                else:
                    # These are direct IDs
                    expected_chunk_ids = indices
                
            except ValueError:
                print("Invalid input. Skipping chunk IDs.")
        
        # Get category
        print("\nAvailable categories: budgeting, saving, investing, loans, insurance, retirement, general")
        category = input("Category (default: general): ").strip() or "general"
        
        # Get expected answer (optional)
        print("\nEnter expected answer (optional, press Enter to skip):")
        expected_answer = input("> ").strip() or None
        
        # Create example
        example = {
            'query': query,
            'expected_chunk_ids': expected_chunk_ids,
            'category': category
        }
        
        if expected_answer:
            example['expected_answer'] = expected_answer
        
        # Confirm
        print("\n" + "-"*80)
        print("EXAMPLE PREVIEW:")
        print(json.dumps(example, indent=2, ensure_ascii=False))
        print("-"*80)
        
        confirm = input("Save this example? (y/n): ").strip().lower()
        if confirm == 'y':
            return example
        else:
            print("Example discarded")
            return None
    
    async def create_from_template(self, template_queries: List[str]) -> List[Dict[str, Any]]:
        """
        Create evaluation examples from a list of template queries.
        
        This will search for relevant chunks automatically but requires
        manual verification.
        
        Args:
            template_queries: List of queries to create examples for
            
        Returns:
            List of evaluation examples
        """
        examples = []
        
        for query in template_queries:
            print(f"\nProcessing: {query}")
            
            # Search for chunks
            chunks = await self.search_chunks(query, top_k=5)
            
            # Auto-select top 3 relevant chunks
            chunk_ids = [chunk['id'] for chunk in chunks[:3]]
            
            example = {
                'query': query,
                'expected_chunk_ids': chunk_ids,
                'category': 'general'  # Default category
            }
            
            examples.append(example)
            print(f"  → Created with {len(chunk_ids)} chunks")
        
        return examples


def load_template_queries(filepath: str) -> List[str]:
    """Load queries from text file (one per line)."""
    queries = []
    with open(filepath, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith('#'):
                queries.append(line)
    return queries


async def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(description="Create RAG evaluation dataset")
    parser.add_argument(
        '--output',
        required=True,
        help='Output JSONL file path'
    )
    parser.add_argument(
        '--interactive',
        action='store_true',
        help='Interactive mode (prompt for each example)'
    )
    parser.add_argument(
        '--template',
        help='Template file with queries (one per line)'
    )
    
    args = parser.parse_args()
    
    # Initialize creator
    settings = get_settings()
    creator = EvalDatasetCreator(database_url=settings.DATABASE_URL)
    await creator.initialize()
    
    examples = []
    
    try:
        if args.interactive:
            # Interactive mode
            print("Interactive evaluation dataset creator")
            print("Enter queries and annotate relevant chunks\n")
            
            while True:
                example = await creator.create_example_interactive()
                if example is None:
                    break
                examples.append(example)
                
                print(f"\n✓ Example added. Total: {len(examples)}")
        
        elif args.template:
            # Template mode
            queries = load_template_queries(args.template)
            print(f"Loaded {len(queries)} template queries")
            
            examples = await creator.create_from_template(queries)
        
        else:
            print("Please specify either --interactive or --template")
            return 1
        
        # Save to file
        if examples:
            output_path = Path(args.output)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            
            with open(output_path, 'w', encoding='utf-8') as f:
                for example in examples:
                    f.write(json.dumps(example, ensure_ascii=False) + '\n')
            
            print(f"\n✓ Saved {len(examples)} examples to {args.output}")
        else:
            print("\nNo examples created")
        
        return 0
        
    finally:
        await creator.close()


if __name__ == '__main__':
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
