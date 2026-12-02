"""Report Generator - Format agent output with proper citations and metrics."""

import logging
from typing import Dict, List, Any, Optional
from datetime import datetime

logger = logging.getLogger(__name__)


class AgentReportGenerator:
    """Generate comprehensive reports of agent performance."""

    @staticmethod
    def generate_query_report(response: Dict[str, Any]) -> str:
        """
        Generate a detailed report for a single query.

        Args:
            response: Response from agent with answer, sources, and tools used

        Returns:
            Formatted report string
        """
        report = []
        report.append("\n" + "=" * 80)
        report.append(f"QUERY: {response.get('query', 'N/A')}")
        report.append("=" * 80)

        # Tools Used
        tools_used = response.get("tools_used", [])
        report.append(f"\n📋 Tools Used: {', '.join(tools_used) if tools_used else 'None'}")

        # Answer
        answer = response.get("answer", "No answer generated")
        report.append(f"\n💡 Answer:")
        report.append("-" * 80)
        report.append(answer)
        report.append("-" * 80)

        # Sources
        sources = response.get("sources", [])
        if sources:
            report.append(f"\n📚 Sources & Citations:")
            for i, source in enumerate(sources, 1):
                report.append(f"  [{i}] {source}")
        else:
            report.append(f"\n📚 Sources: None")

        # Session Info
        if response.get("session_id"):
            report.append(f"\n🔗 Session ID: {response.get('session_id')}")

        return "\n".join(report)

    @staticmethod
    def generate_session_report(session_info: Dict[str, Any]) -> str:
        """
        Generate a comprehensive session report.

        Args:
            session_info: Session information including conversation history

        Returns:
            Formatted report string
        """
        report = []
        report.append("\n" + "=" * 80)
        report.append("SESSION PERFORMANCE REPORT")
        report.append("=" * 80)

        report.append(f"\n📊 Session ID: {session_info.get('session_id', 'N/A')}")
        report.append(f"📊 Total Queries: {session_info.get('query_count', 0)}")
        report.append(f"📊 Unique Tools Used: {session_info.get('total_tools_used', 0)}")

        # Conversation History
        history = session_info.get("conversation_history", [])
        if history:
            report.append(f"\n📝 Conversation History ({len(history)} queries):")
            report.append("-" * 80)

            for i, item in enumerate(history, 1):
                report.append(f"\n[Query {i}] {item.get('query', 'N/A')}")
                report.append(f"Answer: {item.get('answer', 'N/A')[:200]}...")

                tools = item.get("tools_used", [])
                if tools:
                    report.append(f"Tools: {', '.join(tools)}")

                sources = item.get("sources", [])
                if sources:
                    report.append(f"Sources: {len(sources)} citations")

        report.append("\n" + "=" * 80)
        return "\n".join(report)

    @staticmethod
    def generate_performance_metrics(responses: List[Dict[str, Any]]) -> str:
        """
        Generate performance metrics for multiple queries.

        Args:
            responses: List of agent responses

        Returns:
            Formatted metrics report
        """
        report = []
        report.append("\n" + "=" * 80)
        report.append("AGENT PERFORMANCE METRICS")
        report.append("=" * 80)

        # Basic counts
        total_queries = len(responses)
        web_fallback_count = sum(1 for r in responses
                                 if "web_search" in r.get("tools_used", []))
        retrieval_only = total_queries - web_fallback_count

        report.append(f"\n📊 Query Statistics:")
        report.append(f"  Total Queries: {total_queries}")
        report.append(f"  Local Database Only: {retrieval_only}")
        report.append(f"  With Web Search Fallback: {web_fallback_count}")

        # Tools usage
        all_tools = set()
        for r in responses:
            all_tools.update(r.get("tools_used", []))

        report.append(f"\n🛠️  Tools Used:")
        for tool in sorted(all_tools):
            count = sum(1 for r in responses if tool in r.get("tools_used", []))
            report.append(f"  - {tool}: {count} times")

        # Source metrics
        total_citations = sum(len(r.get("sources", [])) for r in responses)
        avg_citations = total_citations / total_queries if total_queries > 0 else 0

        report.append(f"\n📚 Citation Metrics:")
        report.append(f"  Total Citations: {total_citations}")
        report.append(f"  Average per Query: {avg_citations:.1f}")

        # Answer length
        answer_lengths = [len(r.get("answer", "")) for r in responses]
        avg_length = sum(answer_lengths) / len(answer_lengths) if answer_lengths else 0

        report.append(f"\n📄 Answer Metrics:")
        report.append(f"  Average Answer Length: {avg_length:.0f} characters")

        report.append("\n" + "=" * 80)
        return "\n".join(report)

    @staticmethod
    def generate_structured_json_report(response: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generate a structured JSON report for programmatic use.

        Args:
            response: Response from agent

        Returns:
            Dictionary with structured report data
        """
        return {
            "timestamp": datetime.now().isoformat(),
            "query": response.get("query"),
            "answer": response.get("answer"),
            "tools_used": response.get("tools_used", []),
            "sources": response.get("sources", []),
            "session_id": response.get("session_id"),
            "source_count": len(response.get("sources", [])),
            "tools_count": len(response.get("tools_used", []))
        }
