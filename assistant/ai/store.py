"""In-memory conversations: state, customer, slots, queue, last 6 turns. Max 100, LRU."""

import copy
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Any

MAX_CONVERSATIONS = 100
MAX_TURNS = 6


@dataclass
class Conversation:
    id: str
    customer_id: str
    state: str = "idle"
    action: str | None = None
    slots: dict[str, Any] = field(default_factory=dict)
    queue: list[dict[str, Any]] = field(default_factory=list)
    turns: list[dict[str, str]] = field(default_factory=list)  # {"user": ..., "reply": ...}

    def remember(self, user: str, reply: str) -> None:
        self.turns.append({"user": user, "reply": reply})
        del self.turns[:-MAX_TURNS]

    def snapshot(self) -> "Conversation":
        return copy.deepcopy(self)


class ConversationStore:
    def __init__(self, limit: int = MAX_CONVERSATIONS) -> None:
        self._limit = limit
        self._items: OrderedDict[str, Conversation] = OrderedDict()

    def save(self, conv: Conversation) -> None:
        self._items[conv.id] = conv
        self._items.move_to_end(conv.id)
        while len(self._items) > self._limit:
            self._items.popitem(last=False)

    def get(self, conversation_id: str) -> Conversation | None:
        conv = self._items.get(conversation_id)
        if conv is not None:
            self._items.move_to_end(conversation_id)
        return conv

    def reset_all(self) -> None:
        self._items.clear()

    def __len__(self) -> int:
        return len(self._items)
