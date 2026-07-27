"""Business logic /ai/flags — CÒN LÀ MOCK (không cần repository).

Cần cột cờ AI + độ tin cậy trên `fact_cdha` mới thay được bằng số thật; spec CĐHA
hiện chưa có hai cột đó.
"""

from ... import data


class AiFlagsService:
    def flags(self) -> list[dict]:
        return data.AI_FLAGS
