"""Convert Gemini-format tool declarations to OpenAI chat completions format.

Gemini format:
    {"name": "get_table_columns",
     "description": "...",
     "parameters": {"type": "object", "properties": {...}, "required": [...]}}

OpenAI format:
    {"type": "function",
     "function": {
         "name": "get_table_columns",
         "description": "...",
         "parameters": {"type": "object", "properties": {...}, "required": [...]}}}
"""


def convert_to_openai_tools(gemini_tools: list) -> list:
    """Wrap each Gemini tool declaration in OpenAI's {"type": "function", "function": ...} envelope."""
    openai_tools = []
    for t in gemini_tools:
        params = t.get("parameters", {"type": "object", "properties": {}})
        # Ensure properties exists even if empty (OpenAI requires it)
        if "properties" not in params:
            params["properties"] = {}
        openai_tools.append({
            "type": "function",
            "function": {
                "name": t["name"],
                "description": t.get("description", ""),
                "parameters": params,
            },
        })
    return openai_tools
