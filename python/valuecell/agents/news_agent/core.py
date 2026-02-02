"""News Agent Core Implementation."""

from typing import Any, AsyncGenerator, Dict, Optional

from agno.agent import Agent
from loguru import logger

from valuecell.adapters.models import create_model_for_agent
from valuecell.config.manager import get_config_manager
from valuecell.core.agent.responses import streaming
from valuecell.core.types import BaseAgent, StreamResponse

from .prompts import NEWS_AGENT_INSTRUCTIONS
from .tools import get_breaking_news, get_financial_news, web_search


class NewsAgent(BaseAgent):
    """News Agent for fetching and analyzing news."""

    def __init__(self, **kwargs):
        """Initialize the News Agent."""
        super().__init__(**kwargs)
        # Load agent configuration
        self.config_manager = get_config_manager()
        self.agent_config = self.config_manager.get_agent_config("news_agent")

        # Load tools based on configuration
        available_tools = []

        available_tools.extend([web_search, get_breaking_news, get_financial_news])

        # Use create_model_for_agent to load agent-specific configuration
        self.knowledge_news_agent = Agent(
            model=create_model_for_agent("news_agent"),
            tools=available_tools,
            instructions=NEWS_AGENT_INSTRUCTIONS,
        )

        logger.info("NewsAgent initialized with news tools")

    async def stream(
        self,
        query: str,
        conversation_id: str,
        task_id: str,
        dependencies: Optional[Dict] = None,
    ) -> AsyncGenerator[StreamResponse, None]:
        """Stream news responses."""
        logger.info(
            f"Processing news query: {query[:100]}{'...' if len(query) > 100 else ''}"
        )

        try:
            response_stream = self.knowledge_news_agent.arun(
                query,
                stream=True,
                stream_intermediate_steps=True,
                session_id=conversation_id,
            )
            async for event in response_stream:
                # Support both object and dict-like events (agno may yield either)
                ev = getattr(event, "event", None) or (event.get("event") if isinstance(event, dict) else None)
                if ev == "RunContent":
                    raw = getattr(event, "content", None) or (event.get("content") if isinstance(event, dict) else None)
                    content = raw if isinstance(raw, str) else (str(raw) if raw is not None else "")
                    yield streaming.message_chunk(content)
                elif ev == "ToolCallStarted":
                    tool = getattr(event, "tool", None) or event.get("tool") if isinstance(event, dict) else None
                    if tool is not None:
                        tid = getattr(tool, "tool_call_id", None) or (tool.get("tool_call_id") if isinstance(tool, dict) else "")
                        tname = getattr(tool, "tool_name", None) or (tool.get("tool_name") if isinstance(tool, dict) else "")
                        yield streaming.tool_call_started(tid or "", tname or "")
                elif ev == "ToolCallCompleted":
                    tool = getattr(event, "tool", None) or event.get("tool") if isinstance(event, dict) else None
                    if tool is not None:
                        result = getattr(tool, "result", None) or (tool.get("result") if isinstance(tool, dict) else "")
                        tid = getattr(tool, "tool_call_id", None) or (tool.get("tool_call_id") if isinstance(tool, dict) else "")
                        tname = getattr(tool, "tool_name", None) or (tool.get("tool_name") if isinstance(tool, dict) else "")
                        yield streaming.tool_call_completed(str(result) if result is not None else "", tid or "", tname or "")
                # Unknown event type: never yield raw event (could be dict); skip or emit content as text
                elif isinstance(event, dict) and "content" in event:
                    raw = event.get("content")
                    content = raw if isinstance(raw, str) else (str(raw) if raw is not None else "")
                    if content:
                        yield streaming.message_chunk(content)

            yield streaming.done()
            logger.info("News query processed successfully")

        except Exception as e:
            logger.error(f"Error processing news query: {str(e)}")
            logger.exception("Full error details:")
            yield streaming.failed(f"Error processing news query: {str(e)}")

    async def run(self, query: str, **kwargs) -> str:
        """Run news agent and return response."""
        logger.info(
            f"Running news agent with query: {query[:100]}{'...' if len(query) > 100 else ''}"
        )

        try:
            logger.debug("Starting news agent processing")

            # Get the complete response from the knowledge news agent
            response = await self.knowledge_news_agent.arun(query)

            logger.info("News agent query completed successfully")
            logger.debug(f"Response length: {len(str(response.content))} characters")

            return response.content

        except Exception as e:
            logger.error(f"Error in NewsAgent run: {e}")
            logger.exception("Full error details:")
            return f"Error processing news query: {str(e)}"

    def get_capabilities(self) -> Dict[str, Any]:
        """Get agent capabilities."""
        logger.debug("Retrieving news agent capabilities")

        capabilities = {
            "name": "News Agent",
            "description": "Professional news agent for fetching and analyzing news",
            "tools": [
                {
                    "name": "web_search",
                    "description": "Search for general news and information",
                },
                {
                    "name": "get_breaking_news",
                    "description": "Get latest breaking news",
                },
                {
                    "name": "get_financial_news",
                    "description": "Get financial and market news",
                },
            ],
            "supported_queries": [
                "Latest news",
                "Breaking news",
                "Financial news",
                "Market updates",
                "Topic-specific news search",
            ],
        }

        logger.debug("Capabilities retrieved successfully")
        return capabilities
