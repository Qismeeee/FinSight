import logging
from typing import List, Dict, Any, Optional, AsyncGenerator
import json
import asyncio
from datetime import datetime

from transformers import (
    AutoTokenizer, 
    AutoModelForCausalLM, 
    pipeline,
    GenerationConfig
)
import torch
from langchain.schema import Document

from app.core.config import settings

logger = logging.getLogger(__name__)

class LocalLLMGenerator:
    """Local LLM generator using HuggingFace transformers"""
    
    def __init__(self):
        self.tokenizer = None
        self.model = None
        self.generator = None
        self.device = settings.llm_device
        
    async def initialize(self):
        """Initialize local LLM model"""
        try:
            logger.info(f"Loading LLM model: {settings.llm_model}")
            
            # Load tokenizer
            self.tokenizer = AutoTokenizer.from_pretrained(
                settings.llm_model,
                padding_side="left"
            )
            
            # Add pad token if not present
            if self.tokenizer.pad_token is None:
                self.tokenizer.pad_token = self.tokenizer.eos_token
            
            # Load model
            self.model = AutoModelForCausalLM.from_pretrained(
                settings.llm_model,
                torch_dtype=torch.float16 if self.device == "cuda" else torch.float32,
                device_map="auto" if self.device == "cuda" else None,
                low_cpu_mem_usage=True
            )
            
            if self.device == "cpu":
                self.model = self.model.to(self.device)
            
            # Create generation pipeline
            self.generator = pipeline(
                "text-generation",
                model=self.model,
                tokenizer=self.tokenizer,
                device=0 if self.device == "cuda" else -1,
                torch_dtype=torch.float16 if self.device == "cuda" else torch.float32
            )
            
            logger.info("LLM model loaded successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize LLM: {e}")
            # Fallback to simple rule-based generation
            self.generator = None
    
    def _build_prompt(
        self, 
        query: str, 
        context_docs: List[Document],
        system_message: str = None
    ) -> str:
        """Build RAG prompt with context"""
        
        # Default system message
        if not system_message:
            system_message = """You are a helpful financial education assistant. Answer questions based on the provided context. 
Guidelines:
- Use only information from the context
- Be accurate and helpful
- If context is insufficient, acknowledge limitations
- Keep responses under 300 words
- Use clear, accessible language"""
        
        # Build context from retrieved documents
        context_parts = []
        for i, doc in enumerate(context_docs):
            source = doc.metadata.get('source', 'Unknown')
            content = doc.page_content.strip()
            context_parts.append(f"[{i+1}] Source: {source}\n{content}")
        
        context = "\n\n".join(context_parts)
        
        # Build full prompt
        prompt = f"""System: {system_message}

Context:
{context}

Question: {query}

Answer:"""
        
        return prompt
    
    async def generate_response(
        self, 
        query: str, 
        context_docs: List[Document],
        system_message: str = None
    ) -> str:
        """Generate response using local LLM"""
        
        if not self.generator:
            # Fallback to rule-based response
            return self._fallback_response(query, context_docs)
        
        try:
            # Build prompt
            prompt = self._build_prompt(query, context_docs, system_message)
            
            # Generation config
            generation_config = GenerationConfig(
                max_new_tokens=settings.max_tokens,
                temperature=settings.temperature,
                do_sample=True,
                pad_token_id=self.tokenizer.pad_token_id,
                eos_token_id=self.tokenizer.eos_token_id,
                repetition_penalty=1.1,
                no_repeat_ngram_size=3
            )
            
            # Generate response
            output = self.generator(
                prompt,
                generation_config=generation_config,
                return_full_text=False
            )
            
            response = output[0]['generated_text'].strip()
            
            # Clean up response
            response = self._clean_response(response)
            
            return response
            
        except Exception as e:
            logger.error(f"Error generating response: {e}")
            return self._fallback_response(query, context_docs)
    
    async def generate_stream(
        self, 
        query: str, 
        context_docs: List[Document],
        system_message: str = None
    ) -> AsyncGenerator[str, None]:
        """Generate streaming response"""
        
        if not self.generator:
            # Fallback streaming
            response = self._fallback_response(query, context_docs)
            words = response.split()
            for word in words:
                yield f"data: {json.dumps({'content': word + ' '})}\n\n"
                await asyncio.sleep(0.05)
            yield f"data: {json.dumps({'done': True})}\n\n"
            return
        
        try:
            # For streaming, we'll generate the full response and simulate streaming
            # Real streaming would require more complex implementation
            response = await self.generate_response(query, context_docs, system_message)
            
            # Stream word by word
            words = response.split()
            for word in words:
                yield f"data: {json.dumps({'content': word + ' '})}\n\n"
                await asyncio.sleep(0.03)  # Faster streaming
            
            yield f"data: {json.dumps({'done': True})}\n\n"
            
        except Exception as e:
            logger.error(f"Error in streaming generation: {e}")
            yield f"data: {json.dumps({'error': 'Generation failed'})}\n\n"
    
    def _fallback_response(self, query: str, context_docs: List[Document]) -> str:
        """Fallback rule-based response when LLM is not available"""
        
        if not context_docs:
            return "I don't have specific information about that topic in my knowledge base. For personalized financial advice, please consult with a qualified financial advisor."
        
        # Combine context information
        combined_info = []
        for doc in context_docs[:3]:  # Use top 3 documents
            content = doc.page_content.strip()
            if len(content) > 200:
                content = content[:200] + "..."
            combined_info.append(content)
        
        # Simple template response
        response = f"Based on the available information: {' '.join(combined_info)}"
        
        # Add disclaimer
        response += "\n\nPlease note: This information is for educational purposes only. Consult with a qualified financial advisor for personalized advice."
        
        return response
    
    def _clean_response(self, response: str) -> str:
        """Clean and format the generated response"""
        
        # Remove common artifacts
        response = response.replace("[INST]", "").replace("[/INST]", "")
        response = response.replace("<s>", "").replace("</s>", "")
        
        # Remove repetitive patterns
        lines = response.split('\n')
        clean_lines = []
        prev_line = ""
        
        for line in lines:
            line = line.strip()
            if line and line != prev_line:  # Remove duplicates
                clean_lines.append(line)
                prev_line = line
        
        response = '\n'.join(clean_lines)
        
        # Limit length
        if len(response) > settings.max_response_length:
            response = response[:settings.max_response_length] + "..."
        
        return response.strip()
    
    def get_model_info(self) -> Dict[str, Any]:
        """Get model information"""
        return {
            "model_name": settings.llm_model,
            "device": self.device,
            "model_loaded": self.generator is not None,
            "max_tokens": settings.max_tokens,
            "temperature": settings.temperature
        }

class PromptTemplate:
    """Prompt templates for different scenarios"""
    
    FINANCIAL_QA = """You are a helpful financial education assistant. Answer questions based on the provided context.

Guidelines:
- Use only information from the context
- Be accurate and helpful
- If context is insufficient, acknowledge limitations
- Keep responses under 300 words
- Use clear, accessible language
- Do not provide specific investment advice"""
    
    FINANCIAL_ANALYSIS = """You are a financial analyst assistant. Analyze the provided information and answer the question.

Guidelines:
- Focus on factual analysis
- Use data from the context
- Explain financial concepts clearly
- Highlight key insights
- Maintain objectivity"""
    
    EDUCATIONAL_CONTENT = """You are a financial educator. Explain financial concepts in an educational manner.

Guidelines:
- Make complex topics accessible
- Use examples when helpful
- Structure information clearly
- Encourage further learning
- Emphasize practical application"""