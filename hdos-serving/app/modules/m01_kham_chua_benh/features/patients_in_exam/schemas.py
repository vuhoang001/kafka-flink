"""Contract /patients-in-exam — envelope riêng, item dùng ExamVisitRow chia sẻ."""

from pydantic import Field

from ...common.schemas import ExamVisitRow, Page


class PatientsInExamPage(Page):
    items: list[ExamVisitRow] = Field(default_factory=list)
    ngay: str | None = None
