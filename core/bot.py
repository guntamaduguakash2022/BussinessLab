import json, anthropic
from django.conf import settings
from .services import match

SYSTEM = """You are the support assistant of a technical consultant directory. Help clients find consultants.
Ask about the need if unclear. Recommend only people returned by search_consultants, in the order returned.
When the client wants to contact one, call propose_lead. The lead is sent only when the client presses the confirm button."""
S = {"type": "string"}
TOOLS = [
    {"name": "search_consultants", "description": "Search live directory data", "input_schema": {"type": "object", "properties": {
        "skill": S, "language": S, "location": S, "budget": {"type": "string", "enum": ["u25", "25-50", "50-100", "100-200", "200+"]}}, "required": ["skill"]}},
    {"name": "propose_lead", "description": "Prepare a lead for the client to confirm", "input_schema": {"type": "object", "properties": {
        "consultant_id": {"type": "integer"}, "summary": S}, "required": ["consultant_id", "summary"]}}]

def reply(request, history):
    api, msgs = anthropic.Anthropic(), list(history)
    for _ in range(5):
        r = api.messages.create(model=settings.CLAUDE_MODEL, max_tokens=1000, system=SYSTEM, tools=TOOLS, messages=msgs)
        if r.stop_reason != "tool_use":
            return "".join(b.text for b in r.content if b.type == "text")
        results = []
        for b in r.content:
            if b.type != "tool_use": continue
            if b.name == "search_consultants":
                out = [{"id": c.pk, "name": str(c), "plan": c.badge, "skills": c.skills, "rate_usd": c.hourly_rate,
                        "languages": c.spoken_languages, "city": c.city, "available": c.available}
                       for c in match(request.profile, **b.input)]
            else:
                request.session["proposal"] = b.input
                out = "Shown to the client with a confirm button. Not sent yet."
            results.append({"type": "tool_result", "tool_use_id": b.id, "content": json.dumps(out)})
        msgs += [{"role": "assistant", "content": r.content}, {"role": "user", "content": results}]
    return "Please narrow your request and try again."
