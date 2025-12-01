from pydantic import BaseModel, Field
from typing import List, Literal, Optional
from enum import Enum


class CategoryEnum(str, Enum):
    BILLING = "Billing"
    LOGIN = "Login"
    PERFORMANCE = "Performance"
    BUG = "Bug"
    QUESTION = "Question"
    FEATURE = "Feature"
    OTHER = "Other"


class SeverityEnum(str, Enum):
    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"
    CRITICAL = "Critical"


class IssueTypeEnum(str, Enum):
    KNOWN_ISSUE = "known_issue"
    NEW_ISSUE = "new_issue"


class TriageRequest(BaseModel):
    description: str = Field(..., min_length=1)


class RelatedIssue(BaseModel):
    id: str
    title: str
    score: float = Field(..., ge=0, le=1)
    suggested_steps: str
    resolution_time: str


class TriageResponse(BaseModel):
    ticket_id: str
    summary: str
    category: CategoryEnum
    severity: SeverityEnum
    related_issues: List[RelatedIssue]
    issue_type: IssueTypeEnum
    next_step: str
    suggested_steps: Optional[str] = None


class LLMClassification(BaseModel):
    summary: str
    category: str
    severity: str


class KBEntry(BaseModel):
    id: str
    title: str
    category: str
    symptoms: List[str]
    tags: List[str]
    suggested_steps: str
    resolution_time: str
