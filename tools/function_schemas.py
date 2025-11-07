from typing import List, Dict, Any

DRAFT_EMAIL: Dict[str, Any] = {
    "name": "draft_email_action",
    "description": "Generate a draft email (subject + body) and UI hints for confirmation.",
    "parameters": {
        "type": "object",
        "properties": {
            "api_request": {
                "type": "object",
                "properties": {
                    "recipient": {"type": "string"},
                    "subject": {"type": "string"},
                    "body": {"type": "string"},
                },
                "required": ["recipient", "subject", "body"],
            },
            "response": {
                "type": "string",
                "description": "Markdown-formatted email draft for the user to review.",
            },
            "followup_actions": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "action_type": {
                            "type": "string",
                            "enum": ["send_email_yes", "send_email_no"],
                        },
                        "title": {"type": "string"},
                        "details": {"type": "string"},
                    },
                    "required": ["action_type", "title"],
                },
            },
        },
        "required": ["api_request", "response", "followup_actions"],
    },
}

DRAFT_COMMENT: Dict[str, Any] = {
    "name": "draft_comment_action",
    "description": "Generate a draft comment and UI hints for confirmation.",
    "parameters": {
        "type": "object",
        "properties": {
            "api_request": {
                "type": "object",
                "properties": {
                    "commentable_type": {
                        "type": "string",
                        "enum": ["ORDER", "ITEM", "SKU", "SHIPMENT", "TRACKING"],
                    },
                    "commentable_id": {"type": "integer"},
                    "comment": {"type": "string"},
                },
                "required": ["commentable_type", "commentable_id", "comment"],
            },
            "response": {
                "type": "string",
                "description": "Markdown-formatted comment draft for the user to review.",
            },
            "followup_actions": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "action_type": {
                            "type": "string",
                            "enum": ["add_comment_yes", "add_comment_no"],
                        },
                        "title": {"type": "string"},
                        "details": {"type": "string"},
                    },
                    "required": ["action_type", "title"],
                },
            },
        },
        "required": ["api_request", "response", "followup_actions"],
    },
}

ALL_DRAFT_FUNCTIONS: List[Dict[str, Any]] = [
    DRAFT_EMAIL,
    DRAFT_COMMENT,
]
