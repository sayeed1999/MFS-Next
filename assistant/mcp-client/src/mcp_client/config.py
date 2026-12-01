"""Client settings. The service passes them in; this package never reads env."""

from dataclasses import dataclass


@dataclass(frozen=True)
class MfsClientConfig:
    url: str
    timeout_seconds: float = 5.0
