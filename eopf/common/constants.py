from enum import Enum


class OpeningMode(Enum):
    CREATE: str = "w"
    OPEN: str = "r"
    UPDATE: str = "r+"
    APPEND: str = "a"
