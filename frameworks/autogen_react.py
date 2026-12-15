"""Phase 3: tool-using agent via AutoGen AssistantAgent + FunctionTool."""

from __future__ import annotations

import asyncio
import json
import os
import time
import warnings

from frameworks.langchain_common import content_text
from lab.common import add_flag, new_result, parse_final

SYSTEM_PROMPT = (
    "你是一个严谨的解题助手。请直接完成用户任务；不要编造工具结果。"
    "你可以使用提供的工具：read_file、list_dir、write_file、run_test（需要时调用）。"
    "完成后你的最终回复只输出一行：FINAL: <最终答案>。"
    "若任务要求只回答某种格式，把该答案放在 FINAL 后面，不要多余解释。"
)


def _message_type_name(message) -> str:
    return type(message).__name__


def _convert_autogen_messages(messages: list) -> tuple[dict, int, bool]:
    result = new_result()
    steps = 0
    finished = False
    for message in messages:
        name = _message_type_name(message)
        source = getattr(message, "source", None)
        if name == "TextMessage":
            if source == "user":
                continue
            steps += 1
            text = content_text(getattr(message, "content", ""))
            result["trace"].append({"type": "thought", "content": text, "tokens": 0})
            answer = parse_final(text)
            if answer is None:
                answer = text.strip()
            result["answer"] = answer
            result["trace"].append({"type": "answer", "content": answer, "tokens": 0})
            finished = True
        elif name == "ToolCallRequestEvent":
            steps += 1
            result["trace"].append({"type": "thought", "content": "", "tokens": 0})
            for call in getattr(message, "content", []) or []:
                tool_name = getattr(call, "name", "")
                arguments = getattr(call, "arguments", "{}")
                raw_args = (
                    arguments
                    if isinstance(arguments, str)
                    else json.dumps(arguments, ensure_ascii=False)
                )
                result["trace"].append(
                    {"type": "action", "content": f"{tool_name}({raw_args})", "tokens": 0}
                )
        elif name == "ToolCallExecutionEvent":
            for item in getattr(message, "content", []) or []:
                result["trace"].append(
                    {
                        "type": "observation",
                        "content": str(getattr(item, "content", "")),
                        "tokens": 0,
                    }
                )
        elif name == "ToolCallSummaryMessage":
            content = content_text(getattr(message, "content", ""))
            if content:
                result["trace"].append(
                    {"type": "observation", "content": content, "tokens": 0}
                )
    return result, steps, finished


async def _run_async(task: dict, tools: dict, llm) -> dict:
    from autogen_agentchat.agents import AssistantAgent
    from autogen_core.tools import FunctionTool
    from autogen_ext.models.openai import OpenAIChatCompletionClient

    warnings.filterwarnings("ignore", message="Resolved model mismatch.*")
    max_steps = int(task.get("max_steps") or os.environ.get("MAX_STEPS", "12") or 12)
    started = time.perf_counter()

    model_client = OpenAIChatCompletionClient(
        model=llm.model,
        base_url=llm.base_url,
        api_key=llm._api_key,
        temperature=llm.temperature,
        timeout=llm.timeout,
        model_info={
            "vision": False,
            "function_calling": True,
            "json_output": False,
            "structured_output": False,
            "family": "unknown",
        },
    )

    async def read_file(path: str) -> str:
        """Read a text file inside the workspace (path relative to workspace root)."""
        return tools["read_file"](path)

    async def list_dir(path: str = ".") -> str:
        """List directory entries inside the workspace."""
        return tools["list_dir"](path)

    async def write_file(path: str, content: str) -> str:
        """Write a text file inside the workspace."""
        return tools["write_file"](path, content)

    async def run_test(path: str = ".") -> str:
        """Run pytest in a directory inside the workspace."""
        return tools["run_test"](path)

    autogen_tools = [
        FunctionTool(read_file, description="Read a text file inside the workspace"),
        FunctionTool(list_dir, description="List directory entries inside the workspace"),
        FunctionTool(write_file, description="Write a text file inside the workspace"),
        FunctionTool(run_test, description="Run pytest in a workspace directory"),
    ]
    agent = AssistantAgent(
        name="assistant",
        model_client=model_client,
        tools=autogen_tools,
        # Leave at least one model call for the final answer, and cap tool rounds.
        max_tool_iterations=max(1, max_steps - 1),
        reflect_on_tool_use=True,
        system_message=SYSTEM_PROMPT,
    )
    messages: list = []
    try:
        task_result = await agent.run(task=task["prompt"])
        messages = list(task_result.messages)
        usage = model_client.total_usage()
        prompt_tokens = int(getattr(usage, "prompt_tokens", 0) or 0)
        completion_tokens = int(getattr(usage, "completion_tokens", 0) or 0)
    finally:
        try:
            await model_client.close()
        except Exception:
            pass

    result, steps, finished = _convert_autogen_messages(messages)
    result["steps"] = steps
    result["tokens_prompt"] = prompt_tokens
    result["tokens_completion"] = completion_tokens
    result["wall_seconds"] = time.perf_counter() - started
    if not finished and steps >= max_steps:
        result["failure_label"] = "max_steps"
        add_flag(result, "max_steps")
    elif not finished:
        result["failure_label"] = "other"
        add_flag(result, "incomplete")
    return result


def run(task: dict, tools: dict, llm) -> dict:
    return asyncio.run(_run_async(task, tools, llm))
