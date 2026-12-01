"""ChatError: the API errors the chat engine raises (contracts/ai.md, contracts/api.md)."""


class ChatError(Exception):
    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(f"{code}: {message}")
        self.status = status
        self.code = code
        self.message = message
