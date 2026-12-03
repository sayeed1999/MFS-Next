"""Guardrails G1 (allow-list + phase), G2 (arguments), G6 (limits). G5: the model never names
a customer; nodes read customer_id from graph state only."""

import logging
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel, ValidationError

from ai.tools import TOOL_MODELS, allowed_tools

MAX_ROUNDS = 5
MAX_CALLS = 8


@dataclass(frozen=True)
class Rejected:
    error: str  # TOOL_NOT_ALLOWED | INVALID_ARGUMENTS


@dataclass(frozen=True)
class Accepted:
    args: BaseModel


def check_call(
    name: str, arguments: dict[str, Any], phase: str, log: logging.Logger
) -> Accepted | Rejected:
    if name not in TOOL_MODELS or name not in allowed_tools(phase):
        # Tool name only (never arguments); cut so a hostile name cannot flood the log.
        log.warning(f"TOOL_NOT_ALLOWED {name[:64]}")
        return Rejected("TOOL_NOT_ALLOWED")
    try:
        return Accepted(TOOL_MODELS[name].model_validate(arguments))
    except ValidationError:
        log.warning(f"INVALID_ARGUMENTS {name}")
        return Rejected("INVALID_ARGUMENTS")
