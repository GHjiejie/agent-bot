from typing import Any


def success_response(data: Any) -> dict[str, Any]:
    return {"code": 0, "message": "success", "data": data}

