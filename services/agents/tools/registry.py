"""Tool registry and Anthropic API tool definitions."""

TOOL_DEFINITIONS = [
    {
        "name": "get_exception_details",
        "description": "Retrieve full exception details including DSE classification, raw event data, and current state.",
        "input_schema": {
            "type": "object",
            "properties": {"exception_id": {"type": "string", "description": "UUID of the exception"}},
            "required": ["exception_id"],
        },
    },
    {
        "name": "get_playbook",
        "description": "Retrieve the investigation playbook for an exception class including investigation steps and correction template.",
        "input_schema": {
            "type": "object",
            "properties": {"exception_class_id": {"type": "integer", "description": "Exception class ID (1-20)"}},
            "required": ["exception_class_id"],
        },
    },
    {
        "name": "get_oms_snapshot",
        "description": "Retrieve OMS/EMS order management system data for an event. Returns the authoritative order record.",
        "input_schema": {
            "type": "object",
            "properties": {"event_id": {"type": "string", "description": "Event ID from the feedback file"}},
            "required": ["event_id"],
        },
    },
    {
        "name": "validate_correction",
        "description": "Run DSE schema validation on a proposed correction payload to verify it meets CAT field requirements.",
        "input_schema": {
            "type": "object",
            "properties": {
                "field": {"type": "string"},
                "value": {"type": "string"},
                "exception_class_id": {"type": "integer"},
            },
            "required": ["field", "value"],
        },
    },
    {
        "name": "submit_correction_draft",
        "description": "Stage a correction draft for human review. This does NOT submit to FINRA — it queues for human approval.",
        "input_schema": {
            "type": "object",
            "properties": {
                "exception_id": {"type": "string"},
                "correction": {"type": "object"},
                "evidence_summary": {"type": "string"},
            },
            "required": ["exception_id", "correction"],
        },
    },
    {
        "name": "query_rulebook_rag",
        "description": "Search the FINRA/SEC rulebook corpus for relevant rule text, enforcement precedents, and guidance.",
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Natural language search query"},
                "top_k": {"type": "integer", "description": "Number of results (default 3)", "default": 3},
            },
            "required": ["query"],
        },
    },
    {
        "name": "lookup_security_master",
        "description": "Look up security reference data including correct ticker symbol, exchange, tick size, and lot size.",
        "input_schema": {
            "type": "object",
            "properties": {"symbol": {"type": "string", "description": "Ticker symbol to look up"}},
            "required": ["symbol"],
        },
    },
    {
        "name": "get_clock_sync",
        "description": "Get NIST clock synchronization data including drift measurement for a device and timestamp.",
        "input_schema": {
            "type": "object",
            "properties": {
                "device_id": {"type": "string", "description": "Device or system identifier"},
                "timestamp": {"type": "string", "description": "ISO 8601 timestamp to check"},
            },
            "required": ["timestamp"],
        },
    },
]

TOOL_NAME_TO_DEF = {t["name"]: t for t in TOOL_DEFINITIONS}
