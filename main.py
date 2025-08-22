from fastapi  import FastAPI
import models
from database import engine
from routers import auth, users, admin
from fastapi.exceptions import RequestValidationError
from fastapi import Request
from starlette.exceptions import HTTPException as StarletteHTTPException
from utils.custom_response import CustomResponse


app = FastAPI()

models.Base.metadata.create_all(bind=engine)

app.include_router(auth.router)
app.include_router(users.router)
app.include_router(admin.router)


# Register custom exception handlers


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    errors = []
    for err in exc.errors():
        field = " → ".join(str(loc) for loc in err["loc"])
        errors.append({
            "field": field,
            "message": err["msg"]
        })

    return CustomResponse.error(
        message="Validation failed",
        data=errors,
        status_code=422
    )

@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    return CustomResponse.error(
        message=exc.detail,
        status_code=exc.status_code
    )