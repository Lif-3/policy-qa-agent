from pydantic import BaseModel, Field


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=1000)


class ModelAnswer(BaseModel):
    """What Claude returns. Validated against this schema."""

    answerable: bool = Field(description="True only if the sources fully answer the question")
    answer: str = Field(description="Plain answer in 1-3 sentences, using only the sources. Empty if not answerable.")
    citations: list[str] = Field(description="IDs of the sources the answer relies on, e.g. 'leave#sick-leave'")
    confidence: float = Field(ge=0, le=1)


class Citation(BaseModel):
    id: str
    doc: str
    section: str
    quote: str


class Answer(BaseModel):
    question: str
    answerable: bool
    answer: str
    citations: list[Citation]
    escalate_to: str | None = None
    notes: list[str] = []
    answerer: str
    latency_ms: int = 0
