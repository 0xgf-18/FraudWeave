"""Request/response contracts for the citizen check endpoints."""

from __future__ import annotations

from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class CheckKind(StrEnum):
    MESSAGE = "message"
    LINK = "link"
    SCREENSHOT = "screenshot"


class CheckRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: CheckKind
    text: str | None = Field(default=None, min_length=1, max_length=5000)
    url: str | None = Field(default=None, min_length=1, max_length=2048)
    evidence_id: UUID | None = None

    @model_validator(mode="after")
    def _shape(self) -> CheckRequest:
        if self.kind is CheckKind.MESSAGE and (self.text is None or self.url is not None):
            raise ValueError("message checks require text only")
        if self.kind is CheckKind.LINK and (self.url is None or self.text is not None):
            raise ValueError("link checks require url only")
        if self.kind is CheckKind.SCREENSHOT and (self.url is not None or self.evidence_id is None):
            raise ValueError("screenshot checks require evidence_id and no url")
        return self
