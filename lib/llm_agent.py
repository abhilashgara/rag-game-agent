"""LLM-Based Agent with Tool Selection - Uses Claude to decide which tools to use."""

import logging
import json
from typing import Dict, List, Any, Optional
from anthropic import Anthropic
import os

logger = logging.getLogger(__name__)


class GameInfoAgentWithLLM:
    """
    LLM-based agent that uses Claude to automatically decide which tools to use.

    This agent uses a system prompt to guide the LLM to:
    1. First attempt retrieval from local database
    2. Evaluate if results are sufficient
    3. Fall back to web search if needed
    4. Generate final answer with citations
    """

    def __init__(self, retriever, web_search, vector_store):
        """
        Initialize LLM-based agent.

        Args:
            retriever: GameRetriever instance
            web_search: WebSearchTool instance
            vector_store: VectorStoreManager instance
        """
        self.retriever = retriever
        self.web_search = web_search
        self.vector_store = vector_store
        self.client = Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
        self.sessions = {}  # Store session data
        self.session_counter = 0

    def create_session(self) -> str:
        """Create a new session for conversation history."""
        self.session_counter += 1
        session_id = f"session_{self.session_counter}"
        self.sessions[session_id] = {
            "conversation_history": [],
            "tools_used": [],
            "results_cache": {}
        }
        logger.info(f"Created session: {session_id}")
        return session_id

    def answer_query(self, query: str, session_id: Optional[str] = None) -> Dict[str, Any]:
        """
        Answer a query using LLM-based tool selection.

        Args:
            query: User query
            session_id: Session ID for conversation memory

        Returns:
            Response with answer, sources, and tool usage
        """
        # Create session if not provided
        if session_id is None:
            session_id = self.create_session()
        elif session_id not in self.sessions:
            raise ValueError(f"Invalid session_id: {session_id}")

        session = self.sessions[session_id]

        print(f"\n{'='*70}")
        print(f"SESSION: {session_id}")
        print(f"QUERY: {query}")
        print(f"{'='*70}")

        # Get conversation context from session
        conversation_context = self._format_conversation_history(session["conversation_history"])

        # Use LLM to orchestrate tool usage
        result = self._orchestrate_with_llm(
            query,
            conversation_context,
            session
        )

        # Save to conversation history
        session["conversation_history"].append({
            "query": query,
            "answer": result["answer"],
            "tools_used": result.get("tools_used", []),
            "sources": result.get("sources", [])
        })

        return {
            "query": query,
            "answer": result["answer"],
            "sources": result.get("sources", []),
            "tools_used": result.get("tools_used", []),
            "session_id": session_id,
            "conversation_history": session["conversation_history"]
        }

    def _orchestrate_with_llm(
        self,
        query: str,
        conversation_context: str,
        session: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Use LLM to orchestrate tool usage and generate answer.

        Args:
            query: User query
            conversation_context: Prior conversation history
            session: Session data

        Returns:
            Final answer with citations
        """
        # Retrieve from local database
        eval_results = self.retriever.retrieve(query, top_k=5)

        system_prompt = """You are an expert game information assistant with access to tools.

Your task:
1. First, consider the retrieved local game database results
2. Evaluate if they sufficiently answer the user's query
3. If local results are insufficient (low relevance/quality), consider web search
4. Generate a final answer with proper citations

IMPORTANT: You MUST respond with ONLY valid JSON (no markdown, no extra text).

For each source used, include the full URL if from web search, or "Local database: [game_name]" for local results.

Respond with this exact JSON structure:
{
  "needs_web_search": boolean (true if local results insufficient),
  "evaluation": string (your assessment of local results),
  "tools_used": ["retrieval", "web_search" or "retrieval" only],
  "answer": string (comprehensive answer with citations),
  "sources": [array of source citations]
}"""

        # Format local results
        local_results_text = self._format_results_for_llm(eval_results)

        user_message = f"""Query: {query}

Conversation Context:
{conversation_context}

Local Database Results:
{local_results_text}

Please evaluate these results and generate an answer. If you determine web search is needed, I will perform it and provide those results."""

        logger.info("🤖 Calling LLM for tool orchestration...")

        try:
            message = self.client.messages.create(
                model=os.getenv("ANTHROPIC_MODEL", "claude-3-haiku-20240307"),
                max_tokens=1000,
                system=system_prompt,
                messages=[{"role": "user", "content": user_message}]
            )

            response_text = message.content[0].text.strip()

            # Parse JSON response
            try:
                # Clean markdown if present
                if response_text.startswith("```"):
                    response_text = response_text.split("```")[1]
                    if response_text.startswith("json"):
                        response_text = response_text[4:]

                llm_decision = json.loads(response_text)
            except json.JSONDecodeError as e:
                logger.error(f"Failed to parse LLM response: {e}")
                llm_decision = {
                    "needs_web_search": False,
                    "tools_used": ["retrieval"],
                    "answer": "Retrieved relevant game information from database",
                    "sources": [f"Local database: {r[2].get('title', 'Unknown')}" for r in eval_results]
                }

            # If web search needed, perform it
            if llm_decision.get("needs_web_search", False):
                print(f"\n[TOOL USAGE] Web search fallback triggered by LLM")
                web_results = self.web_search.search(query, max_results=5)
                web_results_text = self._format_web_results_for_llm(web_results)

                # Second LLM call with web results
                second_message = f"""Based on the web search results, please provide the final comprehensive answer:

Web Search Results:
{web_results_text}

Previous evaluation: {llm_decision.get('evaluation', '')}

Generate the final answer incorporating both local and web results."""

                message = self.client.messages.create(
                    model=os.getenv("ANTHROPIC_MODEL", "claude-3-haiku-20240307"),
                    max_tokens=1000,
                    system=system_prompt,
                    messages=[
                        {"role": "user", "content": user_message},
                        {"role": "assistant", "content": response_text},
                        {"role": "user", "content": second_message}
                    ]
                )

                response_text = message.content[0].text.strip()

                try:
                    if response_text.startswith("```"):
                        response_text = response_text.split("```")[1]
                        if response_text.startswith("json"):
                            response_text = response_text[4:]

                    llm_decision = json.loads(response_text)
                    llm_decision["tools_used"] = ["retrieval", "web_search"]
                except json.JSONDecodeError:
                    llm_decision = {
                        "tools_used": ["retrieval", "web_search"],
                        "answer": "Retrieved information from both local database and web search",
                        "sources": ([f"Local database: {r[2].get('title', 'Unknown')}" for r in eval_results] +
                                   [f"Web: {w.get('url', 'Unknown')}" for w in web_results])
                    }

            logger.info(f"✓ Tools used: {llm_decision.get('tools_used', [])}")
            return llm_decision

        except Exception as e:
            logger.error(f"LLM orchestration failed: {e}")
            return {
                "tools_used": ["retrieval"],
                "answer": "Retrieved relevant game information from database",
                "sources": [f"Local database: {r[2].get('title', 'Unknown')}" for r in eval_results]
            }

    def _format_results_for_llm(
        self,
        results: List[tuple]
    ) -> str:
        """Format local results for LLM evaluation."""
        if not results:
            return "No local results found."

        formatted = []
        for doc, similarity, metadata in results:
            title = metadata.get("title", "Unknown")
            year = metadata.get("release_date", "Unknown")
            platforms = metadata.get("platforms", "Unknown")
            developer = metadata.get("developer", "Unknown")
            formatted.append(
                f"- {title} (Released: {year}, Platforms: {platforms}, Developer: {developer}) [Similarity: {similarity:.2f}]"
            )

        return "\n".join(formatted)

    def _format_web_results_for_llm(self, web_results: List[Dict[str, Any]]) -> str:
        """Format web results for LLM."""
        if not web_results:
            return "No web results found."

        formatted = []
        for result in web_results:
            title = result.get("title", "Unknown")
            url = result.get("url", "")
            snippet = result.get("snippet", "")[:200]
            formatted.append(f"- {title}\n  URL: {url}\n  Summary: {snippet}")

        return "\n".join(formatted)

    def _format_conversation_history(self, history: List[Dict[str, Any]]) -> str:
        """Format conversation history for context."""
        if not history:
            return "No prior conversation."

        context = "Prior conversation:\n"
        for item in history[-3:]:  # Last 3 exchanges
            context += f"Q: {item['query']}\n"
            context += f"A: {item['answer'][:200]}...\n"
            if item.get("tools_used"):
                context += f"Tools used: {', '.join(item['tools_used'])}\n\n"

        return context

    def get_session_info(self, session_id: str) -> Dict[str, Any]:
        """Get session information."""
        if session_id not in self.sessions:
            raise ValueError(f"Invalid session_id: {session_id}")

        session = self.sessions[session_id]
        return {
            "session_id": session_id,
            "query_count": len(session["conversation_history"]),
            "total_tools_used": len(set(tool for item in session["conversation_history"]
                                        for tool in item.get("tools_used", []))),
            "conversation_history": session["conversation_history"]
        }
