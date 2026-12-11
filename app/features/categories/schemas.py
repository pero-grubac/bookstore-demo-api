from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from app.core.text_rules import DemoText

CategoryName = Annotated[
    str, Field(min_length=1, max_length=100, examples=["Fantasy"]), DemoText(40)
]


class CategoryCreate(BaseModel):
    name: CategoryName


class CategoryUpdate(BaseModel):
    # Omitted fields stay unchanged; `name` may be omitted but not set to null.
    name: CategoryName = None


class CategoryRead(BaseModel):
    # Plain fields: the demo text rules check input, never stored data.
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    # Created by a demo account (a demo admin may delete only these).
    demo_created: bool
