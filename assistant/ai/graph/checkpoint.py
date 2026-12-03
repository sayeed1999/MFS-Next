"""Checkpointer factory. Prototype: InMemorySaver (lost on restart). Upgrade path: swap in
langgraph-checkpoint-sqlite or -postgres here only."""

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import InMemorySaver

from config import AISettings


def make_checkpointer(settings: AISettings) -> BaseCheckpointSaver:
    return InMemorySaver()


def delete_thread(saver: BaseCheckpointSaver, thread_id: str) -> None:
    saver.delete_thread(thread_id)
