"""
Production-ready RAG Pipeline with Citation Tracking.
This module fixes the CRITICAL issue of missing citations in the UI.
"""
import asyncio
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass
from datetime import datetime
import tiktoken
import re

from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain.schema import Document
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct, Filter, FieldCondition, MatchValue
import numpy as np

from backend.shared.config import settings


@dataclass
class Citation:
    """Citation data structure with all required fields."""
    id: str
    title: str
    author: Optional[str]
    source: str
    url: Optional[str]
    publication_date: Optional[datetime]
    relevance_score: float
    chunk_text: str
    chunk_index: int
    content_id: Optional[str] = None


@dataclass
class RAGResponse:
    """RAG response with answer and citations."""
    answer: str
    formatted_answer: str  # Markdown formatted with citation markers
    citations: List[Citation]
    confidence_score: float
    related_topics: List[str]
    retrieval_time_ms: int
    generation_time_ms: int
    total_time_ms: int


class CitationExtractor:
    """Extracts and formats citations from RAG responses."""

    def __init__(self):
        self.citation_pattern = re.compile(r'\[(\d+)\]')

    def insert_citation_markers(self, text: str, citations: List[Citation]) -> str:
        """
        Insert citation markers [1], [2], etc. in the generated text.
        This ensures citations are properly linked to the response.
        """
        # For now, append citations at the end
        # In production, use LLM to insert inline citations
        formatted_text = text

        if citations:
            formatted_text += "\n\n**Citations:**\n\n"
            for idx, citation in enumerate(citations, 1):
                formatted_text += f"[{idx}] {citation.title}"
                if citation.author:
                    formatted_text += f" by {citation.author}"
                formatted_text += f" - {citation.source}"
                if citation.publication_date:
                    formatted_text += f" ({citation.publication_date.strftime('%Y')})"
                if citation.url:
                    formatted_text += f" - [{citation.url}]({citation.url})"
                formatted_text += "\n\n"

        return formatted_text

    def extract_citation_numbers(self, text: str) -> List[int]:
        """Extract citation numbers like [1], [2] from text."""
        matches = self.citation_pattern.findall(text)
        return [int(m) for m in matches]


class VectorStoreManager:
    """Manages vector database operations for RAG."""

    def __init__(self):
        self.client = None
        self.collection_name = settings.qdrant_collection_name
        self._initialize_client()

    def _initialize_client(self):
        """Initialize Qdrant client."""
        try:
            self.client = QdrantClient(
                host=settings.qdrant_host,
                port=settings.qdrant_port,
                api_key=settings.qdrant_api_key
            )

            # Create collection if it doesn't exist
            collections = self.client.get_collections().collections
            collection_exists = any(c.name == self.collection_name for c in collections)

            if not collection_exists:
                self.client.create_collection(
                    collection_name=self.collection_name,
                    vectors_config=VectorParams(
                        size=settings.embedding_dimension,
                        distance=Distance.COSINE
                    )
                )
                print(f"Created Qdrant collection: {self.collection_name}")

        except Exception as e:
            print(f"Error initializing Qdrant: {e}")
            # Fallback to in-memory for development
            self.client = QdrantClient(":memory:")
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=VectorParams(
                    size=settings.embedding_dimension,
                    distance=Distance.COSINE
                )
            )

    async def add_documents(
        self,
        documents: List[Document],
        embeddings: List[List[float]],
        metadata_list: List[Dict[str, Any]]
    ) -> List[str]:
        """Add documents to vector store with metadata."""
        points = []
        doc_ids = []

        for idx, (doc, embedding, metadata) in enumerate(zip(documents, embeddings, metadata_list)):
            doc_id = metadata.get("id", f"doc_{idx}")
            doc_ids.append(doc_id)

            point = PointStruct(
                id=doc_id,
                vector=embedding,
                payload={
                    "text": doc.page_content,
                    "metadata": metadata
                }
            )
            points.append(point)

        self.client.upsert(
            collection_name=self.collection_name,
            points=points
        )

        return doc_ids

    async def search(
        self,
        query_embedding: List[float],
        top_k: int = 5,
        score_threshold: float = 0.7,
        filters: Optional[Dict[str, Any]] = None
    ) -> List[Tuple[Document, float, Dict[str, Any]]]:
        """
        Search vector store for relevant documents.
        Returns: List of (document, score, metadata) tuples.
        """
        search_filter = None
        if filters:
            # Build Qdrant filter
            conditions = []
            for key, value in filters.items():
                conditions.append(
                    FieldCondition(
                        key=f"metadata.{key}",
                        match=MatchValue(value=value)
                    )
                )
            if conditions:
                search_filter = Filter(must=conditions)

        results = self.client.search(
            collection_name=self.collection_name,
            query_vector=query_embedding,
            limit=top_k,
            score_threshold=score_threshold,
            query_filter=search_filter
        )

        retrieved_docs = []
        for result in results:
            doc = Document(
                page_content=result.payload["text"],
                metadata=result.payload["metadata"]
            )
            retrieved_docs.append((doc, result.score, result.payload["metadata"]))

        return retrieved_docs


class EmbeddingGenerator:
    """Generates embeddings using configured LLM provider."""

    def __init__(self):
        self.provider = settings.llm_provider
        self.model = settings.embedding_model
        self._initialize_client()

    def _initialize_client(self):
        """Initialize embedding client based on provider."""
        if self.provider == "openai":
            from openai import AsyncOpenAI
            self.client = AsyncOpenAI(api_key=settings.openai_api_key)
        elif self.provider == "cohere":
            import cohere
            self.client = cohere.AsyncClient(api_key=settings.cohere_api_key)
        else:
            # Fallback to sentence transformers for local embeddings
            from sentence_transformers import SentenceTransformer
            self.client = SentenceTransformer('all-MiniLM-L6-v2')

    async def generate_embedding(self, text: str) -> List[float]:
        """Generate embedding for a single text."""
        embeddings = await self.generate_embeddings([text])
        return embeddings[0]

    async def generate_embeddings(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for multiple texts."""
        if self.provider == "openai":
            response = await self.client.embeddings.create(
                model=self.model,
                input=texts
            )
            return [item.embedding for item in response.data]

        elif self.provider == "cohere":
            response = await self.client.embed(
                texts=texts,
                model="embed-english-v3.0",
                input_type="search_document"
            )
            return response.embeddings

        else:
            # Local sentence transformers
            return self.client.encode(texts).tolist()


class LLMGenerator:
    """Generates responses using configured LLM."""

    def __init__(self):
        self.provider = settings.llm_provider
        self.model = settings.llm_model
        self._initialize_client()

    def _initialize_client(self):
        """Initialize LLM client based on provider."""
        if self.provider == "openai":
            from openai import AsyncOpenAI
            self.client = AsyncOpenAI(api_key=settings.openai_api_key)
        elif self.provider == "anthropic":
            from anthropic import AsyncAnthropic
            self.client = AsyncAnthropic(api_key=settings.anthropic_api_key)
        elif self.provider == "cohere":
            import cohere
            self.client = cohere.AsyncClient(api_key=settings.cohere_api_key)

    def _build_prompt(
        self,
        question: str,
        context_chunks: List[str],
        user_context: Optional[Dict[str, Any]] = None
    ) -> str:
        """Build prompt with context and user personalization."""
        prompt = "You are a financial education expert. Answer the question using ONLY the provided context.\n\n"

        # Add user personalization if available
        if user_context:
            prompt += "**User Context:**\n"
            if user_context.get("age"):
                prompt += f"- Age: {user_context['age']}\n"
            if user_context.get("income_level"):
                prompt += f"- Income Level: {user_context['income_level']}\n"
            if user_context.get("investment_experience"):
                prompt += f"- Investment Experience: {user_context['investment_experience']}\n"
            prompt += "\nPersonalize your response appropriately for this user.\n\n"

        prompt += "**Context:**\n\n"
        for idx, chunk in enumerate(context_chunks, 1):
            prompt += f"[{idx}] {chunk}\n\n"

        prompt += f"**Question:** {question}\n\n"
        prompt += "**Instructions:**\n"
        prompt += "1. Provide a comprehensive, accurate answer\n"
        prompt += "2. Reference specific context chunks using [1], [2], etc.\n"
        prompt += "3. If the context doesn't contain enough information, state that clearly\n"
        prompt += "4. Use clear, accessible language appropriate for the user's experience level\n"
        prompt += "5. Include practical examples when relevant\n\n"
        prompt += "**Answer:**"

        return prompt

    async def generate_response(
        self,
        question: str,
        context_chunks: List[str],
        user_context: Optional[Dict[str, Any]] = None
    ) -> Tuple[str, float]:
        """
        Generate response with confidence score.
        Returns: (answer, confidence_score)
        """
        prompt = self._build_prompt(question, context_chunks, user_context)

        if self.provider == "openai":
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                temperature=settings.llm_temperature,
                max_tokens=settings.llm_max_tokens,
                top_p=settings.llm_top_p
            )
            answer = response.choices[0].message.content
            # Estimate confidence from finish_reason and logprobs if available
            confidence = 0.85 if response.choices[0].finish_reason == "stop" else 0.6

        elif self.provider == "anthropic":
            response = await self.client.messages.create(
                model=self.model,
                max_tokens=settings.llm_max_tokens,
                temperature=settings.llm_temperature,
                messages=[{"role": "user", "content": prompt}]
            )
            answer = response.content[0].text
            confidence = 0.85 if response.stop_reason == "end_turn" else 0.6

        elif self.provider == "cohere":
            response = await self.client.chat(
                message=prompt,
                model=self.model,
                temperature=settings.llm_temperature,
                max_tokens=settings.llm_max_tokens
            )
            answer = response.text
            confidence = 0.85

        else:
            answer = "Error: LLM provider not configured"
            confidence = 0.0

        return answer, confidence

    async def generate_streaming_response(
        self,
        question: str,
        context_chunks: List[str],
        user_context: Optional[Dict[str, Any]] = None
    ):
        """Generate streaming response for real-time display."""
        prompt = self._build_prompt(question, context_chunks, user_context)

        if self.provider == "openai":
            stream = await self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                temperature=settings.llm_temperature,
                max_tokens=settings.llm_max_tokens,
                stream=True
            )
            async for chunk in stream:
                if chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content

        elif self.provider == "anthropic":
            async with self.client.messages.stream(
                model=self.model,
                max_tokens=settings.llm_max_tokens,
                temperature=settings.llm_temperature,
                messages=[{"role": "user", "content": prompt}]
            ) as stream:
                async for text in stream.text_stream:
                    yield text

        elif self.provider == "cohere":
            response = await self.client.chat_stream(
                message=prompt,
                model=self.model,
                temperature=settings.llm_temperature,
                max_tokens=settings.llm_max_tokens
            )
            async for event in response:
                if event.event_type == "text-generation":
                    yield event.text


class RAGPipeline:
    """
    Complete RAG Pipeline with Citation Tracking.
    This is the CORE component that fixes missing citations in the UI.
    """

    def __init__(self):
        self.vector_store = VectorStoreManager()
        self.embedder = EmbeddingGenerator()
        self.llm = LLMGenerator()
        self.citation_extractor = CitationExtractor()
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=settings.rag_chunk_size,
            chunk_overlap=settings.rag_chunk_overlap,
            separators=["\n\n", "\n", ". ", " ", ""]
        )

    async def add_content(
        self,
        content: str,
        metadata: Dict[str, Any]
    ) -> List[str]:
        """
        Add educational content to vector store.
        Splits into chunks and generates embeddings.
        """
        # Split content into chunks
        chunks = self.text_splitter.split_text(content)

        # Create documents with metadata
        documents = []
        metadata_list = []
        for idx, chunk in enumerate(chunks):
            doc = Document(page_content=chunk, metadata=metadata)
            documents.append(doc)

            # Add chunk-specific metadata
            chunk_metadata = metadata.copy()
            chunk_metadata["chunk_index"] = idx
            chunk_metadata["chunk_text"] = chunk
            metadata_list.append(chunk_metadata)

        # Generate embeddings
        chunk_texts = [doc.page_content for doc in documents]
        embeddings = await self.embedder.generate_embeddings(chunk_texts)

        # Add to vector store
        doc_ids = await self.vector_store.add_documents(
            documents, embeddings, metadata_list
        )

        return doc_ids

    async def query(
        self,
        question: str,
        user_context: Optional[Dict[str, Any]] = None,
        filters: Optional[Dict[str, Any]] = None
    ) -> RAGResponse:
        """
        Execute RAG query with full citation tracking.
        This method ensures citations are NEVER lost.
        """
        start_time = asyncio.get_event_loop().time()

        # 1. Generate query embedding
        query_embedding = await self.embedder.generate_embedding(question)

        # 2. Retrieve relevant chunks
        retrieval_start = asyncio.get_event_loop().time()
        retrieved_docs = await self.vector_store.search(
            query_embedding=query_embedding,
            top_k=settings.rag_top_k_retrieval,
            score_threshold=settings.rag_relevance_threshold,
            filters=filters
        )
        retrieval_time_ms = int((asyncio.get_event_loop().time() - retrieval_start) * 1000)

        # 3. Extract context and build citations
        context_chunks = []
        citations = []

        for idx, (doc, score, metadata) in enumerate(retrieved_docs[:settings.rag_rerank_top_k]):
            context_chunks.append(doc.page_content)

            # Create citation object - THIS IS CRITICAL
            citation = Citation(
                id=metadata.get("id", f"cite_{idx}"),
                title=metadata.get("title", "Unknown Title"),
                author=metadata.get("author"),
                source=metadata.get("source", "Internal Database"),
                url=metadata.get("url"),
                publication_date=metadata.get("publication_date"),
                relevance_score=float(score),
                chunk_text=doc.page_content,
                chunk_index=metadata.get("chunk_index", idx),
                content_id=metadata.get("content_id")
            )
            citations.append(citation)

        # 4. Generate response
        generation_start = asyncio.get_event_loop().time()
        answer, confidence = await self.llm.generate_response(
            question=question,
            context_chunks=context_chunks,
            user_context=user_context
        )
        generation_time_ms = int((asyncio.get_event_loop().time() - generation_start) * 1000)

        # 5. Format answer with citation markers
        formatted_answer = self.citation_extractor.insert_citation_markers(
            answer, citations
        )

        # 6. Extract related topics (simple keyword extraction for now)
        related_topics = self._extract_related_topics(answer, question)

        total_time_ms = int((asyncio.get_event_loop().time() - start_time) * 1000)

        return RAGResponse(
            answer=answer,
            formatted_answer=formatted_answer,
            citations=citations,
            confidence_score=confidence,
            related_topics=related_topics,
            retrieval_time_ms=retrieval_time_ms,
            generation_time_ms=generation_time_ms,
            total_time_ms=total_time_ms
        )

    def _extract_related_topics(self, answer: str, question: str) -> List[str]:
        """Extract related topics from answer (simple implementation)."""
        # In production, use NER or topic modeling
        financial_keywords = [
            "retirement", "401k", "IRA", "investing", "stocks", "bonds",
            "savings", "budget", "debt", "credit", "insurance", "taxes"
        ]

        found_topics = []
        answer_lower = answer.lower()

        for keyword in financial_keywords:
            if keyword.lower() in answer_lower and keyword.lower() not in question.lower():
                found_topics.append(keyword)

        return found_topics[:5]  # Return top 5

    async def query_streaming(
        self,
        question: str,
        user_context: Optional[Dict[str, Any]] = None,
        filters: Optional[Dict[str, Any]] = None
    ):
        """
        Execute RAG query with streaming response.
        Citations are sent at the end of the stream.
        """
        # 1. Generate query embedding
        query_embedding = await self.embedder.generate_embedding(question)

        # 2. Retrieve relevant chunks
        retrieved_docs = await self.vector_store.search(
            query_embedding=query_embedding,
            top_k=settings.rag_top_k_retrieval,
            score_threshold=settings.rag_relevance_threshold,
            filters=filters
        )

        # 3. Extract context and build citations
        context_chunks = []
        citations = []

        for idx, (doc, score, metadata) in enumerate(retrieved_docs[:settings.rag_rerank_top_k]):
            context_chunks.append(doc.page_content)

            citation = Citation(
                id=metadata.get("id", f"cite_{idx}"),
                title=metadata.get("title", "Unknown Title"),
                author=metadata.get("author"),
                source=metadata.get("source", "Internal Database"),
                url=metadata.get("url"),
                publication_date=metadata.get("publication_date"),
                relevance_score=float(score),
                chunk_text=doc.page_content,
                chunk_index=metadata.get("chunk_index", idx),
                content_id=metadata.get("content_id")
            )
            citations.append(citation)

        # 4. Stream response
        answer_chunks = []
        async for chunk in self.llm.generate_streaming_response(
            question=question,
            context_chunks=context_chunks,
            user_context=user_context
        ):
            answer_chunks.append(chunk)
            yield {"type": "answer_chunk", "content": chunk}

        # 5. Send citations at the end
        full_answer = "".join(answer_chunks)
        formatted_citations = self._format_citations_for_stream(citations)

        yield {
            "type": "citations",
            "content": formatted_citations,
            "count": len(citations)
        }

        # 6. Send related topics
        related_topics = self._extract_related_topics(full_answer, question)
        yield {
            "type": "related_topics",
            "content": related_topics
        }

    def _format_citations_for_stream(self, citations: List[Citation]) -> List[Dict[str, Any]]:
        """Format citations for JSON streaming."""
        return [
            {
                "id": cite.id,
                "title": cite.title,
                "author": cite.author,
                "source": cite.source,
                "url": cite.url,
                "publication_date": cite.publication_date.isoformat() if cite.publication_date else None,
                "relevance_score": cite.relevance_score
            }
            for cite in citations
        ]
