from enum import Enum


class OpeningInfo:
    def __init__(self, str_mode: str):
        self.file_opening_mode: str = str_mode


class OpeningMode(Enum):
    CREATE: OpeningInfo = OpeningInfo("w")
    CREATE_OVERWRITE: OpeningInfo = OpeningInfo("w")
    OPEN: OpeningInfo = OpeningInfo("r")
    UPDATE: OpeningInfo = OpeningInfo("r+")
    APPEND: OpeningInfo = OpeningInfo("a")
