"""PinVault: holds a PIN between submit_pin and the execute node. Single use. The PIN never
enters graph state, a checkpoint, a log, or a model call; only the random ticket does."""

import secrets


class PinTicketError(LookupError):
    """The ticket is unknown, already used, or discarded."""


class PinVault:
    def __init__(self) -> None:
        self._items: dict[str, str] = {}

    def put(self, pin: str) -> str:
        ticket = secrets.token_urlsafe(16)
        self._items[ticket] = pin
        return ticket

    def take(self, ticket: str) -> str:
        pin = self._items.pop(ticket, None)
        if pin is None:
            raise PinTicketError("unknown or used PIN ticket")
        return pin

    def discard(self, ticket: str) -> None:
        self._items.pop(ticket, None)

    def clear(self) -> None:
        self._items.clear()

    def __contains__(self, ticket: object) -> bool:
        return ticket in self._items

    def __len__(self) -> int:
        return len(self._items)

    def __repr__(self) -> str:
        return f"PinVault(entries={len(self._items)})"
