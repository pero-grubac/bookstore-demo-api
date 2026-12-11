from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from app.core.text_rules import DemoText

AuthorName = Annotated[
    str, Field(min_length=1, max_length=200, examples=["Ivo Andrić"]), DemoText(80)
]
Bio = Annotated[str, DemoText(1000)]


class AuthorBase(BaseModel):
    name: AuthorName
    bio: Bio | None = None


class AuthorCreate(AuthorBase):
    pass


class AuthorUpdate(BaseModel):
    # Omitted fields stay unchanged; `name` may be omitted but not set to null.
    name: AuthorName = None
    bio: Bio | None = None


class AuthorRead(BaseModel):
    # Plain fields: the demo text rules check input, never stored data.
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    bio: str | None
    created_at: datetime
    # Created by a demo account (a demo admin may delete only these).
    demo_created: bool
