from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from app.core.config import settings


class LlmClientError(RuntimeError):
    pass


def _build_chat_model(streaming: bool = False) -> ChatOpenAI:
    """Create a configured LangChain ChatOpenAI model pointing at OpenRouter."""
    if not settings.llm_api_key:
        raise LlmClientError("LLM_API_KEY is not configured in server/.env.")

    return ChatOpenAI(
        model=settings.llm_model,
        api_key=settings.llm_api_key,
        base_url=settings.llm_base_url,
        temperature=0.1,
        max_tokens=900,
        streaming=streaming,
        timeout=45.0,
    )


async def stream_chat(system_prompt: str, user_prompt: str):
    """Stream LLM response tokens asynchronously for SSE endpoints."""
    model = _build_chat_model(streaming=True)
    messages = [
        SystemMessage(content=system_prompt),
        HumanMessage(content=user_prompt),
    ]
    async for chunk in model.astream(messages):
        content = chunk.content
        if isinstance(content, str) and content:
            yield content
        elif isinstance(content, list):
            for part in content:
                if isinstance(part, dict) and part.get("text"):
                    yield str(part["text"])


async def complete_chat(system_prompt: str, user_prompt: str) -> str:
    """Generate a complete non-streaming LLM response string."""
    model = _build_chat_model(streaming=False)
    messages = [
        SystemMessage(content=system_prompt),
        HumanMessage(content=user_prompt),
    ]
    response = await model.ainvoke(messages)
    return str(response.content or "")
