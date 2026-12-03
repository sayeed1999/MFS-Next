"""The 8 LLM tools: argument models (extra forbidden), JSON schemas, phase -> allowed tools."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from ai.llm.types import ToolSpec

Action = Literal["send_money", "cash_out", "mobile_recharge"]


class _Args(BaseModel):
    model_config = ConfigDict(extra="forbid")


class StartAction(_Args):
    action: Action
    phrasing: Literal["command", "request"]
    receiver: str | None = Field(default=None, min_length=1, max_length=60)
    agent: str | None = Field(default=None, min_length=1, max_length=60)
    phone_number: str | None = Field(default=None, min_length=1, max_length=20)
    use_own_number: bool | None = None
    amount: float | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def _slots_belong(self) -> "StartAction":
        own = {
            "send_money": {"receiver"},
            "cash_out": {"agent"},
            "mobile_recharge": {"phone_number", "use_own_number"},
        }[self.action]
        for slot in ("receiver", "agent", "phone_number", "use_own_number"):
            if getattr(self, slot) is not None and slot not in own:
                raise ValueError(f"{slot} does not belong to {self.action}")
        return self


class UpdateDetails(_Args):
    receiver: str | None = Field(default=None, min_length=1, max_length=60)
    agent: str | None = Field(default=None, min_length=1, max_length=60)
    phone_number: str | None = Field(default=None, min_length=1, max_length=20)
    use_own_number: bool | None = None
    amount: float | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def _at_least_one(self) -> "UpdateDetails":
        if all(v is None for v in self.model_dump().values()):
            raise ValueError("at least one detail is required")
        return self


class AnswerYesNo(_Args):
    answer: Literal["yes", "no"]


class CancelAction(_Args):
    pass


class ShowBalance(_Args):
    pass


class ShowTransactions(_Args):
    limit: int = Field(default=5, ge=1, le=100)


class AskClarification(_Args):
    reason: Literal["unclear", "ambiguous_action"]
    candidate_actions: (
        list[Literal["send_money", "cash_out", "mobile_recharge", "view_balance"]] | None
    ) = Field(default=None, min_length=2, max_length=4)

    @model_validator(mode="after")
    def _candidates(self) -> "AskClarification":
        if self.reason == "ambiguous_action" and not self.candidate_actions:
            raise ValueError("candidate_actions is required for ambiguous_action")
        return self


class ShowHelp(_Args):
    reason: Literal["greeting", "capabilities", "out_of_scope"]


TOOL_MODELS: dict[str, type[_Args]] = {
    "start_action": StartAction,
    "update_details": UpdateDetails,
    "answer_yes_no": AnswerYesNo,
    "cancel_action": CancelAction,
    "show_balance": ShowBalance,
    "show_transactions": ShowTransactions,
    "ask_clarification": AskClarification,
    "show_help": ShowHelp,
}

DESCRIPTIONS: dict[str, str] = {
    "start_action": "Start send money, cash out, or mobile recharge with any details already given.",
    "update_details": (
        "Give or correct details of the action in progress. Pass every detail found."
    ),
    "answer_yes_no": (
        "The customer's yes or no to the pending question (confirm the payment, or drop the "
        "current action)."
    ),
    "cancel_action": "The customer wants to stop or cancel the current action.",
    "show_balance": "Show the customer's current balance. No confirmation, no PIN.",
    "show_transactions": "Show the customer's recent transactions, newest first.",
    "ask_clarification": (
        "Use when the request is unclear or could be more than one action. Never guess."
    ),
    "show_help": "Greet, list what the app can do, or refuse an out-of-scope request.",
}

_READ = ("show_balance", "show_transactions", "show_help", "ask_clarification")
ALLOWED_BY_PHASE: dict[str, tuple[str, ...]] = {
    "idle": ("start_action", *_READ),
    "collecting": ("update_details", "cancel_action", "start_action", *_READ),
    "awaiting_choice": ("update_details", "cancel_action", "start_action", *_READ),
    "awaiting_confirmation": (
        "answer_yes_no",
        "update_details",
        "cancel_action",
        "start_action",
        *_READ,
    ),
    "awaiting_switch": ("answer_yes_no", "cancel_action", "ask_clarification"),
    "awaiting_pin": (),
}


def allowed_tools(phase: str) -> tuple[str, ...]:
    return ALLOWED_BY_PHASE.get(phase, ())


def tool_definitions(phase: str) -> list[ToolSpec]:
    specs = []
    for name in allowed_tools(phase):
        schema = TOOL_MODELS[name].model_json_schema()
        schema.pop("title", None)
        specs.append(ToolSpec(name=name, description=DESCRIPTIONS[name], parameters=schema))
    return specs
