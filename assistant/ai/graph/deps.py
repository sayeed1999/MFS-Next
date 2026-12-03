"""GraphDeps: what nodes use besides state. Not in state, never checkpointed."""

import logging
from dataclasses import dataclass

from mcp_client import MfsClient

from ai.graph.pin_vault import PinVault
from ai.llm import LLMClient
from config import AISettings


@dataclass(frozen=True)
class GraphDeps:
    settings: AISettings
    mfs: MfsClient
    model: LLMClient
    pin_vault: PinVault
    logger: logging.Logger
