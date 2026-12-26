"""Who is asking. Version 1 has one local owner. Access codes will replace this function."""

from typing import Annotated

from fastapi import Depends

from ..db import LOCAL_OWNER


def current_owner() -> str:
    return LOCAL_OWNER


Owner = Annotated[str, Depends(current_owner)]
