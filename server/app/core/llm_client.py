from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI
from app.core.config import settings


class LlmClientError(RuntimeError):
    pass


def _build_chat_chain(streaming: bool = False):
    """Build an LCEL prompt | ChatOpenAI | StrOutputParser chain."""
    if not settings.llm_api_key:
        raise LlmClientError("LLM_API_KEY is not configured in server/.env.")

    prompt = ChatPromptTemplate.from_messages(
        [
            ("system", "{system_prompt}"),
            ("user", "{user_prompt}"),
        ]
    )
    model = ChatOpenAI(
        model=settings.llm_model,
        api_key=settings.llm_api_key,
        base_url=settings.llm_base_url,
        temperature=0.1,
        max_tokens=900,
        streaming=streaming,
        timeout=45.0,
    )
    return prompt | model | StrOutputParser()


async def stream_chat(system_prompt: str, user_prompt: str):
    """Stream LLM response tokens asynchronously for SSE endpoints."""
    chain = _build_chat_chain(streaming=True)
    async for chunk in chain.astream(
        {"system_prompt": system_prompt, "user_prompt": user_prompt}
    ):
        if chunk:
            yield chunk


async def complete_chat(system_prompt: str, user_prompt: str) -> str:
    """Generate a complete non-streaming LLM response string."""
    chain = _build_chat_chain(streaming=False)
    result = await chain.ainvoke(
        {"system_prompt": system_prompt, "user_prompt": user_prompt}
    )
    return result or ""
