from typing import List, Optional
from pydantic import BaseModel, ConfigDict


class CategoryCreate(BaseModel):
    name: str
    parent_id: Optional[int] = None


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    parent_id: Optional[int] = None


class CategoryTreeNode(BaseModel):
    id: int
    name: str
    children: List["CategoryTreeNode"] = []


CategoryTreeNode.model_rebuild()
