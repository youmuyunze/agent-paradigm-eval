"""Shared LangChain / LangGraph helpers for framework adapters."""

from __future__ import annotations

import json
import time
from typing import Any

from lab.common import add_flag, new_result, parse_final


def content_text(content: Any) -> str:
    """Normalize LangChain / AutoGen message content to plain text."""
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict):
                if item.get("type") in ("text", "input_text", "output_text") and "text" in item:
                    parts.append(str(item["text"]))
                elif "text" in item:
                    parts.append(str(item["text"]))
                elif "content" in item:
                    parts.append(str(item["content"]))
            else:
                parts.append(str(item))
        return "\n".join(parts).strip()
    return str(content)


def make_langchain_model(llm):
    """Build a ChatOpenAI client that points at the same endpoint/model as `llm`."""
    from langchain_openai import ChatOpenAI

    return ChatOpenAI(
        model=llm.model,
        api_key=llm._api_key,
        base_url=llm.base_url,
        temperature=llm.temperature,
        timeout=llm.timeout,
    )


def message_usage(message: Any) -> tuple[int, int]:
    usage = getattr(message, "usage_metadata", None)
    if isinstance(usage, dict):
        prompt_tokens = usage.get("input_tokens")
        completion_tokens = usage.get("output_tokens")
        if prompt_tokens is not None or completion_tokens is not None:
            return int(prompt_tokens or 0), int(completion_tokens or 0)
    meta = getattr(message, "response_metadata", None) or {}
    if isinstance(meta, dict):
        token_usage = meta.get("token_usage") or meta.get("usage") or {}
        if isinstance(token_usage, dict):
            return (
                int(token_usage.get("prompt_tokens", 0) or 0),
                int(token_usage.get("completion_tokens", 0) or 0),
            )
    return 0, 0


def _is_ai_message(message: Any) -> bool:
    return getattr(message, "type", None) == "ai" or message.__class__.__name__ == "AIMessage"


def _is_tool_message(message: Any) -> bool:
    return getattr(message, "type", None) == "tool" or message.__class__.__name__ == "ToolMessage"


def build_langchain_tools(tools: dict):
    from langchain_core.tools import tool

    @tool
    def read_file(path: str) -> str:
        """Read a text file inside the workspace (path relative to the workspace root)."""
        return tools["read_file"](path)

    @tool
    def list_dir(path: str = ".") -> str:
        """List directory entries inside the workspace."""
        return tools["list_dir"](path)

    @tool
    def write_file(path: str, content: str) -> str:
        """Write a text file inside the workspace."""
        return tools["write_file"](path, content)

    @tool
    def run_test(path: str = ".") -> str:
        """Run pytest in a directory inside the workspace and return the output."""
        return tools["run_test"](path)

    return [read_file, list_dir, write_file, run_test]


def convert_langchain_messages(messages: list[Any], max_steps: int, started: float) -> dict:
    result = new_result()
    steps = 0
    finished = False

    for message in messages or []:
        if _is_ai_message(message):
            steps += 1
            prompt_tokens, completion_tokens = message_usage(message)
            result["tokens_prompt"] += prompt_tokens
            result["tokens_completion"] += completion_tokens
            text = content_text(getattr(message, "content", ""))
            result["trace"].append(
                {"type": "thought", "content": text, "tokens": completion_tokens}
            )
            tool_calls = getattr(message, "tool_calls", None) or []
            if tool_calls:
                for call in tool_calls:
                    if isinstance(call, dict):
                        function = call.get("function") if isinstance(call.get("function"), dict) else {}
                        name = call.get("name") or function.get("name") or ""
                        args = call.get("args")
                        if args is None:
                            args = function.get("arguments")
                        if args is None:
                            args = "{}"
                    else:
                        name = getattr(call, "name", "")
                        args = getattr(call, "args", "{}")
                    raw_args = args if isinstance(args, str) else json.dumps(args, ensure_ascii=False)
                    result["trace"].append(
                        {"type": "action", "content": f"{name}({raw_args})", "tokens": 0}
                    )
            else:
                answer = parse_final(text)
                if answer is None:
                    answer = text.strip()
                result["answer"] = answer
                result["trace"].append({"type": "answer", "content": answer, "tokens": 0})
                finished = True
        elif _is_tool_message(message):
            result["trace"].append(
                {
                    "type": "observation",
                    "content": content_text(getattr(message, "content", "")),
                    "tokens": 0,
                }
            )

    result["steps"] = steps
    result["wall_seconds"] = time.perf_counter() - started
    if not finished and steps >= max_steps:
        result["failure_label"] = "max_steps"
        add_flag(result, "max_steps")
    elif not finished:
        add_flag(result, "incomplete")
    return result


def run_langchain_agent(model, tools, system_prompt: str, prompt: str, max_steps: int) -> dict:
    """Run a LangChain v1 `create_agent` (LangGraph runtime) with a step limit."""
    from langchain.agents import create_agent

    started = time.perf_counter()
    if max_steps <= 0:
        result = new_result()
        result["failure_label"] = "max_steps"
        add_flag(result, "max_steps")
        result["wall_seconds"] = time.perf_counter() - started
        return result

    agent = create_agent(
        model=model,
        tools=build_langchain_tools(tools),
        system_prompt=system_prompt,
    )
    messages: list[Any] = []
    try:
        for chunk in agent.stream(
            {"messages": [{"role": "user", "content": prompt}]},
            config={"recursion_limit": max(8, max_steps * 2 + 4)},
            stream_mode="values",
        ):
            messages = chunk.get("messages", messages)
            ai_count = sum(1 for message in messages if _is_ai_message(message))
            if ai_count >= max_steps:
                break
    except Exception as exc:  # framework/runtime error: keep partial trace for diagnosis
        result = convert_langchain_messages(messages, max_steps, started)
        result["trace"].append(
            {
                "type": "observation",
                "content": f"ERROR: framework_error: {type(exc).__name__}: {exc}",
                "tokens": 0,
            }
        )
        result["failure_label"] = "other"
        add_flag(result, "framework_error")
        result["wall_seconds"] = time.perf_counter() - started
        return result

    return convert_langchain_messages(messages, max_steps, started)
