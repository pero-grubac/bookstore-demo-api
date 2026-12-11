from datetime import datetime

from pydantic import BaseModel, ConfigDict


class SentEmailRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_id: int | None
    recipient: str
    subject: str
    body: str
    html_body: str | None
    sent_at: datetime
