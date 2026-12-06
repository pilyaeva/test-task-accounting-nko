from typing import Annotated

from fastapi import Path
from pydantic import BeforeValidator

from delonko.api.schemas import ErrorOutput, parse_path_id


PathId = Annotated[int, BeforeValidator(parse_path_id), Path(ge=1, le=2_147_483_647)]
NOT_FOUND_RESPONSE = {404: {"model": ErrorOutput, "description": "Ресурс не найден"}}
