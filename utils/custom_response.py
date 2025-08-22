from fastapi.responses import JSONResponse
from typing import Any


class CustomResponse:
    @staticmethod
    def success(message: str, data: Any = None, status_code: int = 200):
        return JSONResponse(
            status_code=status_code,
            content={
                "success": True,
                "message": message,
                "data": data,
            }
        )

    @staticmethod
    def error(message: str, data: Any = None, status_code: int = 400):
        return JSONResponse(
            status_code=status_code,
            content={
                "success": False,
                "message": message,
                "data": data,
            }
        )
