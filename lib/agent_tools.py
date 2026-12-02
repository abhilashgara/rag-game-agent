"""Agent Tools - Core tools for the RAG agent workflow."""

import logging
import json
from typing import List, Dict, Any, Tuple, Optional

from .vector_store import VectorStoreManager
from .evaluation import EvaluationMetrics, LLMEvaluator, LLMAnswerGenerator
from .web_search import TavilySearchClient

logger = logging.getLogger(__name__)


class GameRetriever:
    """Tool for retrieving game information from vector database."""

    def __init__(self, vector_store: VectorStoreManager):
        """
        Initialize game retriever.

        Args:
            vector_store: VectorStoreManager instance
        """
        self.vector_store = vector_store

    def retrieve(
        self,
        query: str,
        top_k: int = 5
    ) -> List[Tuple[str, float, Dict[str, Any]]]:
        """
        Retrieve games matching the query.

        Args:
            query: Search query
            top_k: Number of results

        Returns:
            List of (document, similarity, metadata) tuples
        """
        logger.info(f"🔍 Retrieving results for: {query}")
        results = self.vector_store.search(query, top_k=top_k)
        logger.info(f"✓ Retrieved {len(results)} results")
        return results

    @staticmethod
    def format_results(
        results: List[Tuple[str, float, Dict[str, Any]]]
    ) -> str:
        """
        Format retrieval results for display.

        Args:
            results: Retrieved results

        Returns:
            Formatted string
        """
        if not results:
            return "No results found in database."

        formatted = []
        for i, (doc, similarity, metadata) in enumerate(results, 1):
            title = metadata.get("title", "Unknown")
            formatted.append(f"{i}. {title} (similarity: {similarity:.2f})")

        return "\n".join(formatted)


class ResultEvaluator:
    """Tool for evaluating retrieval quality using LLM with system prompt."""

    def __init__(self, min_similarity: float = 0.6, use_llm: bool = True):
        """
        Initialize result evaluator.

        Args:
            min_similarity: Minimum similarity threshold (kept for compatibility)
            use_llm: Whether to use LLM-based evaluation (always True)
        """
        self.evaluator = EvaluationMetrics(min_similarity=min_similarity)
        self.llm_evaluator = LLMEvaluator()

    def evaluate(
        self,
        query: str,
        results: List[Tuple[str, float, Dict[str, Any]]]
    ) -> Dict[str, Any]:
        """
        Evaluate retrieval results ONLY using LLM with system prompt.
        No manual Python code for evaluation - LLM handles all decision-making.

        Args:
            query: Original user query
            results: Retrieved results to evaluate

        Returns:
            Evaluation metrics dictionary with LLM assessment
        """
        logger.info("📊 Evaluating retrieval quality with LLM (using system prompt)...")

        try:
            # Always use LLM for evaluation - this is the core requirement
            evaluation = self.llm_evaluator.evaluate_retrieval(query, results)
            logger.info(f"✓ LLM Evaluation Complete: Quality={evaluation.get('quality', 'unknown')}")
            return evaluation
        except Exception as e:
            logger.error(f"LLM evaluation error: {e}")
            # Fallback only if LLM fails
            if not results:
                return {
                    "quality": "poor",
                    "is_relevant": False,
                    "explanation": "No results retrieved",
                    "reasoning": "The search returned no documents"
                }
            return {
                "quality": "good",
                "is_relevant": True,
                "explanation": "Retrieved results from database",
                "reasoning": "LLM evaluation unavailable; results available for synthesis"
            }

    def should_use_web_search(self, evaluation: Dict[str, Any]) -> bool:
        """
        Determine if web search fallback is needed based on LLM evaluation.

        Args:
            evaluation: LLM evaluation result

        Returns:
            True if LLM indicates insufficient quality
        """
        # Check LLM's assessment, not manual thresholds
        quality = evaluation.get("quality", "poor").lower()
        is_relevant = evaluation.get("is_relevant", False)

        # Use web search if LLM says results are poor or not relevant
        return quality == "poor" or not is_relevant


class AnswerGenerator:
    """Tool for generating final answers using LLM with system prompt."""

    def __init__(self):
        """Initialize answer generator."""
        self.generator = LLMAnswerGenerator()

    def generate(
        self,
        query: str,
        local_results: List[Tuple[str, float, Dict[str, Any]]] = None,
        web_results: List[Dict[str, Any]] = None,
        conversation_context: str = None
    ) -> Dict[str, Any]:
        """
        Generate final answer using LLM with system prompt.

        Args:
            query: User query
            local_results: Results from local database
            web_results: Results from web search
            conversation_context: Prior conversation history for context awareness

        Returns:
            Dictionary with answer and sources
        """
        logger.info("🤖 Generating answer with LLM...")
        try:
            result = self.generator.generate_answer(
                query,
                local_results,
                web_results,
                conversation_context=conversation_context
            )
            logger.info("✓ Answer generated successfully")
            return result
        except Exception as e:
            logger.warning(f"Answer generation failed: {e}; using extractive fallback")
            sources = []
            lines = [f"I could not call the LLM, but I found these relevant sources for: {query}"]
            for _, sim, meta in (local_results or [])[:3]:
                title = meta.get("title", "Unknown")
                year = meta.get("release_date", "unknown year")
                platforms = meta.get("platforms", "unknown platform")
                lines.append(f"- {title}: released in {year} for {platforms} (similarity {sim:.2f}).")
                sources.append(f"Local database: {title}")
            for item in (web_results or [])[:2]:
                lines.append(f"- Web: {item.get('title', 'Result')} — {item.get('snippet', '')[:160]}")
                if item.get("url"):
                    sources.append(item["url"])
            return {"answer": "\n".join(lines), "sources": sources}


class WebSearchTool:
    """Tool for web search fallback."""

    def __init__(self, api_key: Optional[str] = None):
        """
        Initialize web search tool.

        Args:
            api_key: Tavily API key
        """
        self.search_client = TavilySearchClient(api_key=api_key)

    def search(
        self,
        query: str,
        max_results: int = 5
    ) -> List[Dict[str, Any]]:
        """
        Perform web search.

        Args:
            query: Search query
            max_results: Maximum results

        Returns:
            List of search results
        """
        if not self.search_client.is_available():
            logger.warning("⚠️ Web search not available (API key not configured)")
            return []

        logger.info(f"🌐 Searching web for: {query}")
        results = self.search_client.search(query, max_results=max_results)
        logger.info(f"✓ Found {len(results)} web results")
        return results

    @staticmethod
    def format_web_results(results: List[Dict[str, Any]]) -> str:
        """
        Format web search results.

        Args:
            results: Web search results

        Returns:
            Formatted string
        """
        if not results:
            return "No web results found."

        formatted = []
        for i, result in enumerate(results, 1):
            title = result.get("title", "Unknown")
            url = result.get("url", "")
            snippet = result.get("snippet", "")

            formatted.append(f"{i}. {title}")
            if url:
                formatted.append(f"   Source: {url}")
            if snippet:
                formatted.append(f"   {snippet[:200]}...")

        return "\n".join(formatted)


class AgentState:
    """Maintains agent conversation state."""

    def __init__(self):
        """Initialize agent state."""
        self.query: Optional[str] = None
        self.retrieval_results: List[Tuple[str, float, Dict[str, Any]]] = []
        self.evaluation: Optional[Dict[str, Any]] = None
        self.web_results: List[Dict[str, Any]] = []
        self.final_answer: Optional[str] = None
        self.sources: List[str] = []
        self.used_fallback: bool = False
        # Conversation history - persists across reset()
        self.conversation_history: List[Dict[str, str]] = []

    def to_dict(self) -> Dict[str, Any]:
        """Convert state to dictionary."""
        return {
            "query": self.query,
            "retrieval_count": len(self.retrieval_results),
            "evaluation_quality": self.evaluation.get("quality") if self.evaluation else None,
            "web_results_count": len(self.web_results),
            "used_fallback": self.used_fallback,
            "sources": self.sources
        }

    def add_to_history(self, query: str, answer: str) -> None:
        """Add query-answer pair to conversation history."""
        self.conversation_history.append({
            "query": query,
            "answer": answer
        })

    def get_conversation_context(self) -> str:
        """Get formatted conversation history for context."""
        if not self.conversation_history:
            return "No prior context."

        context = "Prior conversation:\n"
        for item in self.conversation_history[-3:]:  # Last 3 exchanges
            context += f"Q: {item['query']}\nA: {item['answer']}\n\n"
        return context

    def reset(self) -> None:
        """Reset state for new query (but keep conversation history)."""
        self.query = None
        self.retrieval_results = []
        self.evaluation = None
        self.web_results = []
        self.final_answer = None
        self.sources = []
        self.used_fallback = False
        # Note: conversation_history is NOT reset
