"""Claude LLM Implementation

Anthropic Claude implementation of the LLM protocol.
"""

import os
import logging
from typing import Optional, List, Dict, Any, Union
from anthropic import Anthropic

logger = logging.getLogger(__name__)

# Current Sonnet on the Claude API. Override with ANTHROPIC_MODEL.
DEFAULT_ANTHROPIC_MODEL = "claude-sonnet-5-6"


def _content_block(item: Any) -> Dict[str, Any]:
    """Copy one response block into a dict the next request can send back."""
    if isinstance(item, dict):
        return dict(item)
    dump = getattr(item, "model_dump", None)
    if callable(dump):
        data = dump(exclude_none=True)
        if isinstance(data, dict):
            return data
    block_type = getattr(item, "type", None)
    if block_type == "text":
        return {"type": "text", "text": getattr(item, "text", "") or ""}
    if block_type == "tool_use":
        return {
            "type": "tool_use",
            "id": item.id,
            "name": item.name,
            "input": item.input,
        }
    if block_type == "thinking":
        block: Dict[str, Any] = {
            "type": "thinking",
            "thinking": getattr(item, "thinking", "") or "",
        }
        signature = getattr(item, "signature", None)
        if signature:
            block["signature"] = signature
        return block
    return {"type": str(block_type or "unknown")}


class ClaudeLLM:
    """Claude LLM implementation."""

    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        """Initialize Claude client.

        Args:
            api_key: Anthropic API key. If None, reads from ANTHROPIC_API_KEY env var.
            model: Model name. If None, reads from ANTHROPIC_MODEL env var or uses default.
        """
        api_key = api_key or os.getenv("ANTHROPIC_API_KEY")
        if not api_key:
            raise ValueError("ANTHROPIC_API_KEY not found in environment")

        resolved = os.getenv("ANTHROPIC_MODEL", DEFAULT_ANTHROPIC_MODEL)
        if model:
            resolved = model
        self.model = resolved

        self.client = Anthropic(api_key=api_key)
        logger.info(f"Initialized Claude LLM with model {self.model}")

    def generate(
        self,
        messages: List[Dict[str, Any]],
        system: str = "",
        max_tokens: int = 2000,
        tools: Optional[List[Dict[str, Any]]] = None,
    ) -> Union[str, Dict[str, Any]]:
        """Generate response from conversation messages.

        Args:
            messages: Conversation history as list of {"role": "user|assistant|tool", "content": "..."}
                     Must include at least one "user" message.
                     Tool responses should have role "tool" with "tool_call_id" and "content".
            system: System message/instructions
            max_tokens: Maximum tokens in response
            tools: Optional list of tool definitions for function calling

        Returns:
            If LLM requests tool use:
                Dict with "tool_calls" key containing list of {"id": str, "name": str, "input": dict}
            Otherwise:
                Generated text response string

        Raises:
            Exception: If API call fails
        """
        try:
            if not messages:
                raise ValueError("messages list cannot be empty")

            # Ensure at least one user message
            if not any(msg.get("role") == "user" for msg in messages):
                raise ValueError("messages must include at least one user message")

            # Convert messages to Anthropic format
            anthropic_messages: List[Dict[str, Any]] = []
            for msg in messages:
                role = msg.get("role")
                content = msg.get("content", "")

                if role == "tool":
                    # Tool responses need special handling
                    tool_call_id = msg.get("tool_call_id")
                    if not tool_call_id:
                        logger.warning("Tool message missing tool_call_id, skipping")
                        continue
                    anthropic_messages.append(
                        {
                            "role": "user",
                            "content": [
                                {
                                    "type": "tool_result",
                                    "tool_use_id": tool_call_id,
                                    "content": (
                                        str(content)
                                        if not isinstance(content, (list, dict))
                                        else content
                                    ),
                                }
                            ],
                        }
                    )
                elif role == "assistant" and isinstance(content, list):
                    # Assistant message with tool_use blocks (from tool call loop)
                    anthropic_messages.append({"role": role, "content": content})
                else:
                    # Regular text message
                    anthropic_messages.append({"role": role, "content": content})

            # Prepare API call
            api_kwargs: Dict[str, Any] = {
                "model": self.model,
                "max_tokens": max_tokens,
                "messages": anthropic_messages,
            }

            if system:
                api_kwargs["system"] = system

            if tools:
                api_kwargs["tools"] = tools

            response = self.client.messages.create(**api_kwargs)

            # Sonnet 5.6 can start with a thinking block. Read text by type, and
            # send every block back on a tool turn, including empty thinking blocks.
            if response.content and len(response.content) > 0:
                assistant_content = [_content_block(item) for item in response.content]
                tool_calls = [
                    {
                        "id": block["id"],
                        "name": block["name"],
                        "input": block.get("input") or {},
                    }
                    for block in assistant_content
                    if block.get("type") == "tool_use"
                ]

                if tool_calls:
                    return {
                        "tool_calls": tool_calls,
                        "assistant_content": assistant_content,
                    }

                texts = [
                    block["text"]
                    for block in assistant_content
                    if block.get("type") == "text" and block.get("text")
                ]
                return "\n".join(texts)
            else:
                return ""

        except Exception as e:
            logger.error(f"Claude API error: {e}")
            raise
