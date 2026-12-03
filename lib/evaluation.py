"""Evaluation Metrics - Assess retrieval quality and answer relevance."""

import logging
import os
from typing import List, Tuple, Dict, Any
from anthropic import Anthropic

logger = logging.getLogger(__name__)


class EvaluationMetrics:
    """
    Evaluate the quality of retrieved results.

    Assesses relevance, similarity scores, and determines if results meet criteria.
    """

    def __init__(
        self,
        min_similarity: float = 0.6,
        min_results: int = 1
    ):
        """
        Initialize evaluation metrics.

        Args:
            min_similarity: Minimum similarity score to consider relevant (0-1)
            min_results: Minimum number of results to consider retrieval successful
        """
        self.min_similarity = min_similarity
        self.min_results = min_results

    def evaluate_retrieval(
        self,
        results: List[Tuple[str, float, Dict[str, Any]]]
    ) -> Dict[str, Any]:
        """
        Evaluate quality of retrieval results.

        Args:
            results: List of (document, similarity, metadata) tuples

        Returns:
            Dictionary with evaluation metrics
        """
        if not results:
            return {
                "quality": "poor",
                "confidence": 0.0,
                "is_good": False,
                "reason": "No results retrieved",
                "result_count": 0,
                "avg_similarity": 0.0,
                "top_similarity": 0.0
            }

        similarities = [score for _, score, _ in results]
        avg_similarity = sum(similarities) / len(similarities)
        top_similarity = max(similarities)

        # Determine if results are good enough
        is_good = (
            len(results) >= self.min_results and
            top_similarity >= self.min_similarity
        )

        if is_good:
            quality = "excellent" if top_similarity >= 0.85 else "good"
            reason = f"Retrieved {len(results)} relevant results"
        else:
            if len(results) == 0:
                quality = "poor"
                reason = "No results found"
            elif top_similarity < self.min_similarity:
                quality = "poor"
                reason = f"Low similarity score: {top_similarity:.2f}"
            else:
                quality = "fair"
                reason = f"Limited results but sufficient relevance"

        # Calculate confidence (0-1)
        confidence = min(top_similarity, 1.0)

        return {
            "quality": quality,
            "confidence": confidence,
            "is_good": is_good,
            "reason": reason,
            "result_count": len(results),
            "avg_similarity": avg_similarity,
            "top_similarity": top_similarity
        }

    def should_fallback_to_web(
        self,
        evaluation: Dict[str, Any]
    ) -> bool:
        """
        Determine if should fall back to web search.

        Args:
            evaluation: Evaluation result dictionary

        Returns:
            True if should use web search fallback
        """
        return not evaluation.get("is_good", False)

    @staticmethod
    def format_evaluation_report(evaluation: Dict[str, Any]) -> str:
        """
        Format evaluation metrics as readable report.

        Args:
            evaluation: Evaluation result dictionary

        Returns:
            Formatted report string
        """
        report = [
            f"📊 Retrieval Evaluation",
            f"  Quality: {evaluation.get('quality', 'unknown').upper()}",
            f"  Confidence: {evaluation.get('confidence', 0):.1%}",
            f"  Results Found: {evaluation.get('result_count', 0)}",
            f"  Top Similarity: {evaluation.get('top_similarity', 0):.2f}",
            f"  Reason: {evaluation.get('reason', 'Unknown')}"
        ]
        return "\n".join(report)


class LLMEvaluator:
    """Evaluate retrieval quality using Claude LLM with system prompt."""

    def __init__(self, api_key: str = None):
        """Initialize LLM evaluator with Anthropic API key."""
        self.api_key = api_key or os.getenv("ANTHROPIC_API_KEY")
        self.client = Anthropic(api_key=self.api_key)

    def evaluate_retrieval(
        self,
        query: str,
        results: List[Tuple[str, float, Dict[str, Any]]]
    ) -> Dict[str, Any]:
        """
        Evaluate retrieval results using LLM with system prompt.

        Args:
            query: Original user query
            results: List of (document, similarity, metadata) tuples

        Returns:
            Evaluation result with quality assessment
        """
        if not results:
            return {
                "quality": "poor",
                "is_relevant": False,
                "explanation": "No results retrieved",
                "reasoning": "The search returned no documents"
            }

        formatted_results = self._format_results_for_eval(results)

        system_prompt = """You are an expert evaluator of document retrieval quality.
Your task is to assess whether the retrieved results are relevant and sufficient to answer the user's query.
Provide a JSON response with:
- quality: "excellent" (highly relevant, comprehensive), "good" (relevant and useful), "poor" (irrelevant or insufficient)
- is_relevant: boolean indicating if results answer the query
- explanation: brief explanation of your assessment
- reasoning: detailed reasoning for your decision"""

        user_message = f"""Query: {query}

Retrieved Results:
{formatted_results}

Based on these results, evaluate their relevance and quality."""

        message = self.client.messages.create(
            model=os.getenv("ANTHROPIC_MODEL", "claude-3-haiku-20240307"),
            max_tokens=500,
            system=system_prompt,
            messages=[{"role": "user", "content": user_message}]
        )

        response_text = message.content[0].text
        logger.info(f"LLM Evaluation: {response_text}")

        try:
            import json
            json_start = response_text.find("{")
            json_end = response_text.rfind("}") + 1
            if json_start != -1 and json_end > json_start:
                json_str = response_text[json_start:json_end]
                evaluation = json.loads(json_str)
                return evaluation
        except (json.JSONDecodeError, ValueError) as e:
            logger.error(f"Failed to parse LLM evaluation response: {e}")

        return {
            "quality": "good",
            "is_relevant": True,
            "explanation": response_text,
            "reasoning": "Could not parse structured response, using LLM assessment"
        }

    @staticmethod
    def _format_results_for_eval(
        results: List[Tuple[str, float, Dict[str, Any]]]
    ) -> str:
        """Format retrieval results for LLM evaluation."""
        formatted = []
        for i, (doc, similarity, metadata) in enumerate(results, 1):
            title = metadata.get("title", "Unknown")
            developer = metadata.get("developer", "")
            release = metadata.get("release_date", "")
            formatted.append(
                f"{i}. {title} (developer: {developer}, release: {release}, "
                f"similarity: {similarity:.3f})"
            )
        return "\n".join(formatted)


class LLMAnswerGenerator:
    """Generate final answers using Claude LLM with system prompt."""

    def __init__(self, api_key: str = None):
        """Initialize answer generator with Anthropic API key."""
        self.api_key = api_key or os.getenv("ANTHROPIC_API_KEY")
        self.client = Anthropic(api_key=self.api_key)

    def generate_answer(
        self,
        query: str,
        local_results: List[Tuple[str, float, Dict[str, Any]]] = None,
        web_results: List[Dict[str, Any]] = None,
        conversation_context: str = None
    ) -> Dict[str, Any]:
        """
        Generate final answer using LLM with system prompt.

        Args:
            query: Original user query
            local_results: Retrieved results from local database
            web_results: Results from web search fallback
            conversation_context: Prior conversation history for context

        Returns:
            Dictionary with answer and sources
        """
        system_prompt = """You are a helpful assistant that provides accurate game information.
Given retrieval results and/or web search results, synthesize a comprehensive answer to the user's query.
Structure your response as:
1. A clear, informative answer
2. List of key facts or details
3. Any relevant context

Prioritize local database results when available. If using web results, cite them appropriately.
If conversation context is provided, use it to inform your response to follow-up questions."""

        formatted_sources = self._format_sources(query, local_results, web_results)

        context_section = f"\nConversation Context:\n{conversation_context}\n" if conversation_context else ""

        user_message = f"""Query: {query}
{context_section}
{formatted_sources}

Please provide a comprehensive answer to the user's query based on the available information."""

        message = self.client.messages.create(
            model=os.getenv("ANTHROPIC_MODEL", "claude-3-haiku-20240307"),
            max_tokens=1000,
            system=system_prompt,
            messages=[{"role": "user", "content": user_message}]
        )

        answer_text = message.content[0].text
        sources = self._extract_sources(local_results, web_results)

        return {
            "answer": answer_text,
            "sources": sources
        }

    @staticmethod
    def _format_sources(
        query: str,
        local_results: List[Tuple[str, float, Dict[str, Any]]] = None,
        web_results: List[Dict[str, Any]] = None
    ) -> str:
        """Format sources for LLM answer generation."""
        formatted = []

        if local_results:
            formatted.append("Local Database Results:")
            for i, (doc, similarity, metadata) in enumerate(local_results[:3], 1):
                title = metadata.get("title", "Unknown")
                developer = metadata.get("developer", "")
                release = metadata.get("release_date", "")
                platforms = metadata.get("platforms", [])
                formatted.append(
                    f"{i}. {title} (Developer: {developer}, Release: {release}, "
                    f"Platforms: {', '.join(platforms) if platforms else 'N/A'})"
                )

        if web_results:
            formatted.append("\nWeb Search Results:")
            for i, result in enumerate(web_results[:3], 1):
                title = result.get("title", "Unknown")
                snippet = result.get("snippet", "")[:200]
                url = result.get("url", "")
                formatted.append(f"{i}. {title}\n   {snippet}\n   Source: {url}")

        return "\n".join(formatted) if formatted else "No results available"

    @staticmethod
    def _extract_sources(
        local_results: List[Tuple[str, float, Dict[str, Any]]] = None,
        web_results: List[Dict[str, Any]] = None
    ) -> List[str]:
        """Extract sources from results."""
        sources = []

        if local_results:
            for doc, sim, metadata in local_results[:2]:
                title = metadata.get("title", "Unknown")
                sources.append(f"Local database: {title}")

        if web_results:
            for result in web_results[:2]:
                url = result.get("url", "")
                if url:
                    sources.append(url)

        return sources
