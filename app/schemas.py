from typing import Literal
from pydantic import BaseModel, Field

class LeadRunRequest(BaseModel):
    category: str = Field(min_length=2, max_length=120)
    market_type: Literal["B2B", "B2C", "Both"] = "B2B"
    country: str = Field(default="Pakistan", min_length=2, max_length=80)
    city: str = Field(default="Lahore", max_length=100)
    location: str | None = Field(default=None, max_length=180)
    employee_range: str | None = Field(default=None, max_length=40)
    revenue_range: str | None = Field(default=None, max_length=60)
    company_type: str | None = Field(default=None, max_length=40)
    buyer_role: str | None = Field(default=None, max_length=100)
    use_case: str | None = Field(default=None, max_length=180)
    keywords: str = Field(default="", max_length=240)
    limit: int = Field(default=20, ge=1, le=1000)
    send_email: bool = False

    @property
    def full_location(self) -> str:
        return ", ".join(part.strip() for part in [self.city, self.country] if part and part.strip())
