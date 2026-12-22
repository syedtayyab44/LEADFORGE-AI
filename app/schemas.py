from pydantic import BaseModel, Field

class LeadRunRequest(BaseModel):
    category: str = Field(min_length=2, max_length=120)
    location: str = Field(min_length=2, max_length=180)
    limit: int = Field(default=20, ge=1, le=100)
    send_email: bool = False
