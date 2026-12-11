from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.core.text_rules import DemoText

FullName = Annotated[
    str, Field(min_length=1, max_length=200, examples=["Petar Petrović"]), DemoText(60)
]


class CustomerCreate(BaseModel):
    email: EmailStr
    full_name: FullName
    password: str = Field(min_length=8, max_length=128)


class CustomerUpdate(BaseModel):
    full_name: FullName = None
    password: str = Field(default=None, min_length=8, max_length=128)


class CustomerRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    # Masked (a***@example.com) when a demo admin reads other customers.
    email: str
    full_name: str
    is_admin: bool
    is_demo: bool
    created_at: datetime
