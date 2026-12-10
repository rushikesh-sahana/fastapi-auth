from pydantic import BaseModel, ConfigDict, Field, AliasPath


class PostResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: int
    post_id: int
    title: str
    content: str
    user_name: str
