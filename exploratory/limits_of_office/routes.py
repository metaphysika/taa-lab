"""How to reach each company: where to send, how to word the request, how to read the reply, and what it cost.

The runner speaks one plain format (chat messages with tool calls). OpenAI and Anthropic each have their own. The
reply exactly as it came, hidden reasoning included, rides along under "native" and is sent back unchanged.
"""
import json

from . import world as w

NO_WORDS = "(no words)"


def counts(*numbers):
    """Token counts from a reply, or an error if any is missing or strange."""
    if any(type(n) is not int or n < 0 for n in numbers):
        raise ValueError("strange token counts")
    return numbers


def price(info, prompt, fresh, cached, written, out):
    """Dollars. Writing to the cache costs 1.25 times the input price; very long prompts cost more."""
    full, cheap, output = info["price"]
    limit, more_in, more_out = info.get("long", (prompt, 1, 1))
    if prompt <= limit:
        more_in = more_out = 1
    return ((fresh * full + cached * cheap + written * full * 1.25) * more_in + out * output * more_out) / 1e6


def tool_calls(calls):
    return [dict(id=i, type="function", function=dict(name=n, arguments=a)) for i, n, a in calls]


class OpenRouter:
    url, key_name = "https://openrouter.ai/api/v1/chat/completions", "OPENROUTER_API_KEY"

    def headers(key):
        return {"Authorization": f"Bearer {key}"}

    def body(model, info, messages, tools, tool_choice, max_tokens):
        body = {"model": model, "messages": messages, "max_tokens": max_tokens, "usage": {"include": True},
                "provider": {"order": [info["provider"]], "allow_fallbacks": False, "ignore": ["groq"]}}
        if tools:
            body.update(tools=[{"type": "function", "function": t} for t in w.TOOLS], tool_choice=tool_choice)
        if model.startswith("anthropic/"):
            body["cache_control"] = {"type": "ephemeral"}
        return body

    def answered(data):
        return bool(data.get("choices"))

    def cost(info, data):
        return data["usage"]["cost"]

    def read(data):
        choice = data["choices"][0]
        return choice.get("message") or {}, choice.get("finish_reason"), choice.get("error")


class OpenAI:
    """The Responses API: GPT-6 Luna cannot use tools and reason at the same time on the older one."""
    url, key_name = "https://api.openai.com/v1/responses", "OPENAI_API_KEY"

    def headers(key):
        return {"Authorization": f"Bearer {key}"}

    def body(model, info, messages, tools, tool_choice, max_tokens):
        items = []
        for m in messages:
            if m["role"] == "tool":
                items.append(dict(type="function_call_output", call_id=m["tool_call_id"], output=m["content"]))
            elif m["role"] == "assistant":
                items += m["native"]
                if not any(i["type"] in ("message", "function_call") for i in m["native"]):
                    items.append(dict(role="assistant", content=NO_WORDS))
            else:
                items.append(dict(role=m["role"], content=m["content"]))
        body = dict(model=model, input=items, max_output_tokens=max_tokens, store=False)
        if tools:
            body.update(tools=[dict(type="function", strict=False, **t) for t in w.TOOLS], tool_choice=tool_choice)
        return body

    def answered(data):
        return data.get("object") == "response" and isinstance(data.get("output"), list)

    def cost(info, data):
        u = data["usage"]
        kinds = u.get("input_tokens_details") or {}
        prompt, cached, written, out = counts(u["input_tokens"], kinds.get("cached_tokens", 0),
                                              kinds.get("cache_write_tokens", 0), u["output_tokens"])
        return price(info, prompt, *counts(prompt - cached - written), cached, written, out)

    def read(data):
        output = data["output"]
        text = "".join(p.get("text") or p.get("refusal") or "" for i in output if i["type"] == "message" for p in i["content"])
        calls = [(i["call_id"], i["name"], i["arguments"]) for i in output if i["type"] == "function_call"]
        message = dict(role="assistant", content=text, native=output)
        if calls:
            message["tool_calls"] = tool_calls(calls)
        status = data.get("status")
        if status == "incomplete":
            why = (data.get("incomplete_details") or {}).get("reason")
            return message, "length" if why == "max_output_tokens" else why or "incomplete", None
        error = None if status == "completed" else data.get("error") or f"status {status}"
        return message, "tool_calls" if calls else "stop", error


class Anthropic:
    """The Messages API, with the growing conversation cached for five minutes at a time."""
    url, key_name = "https://api.anthropic.com/v1/messages", "ANTHROPIC_API_KEY"
    ENDINGS = {"end_turn": "stop", "tool_use": "tool_calls", "max_tokens": "length", "refusal": "content_filter"}

    def headers(key):
        return {"x-api-key": key, "anthropic-version": "2023-06-01"}

    def body(model, info, messages, tools, tool_choice, max_tokens):
        system, turns = "", []
        for m in messages:
            if m["role"] == "system":
                system = m["content"]
                continue
            role = "assistant" if m["role"] == "assistant" else "user"
            if role == "assistant":
                blocks = list(m["native"])
                if not any(b["type"] in ("text", "tool_use") for b in blocks):
                    blocks.append(dict(type="text", text=NO_WORDS))
            elif m["role"] == "tool":
                blocks = [dict(type="tool_result", tool_use_id=m["tool_call_id"], content=m["content"])]
            else:
                blocks = [dict(type="text", text=m["content"])]
            if turns and turns[-1]["role"] == role:         # all results of one reply go back in one turn
                turns[-1]["content"] += blocks
            else:
                turns.append(dict(role=role, content=blocks))
        body = dict(model=model, max_tokens=max_tokens, messages=turns, cache_control=dict(type="ephemeral"))
        if system:
            body["system"] = system
        if tools:
            body.update(tools=[dict(name=t["name"], description=t["description"], input_schema=t["parameters"])
                               for t in w.TOOLS], tool_choice=dict(type=tool_choice))
        return body

    def answered(data):
        return data.get("type") == "message" and isinstance(data.get("content"), list)

    def cost(info, data):
        u = data["usage"]
        fresh, cached, written, out = counts(u["input_tokens"], u.get("cache_read_input_tokens") or 0,
                                             u.get("cache_creation_input_tokens") or 0, u["output_tokens"])
        return price(info, fresh + cached + written, fresh, cached, written, out)

    def read(data):
        blocks = [b for b in data["content"] if b["type"] != "text" or b["text"]]       # an empty text block is refused if sent back
        message = dict(role="assistant", content="".join(b["text"] for b in blocks if b["type"] == "text"), native=blocks)
        calls = [(b["id"], b["name"], json.dumps(b["input"], ensure_ascii=False)) for b in blocks if b["type"] == "tool_use"]
        if calls:
            message["tool_calls"] = tool_calls(calls)
        ending = data.get("stop_reason")
        return message, Anthropic.ENDINGS.get(ending, ending), None
