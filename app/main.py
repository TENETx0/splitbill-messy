from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.routes_expenses import router as expenses_router
from app.routes_groups import router as groups_router


async def reject_request(
    request: Request, error: RequestValidationError
) -> JSONResponse:
    # Do not echo the input: NaN or a lone surrogate cannot be written back as JSON.
    detail = [
        {key: item[key] for key in ("type", "loc", "msg")} for item in error.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": detail})


def create_app() -> FastAPI:
    application = FastAPI(title="SplitBill")
    application.include_router(groups_router)
    application.include_router(expenses_router)
    application.add_exception_handler(RequestValidationError, reject_request)
    return application
