"""Stateless wire translations for the loopback server; no tools execute here."""

import json


def require(ok):
    if not ok:
        raise ValueError("Unsupported request")


def blocks(value):
    return [dict(type="text", text=value)] if isinstance(value, str) else value


def content(parts):
    out = []
    for part in parts:
        kind = part["type"]
        if kind in ("text", "input_text"):
            require(isinstance(part["text"], str))
            out.append(dict(type="text", text=part["text"]))
        elif kind == "image":
            src = part["source"]
            require(
                src["type"] == "base64"
                and src["media_type"] in ("image/png", "image/jpeg")
            )
            url = "data:" + src["media_type"] + ";base64," + src["data"]
            out.append(dict(type="image_url", image_url=dict(url=url)))
        else:
            require(kind == "input_image" and isinstance(part["image_url"], str))
            out.append(dict(type="image_url", image_url=dict(url=part["image_url"])))
    return out


def messages(req, anthropic):
    items = req["messages"] if anthropic else req["input"]
    if not anthropic and isinstance(items, str):
        return [dict(role="user", content=items)]
    require(isinstance(items, list) and items)
    require(all(m.get("role") not in ("system", "developer") for m in items))
    last = items[-1]
    if anthropic:
        require(last["role"] == "user")
        parts = blocks(last["content"])
        if not any(p["type"] == "tool_result" for p in parts):
            return [dict(role="user", content=content(parts))]
        require(
            len(parts) == 1 and len(items) >= 3 and items[-2]["role"] == "assistant"
        )
        calls = [p for p in blocks(items[-2]["content"]) if p["type"] == "tool_use"]
        require(len(calls) == 1)
        call = calls[0]
        cid, rid = call["id"], parts[0]["tool_use_id"]
        args = json.dumps(call["input"], allow_nan=False)
        result = parts[0]["content"]
    else:
        if last.get("type", "message") == "message":
            require(last["role"] == "user")
            return [dict(role="user", content=content(blocks(last["content"])))]
        require(last["type"] == "function_call_output" and len(items) >= 2)
        call = items[-2]
        require(call["type"] == "function_call")
        cid, rid = call["call_id"], last["call_id"]
        args, result = call["arguments"], last["output"]
    require(isinstance(cid, str) and cid and cid == rid and isinstance(args, str))
    parts = blocks(result)
    require(parts and all(p["type"] in ("text", "input_text") for p in parts))
    fn = dict(name=call["name"], arguments=args)
    # Keep an actual preceding user turn for the shared client's tool-result checks.
    user = next((m for m in reversed(items[:-2]) if m.get("role") == "user"), None)
    require(user is not None)
    return [
        user,
        dict(role="assistant", tool_calls=[dict(id=cid, type="function", function=fn)]),
        dict(
            role="tool", tool_call_id=rid, content="\n".join(p["text"] for p in parts)
        ),
    ]


def translate(req, anthropic):
    require(
        not req.get("previous_response_id")
        and not req.get("conversation")
        and not req.get("background")
        and not req.get("store")
    )
    require(not req.get("instructions") and not req.get("system"))
    require((req.get("text") or {}).get("format", {}).get("type", "text") == "text")
    tools = []
    for tool in req.get("tools") or []:
        require(
            tool.get("type", "function")
            in (("custom", "function") if anthropic else ("function",))
        )
        schema = tool.get("input_schema" if anthropic else "parameters") or {}
        tools.append(
            dict(type="function", function=dict(name=tool["name"], parameters=schema))
        )
    choice = req.get("tool_choice") or "auto"
    if isinstance(choice, dict):
        kind = choice["type"]
        if kind in ("tool", "function"):
            choice = dict(type="function", function=dict(name=choice["name"]))
        else:
            choice = "required" if kind == "any" else kind
    return dict(
        model=req["model"],
        messages=messages(req, anthropic),
        tools=tools,
        tool_choice=choice,
    )


def encode(value, anthropic):
    msg = value["choices"][0]["message"]
    call = (msg.get("tool_calls") or [None])[0]
    uid = value["id"].split("-", 1)[-1]
    if call:
        fn = call["function"]
    if anthropic:
        block = (
            dict(
                type="tool_use",
                id=call["id"],
                name=fn["name"],
                input=json.loads(fn["arguments"]),
            )
            if call
            else dict(type="text", text=msg["content"])
        )
        return dict(
            type="message",
            id="msg_" + uid,
            model=value["model"],
            role="assistant",
            content=[block],
            stop_reason="tool_use" if call else "end_turn",
            stop_sequence=None,
            usage=dict(input_tokens=0, output_tokens=0),
        )
    if call:
        item = dict(
            type="function_call",
            id="fc_" + uid,
            call_id=call["id"],
            status="completed",
            **fn,
        )
    else:
        part = dict(type="output_text", text=msg["content"], annotations=[])
        item = dict(
            type="message",
            id="msg_" + uid,
            status="completed",
            role="assistant",
            content=[part],
        )
    return dict(
        id="resp_" + uid,
        object="response",
        created_at=value["created"],
        model=value["model"],
        status="completed",
        output=[item],
        error=None,
        incomplete_details=None,
        usage=None,
        parallel_tool_calls=False,
        tools=[],
        tool_choice="auto",
        store=False,
    )


def events(res, anthropic):
    if anthropic:
        block = res["content"][0]
        yield dict(
            type="message_start", message=dict(res, content=[], stop_reason=None)
        )
        if block["type"] == "text":
            start = dict(block, text="")
            delta = dict(type="text_delta", text=block["text"])
        else:
            start = dict(block, input={})
            delta = dict(
                type="input_json_delta", partial_json=json.dumps(block["input"])
            )
        yield dict(type="content_block_start", index=0, content_block=start)
        yield dict(type="content_block_delta", index=0, delta=delta)
        yield dict(type="content_block_stop", index=0)
        yield dict(
            type="message_delta",
            delta=dict(stop_reason=res["stop_reason"], stop_sequence=None),
            usage=res["usage"],
        )
        yield dict(type="message_stop")
        return
    pending = dict(res, status="in_progress", output=[])
    yield dict(type="response.created", response=pending)
    yield dict(type="response.in_progress", response=pending)
    item = res["output"][0]
    tool = item["type"] == "function_call"
    start = dict(item, status="in_progress")
    start["arguments" if tool else "content"] = "" if tool else []
    yield dict(type="response.output_item.added", output_index=0, item=start)
    loc = dict(output_index=0, item_id=item["id"])
    if tool:
        yield dict(
            type="response.function_call_arguments.delta",
            delta=item["arguments"],
            **loc,
        )
        yield dict(
            type="response.function_call_arguments.done",
            arguments=item["arguments"],
            name=item["name"],
            **loc,
        )
    else:
        loc["content_index"] = 0
        part = item["content"][0]
        yield dict(type="response.content_part.added", part=dict(part, text=""), **loc)
        yield dict(
            type="response.output_text.delta", delta=part["text"], logprobs=[], **loc
        )
        yield dict(
            type="response.output_text.done", text=part["text"], logprobs=[], **loc
        )
        yield dict(type="response.content_part.done", part=part, **loc)
    yield dict(type="response.output_item.done", output_index=0, item=item)
    yield dict(type="response.completed", response=res)
