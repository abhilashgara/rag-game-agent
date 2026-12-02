"""Web Search Integration - Tavily API for fallback search."""

import logging
import os
from typing import List, Dict, Any, Optional

logger = logging.getLogger(__name__)


class TavilySearchClient:
    """
    Client for Tavily web search API.

    Provides fallback web search when local vector database doesn't have answers.
    """

    def __init__(self, api_key: Optional[str] = None):
        """
        Initialize Tavily search client.

        Args:
            api_key: Tavily API key (from environment if not provided)
        """
        self.api_key = api_key or os.getenv("TAVILY_API_KEY")

        if not self.api_key:
            logger.warning("Tavily API key not found. Web search will not work.")
            self.client = None
        else:
            try:
                from tavily import TavilyClient
                self.client = TavilyClient(api_key=self.api_key)
                logger.info("Tavily search client initialized")
            except ImportError:
                logger.error("tavily package not installed. Install with: pip install tavily-python")
                self.client = None
            except Exception as e:
                logger.error(f"Error initializing Tavily client: {e}")
                self.client = None

    def search(
        self,
        query: str,
        max_results: int = 5,
        topic: str = "general"
    ) -> List[Dict[str, Any]]:
        """
        Search the web using Tavily API.

        Args:
            query: Search query
            max_results: Maximum results to return
            topic: Search topic (general, news, finance)

        Returns:
            List of search results with title, URL, and snippet
        """
        if not self.client:
            logger.error("Tavily client not initialized")
            return []

        try:
            response = self.client.search(
                query=f"video game information: {query}",
                max_results=max_results,
                topic=topic,
                include_answer=True
            )

            results = []
            if response.get("results"):
                for result in response["results"]:
                    results.append({
                        "title": result.get("title", ""),
                        "url": result.get("url", ""),
                        "snippet": result.get("content", ""),
                        "source": "web"
                    })

            logger.info(f"Web search for '{query}' returned {len(results)} results")
            return results

        except Exception as e:
            logger.error(f"Web search error: {e}")
            return []

    def is_available(self) -> bool:
        """Check if web search is available."""
        return self.client is not None
