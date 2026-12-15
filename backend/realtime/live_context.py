"""Overlap independent evidence lookups while preserving their own deadlines."""
import asyncio
from collections.abc import Awaitable


async def collect_context(
    rag: Awaitable[tuple[str, str]],
    project: Awaitable[tuple[str, str, dict | None]] | None = None,
    *,
    timeout: float = 0.3,
) -> tuple[str, str, str]:
    async def bounded():
        try:
            return await asyncio.wait_for(rag, timeout)
        except TimeoutError:
            return "", "no-rag-fastpath"

    if project is None:
        context, note = await bounded()
        return context, note, ""

    async with asyncio.TaskGroup() as group:
        # Start the RAG deadline independently of the project lookup.
        retrieval = group.create_task(bounded())
        evidence, source, _ = await project
    context, note = retrieval.result()
    return context, f"{note}|{source}" if source else note, evidence
