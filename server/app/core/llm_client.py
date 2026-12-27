import asyncio
from collections.abc import AsyncIterator
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI
from app.core.config import LLM_API_KEY, LLM_BASE_URL, LLM_MODEL


class LlmClientError(RuntimeError):
    pass


def _build_chain():
    """Build a simple ChatPromptTemplate | ChatOpenAI | StrOutputParser chain."""
    if not LLM_API_KEY:
        raise LlmClientError("LLM_API_KEY is not configured in server/.env.")

    prompt = ChatPromptTemplate.from_messages(
        [
            ("system", "{system_prompt}"),
            ("human", "{user_prompt}"),
        ]
    )
    llm = ChatOpenAI(
        model=LLM_MODEL,
        api_key=LLM_API_KEY,
        base_url=LLM_BASE_URL,
        temperature=0.1,
        max_tokens=900,
    )
    return prompt | llm | StrOutputParser()


async def stream_chat(system_prompt: str, user_prompt: str) -> AsyncIterator[str]:
    """Stream text tokens asynchronously from the LCEL chain using astream."""
    chain = _build_chain()
    payload = {
        "system_prompt": system_prompt,
        "user_prompt": user_prompt,
    }
    for attempt in range(3):
        yielded = False
        try:
            async for token in chain.astream(payload):
                if token:
                    yielded = True
                    yield str(token)
            return
        except Exception as exc:
            if not yielded and "429" in str(exc) and attempt < 2:
                await asyncio.sleep(2 ** attempt)
                continue
            raise LlmClientError(f"LLM stream failed: {exc}")


async def complete_chat(system_prompt: str, user_prompt: str) -> str:
    """Run an asynchronous LCEL chat completion with exponential backoff on 429 limits."""
    chain = _build_chain()
    for attempt in range(3):
        try:
            result = await chain.ainvoke(
                {
                    "system_prompt": system_prompt,
                    "user_prompt": user_prompt,
                }
            )
            return str(result or "")
        except Exception as exc:
            if "429" in str(exc) and attempt < 2:
                await asyncio.sleep(2 ** attempt)
                continue
            raise LlmClientError(f"LLM completion failed: {exc}")
