"""
Switchable LLM backend — same three agents, same tool schemas, same fallback behavior,
just pick where the open-weight model actually runs:

  LLM_PROVIDER=ollama (default) — fully local via Ollama. Free, private, no rate limits,
      but shares your machine's RAM with everything else you're running. See setup notes
      below. Good for iterating on prompts during development.

  LLM_PROVIDER=groq — cloud-hosted open-weight models (Llama 3.3, Llama 3.1, etc.) via
      Groq's free tier. Free, no local RAM cost, much faster inference, but needs internet
      and a free API key, and the free tier is rate-limited (see README). Good for demo
      day if you want headroom for screen recording / other apps / zero risk of a local
      swap-induced stutter.

Both serve genuinely open-weight models — this is a "where does it run" choice, not a
"paid vs open" one. Agents call client.chat_with_tools()/client.simple_chat() and never
need to know which provider is behind it.

--- Ollama setup ---
    curl -fsSL https://ollama.com/install.sh | sh   # or download from ollama.com on Windows/Mac
    ollama pull qwen2.5:7b                           # ~4.7GB download, good tool-calling support
    # Ollama runs as a background service after install — nothing else to start.

--- Groq setup ---
    Sign up at console.groq.com (no credit card), create an API key, then:
    export LLM_PROVIDER=groq
    export GROQ_API_KEY=gsk_...
"""
import os
import json
from typing import Callable, Optional

PROVIDER = os.environ.get("LLM_PROVIDER", "ollama").strip().lower()  # "ollama" | "groq"

OLLAMA_HOST = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "qwen2.5:7b")

GROQ_API_KEY = os.environ.get("GROQ_API_KEY")
GROQ_MODEL = os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile")

MODEL_NAME = OLLAMA_MODEL if PROVIDER == "ollama" else GROQ_MODEL

# type alias: (tool_name, arguments_dict) -> result_dict
ToolDispatch = Callable[[str, dict], dict]


class BaseLLMClient:
    provider = "none"

    def chat_with_tools(self, system: str, user_msg: str, tools: list, dispatch: ToolDispatch, max_turns: int = 3) -> str:
        raise NotImplementedError

    def simple_chat(self, system: str, user_msg: str) -> str:
        raise NotImplementedError


class OllamaLLMClient(BaseLLMClient):
    provider = "ollama"

    def __init__(self, raw_client):
        self._client = raw_client

    def chat_with_tools(self, system, user_msg, tools, dispatch, max_turns=3) -> str:
        messages = [{"role": "system", "content": system}, {"role": "user", "content": user_msg}]
        for _ in range(max_turns):
            resp = self._client.chat(model=OLLAMA_MODEL, messages=messages, tools=tools)
            msg = resp.message
            if not msg.tool_calls:
                return (msg.content or "").strip()
            messages.append({"role": "assistant", "content": msg.content or "", "tool_calls": msg.tool_calls})
            for call in msg.tool_calls:
                result = dispatch(call.function.name, dict(call.function.arguments))
                messages.append({"role": "tool", "content": json.dumps(result)})
        return "(reached max tool-call turns without a final answer)"

    def simple_chat(self, system, user_msg) -> str:
        resp = self._client.chat(
            model=OLLAMA_MODEL,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user_msg}],
        )
        return (resp.message.content or "").strip()


class GroqLLMClient(BaseLLMClient):
    provider = "groq"

    def __init__(self, raw_client):
        self._client = raw_client

    def chat_with_tools(self, system, user_msg, tools, dispatch, max_turns=3) -> str:
        messages = [{"role": "system", "content": system}, {"role": "user", "content": user_msg}]
        for _ in range(max_turns):
            resp = self._client.chat.completions.create(model=GROQ_MODEL, messages=messages, tools=tools)
            msg = resp.choices[0].message
            if not msg.tool_calls:
                return (msg.content or "").strip()

            messages.append({
                "role": "assistant",
                "content": msg.content or "",
                "tool_calls": [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {"name": tc.function.name, "arguments": tc.function.arguments},
                    }
                    for tc in msg.tool_calls
                ],
            })
            for tc in msg.tool_calls:
                try:
                    args = json.loads(tc.function.arguments) if tc.function.arguments else {}
                except json.JSONDecodeError:
                    args = {}
                result = dispatch(tc.function.name, args)
                messages.append({"role": "tool", "tool_call_id": tc.id, "content": json.dumps(result)})
        return "(reached max tool-call turns without a final answer)"

    def simple_chat(self, system, user_msg) -> str:
        resp = self._client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user_msg}],
        )
        return (resp.choices[0].message.content or "").strip()


_client: Optional[BaseLLMClient] = None
_checked = False


def get_client() -> Optional[BaseLLMClient]:
    """Returns the configured provider's client, or None if unreachable/unconfigured —
    callers should treat None as 'fall back to stub behavior', never crash on it."""
    global _client, _checked
    if _checked:
        return _client
    _checked = True

    if PROVIDER == "groq":
        if not GROQ_API_KEY:
            _client = None
            return None
        try:
            from groq import Groq
            _client = GroqLLMClient(Groq(api_key=GROQ_API_KEY))
        except Exception:  # noqa: BLE001
            _client = None
    else:  # default: ollama
        try:
            import ollama
            raw = ollama.Client(host=OLLAMA_HOST)
            raw.list()  # reachability check — raises if Ollama isn't running
            _client = OllamaLLMClient(raw)
        except Exception:  # noqa: BLE001
            _client = None

    return _client


def is_configured() -> bool:
    return get_client() is not None


def provider_label() -> str:
    return PROVIDER
