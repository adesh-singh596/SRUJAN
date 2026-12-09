from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

if __package__:
    from .database import init_db
    from .routers import customers, demo, feedback, import_csv, themes
else:
    from database import init_db
    from routers import customers, demo, feedback, import_csv, themes


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Run startup tasks when the FastAPI app boots."""
    # Ensure data/ folder exists and create database tables.
    init_db()
    yield


app = FastAPI(title="Srujan", lifespan=lifespan)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Format request validation errors using Contract 3's error shape."""
    details = [
        {
            "field": ".".join(str(part) for part in err.get("loc", [])),
            "message": err.get("msg", "Invalid value"),
        }
        for err in exc.errors()
    ]
    return JSONResponse(
        status_code=422,
        content={"error": "Validation error", "details": details},
    )


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    """Format HTTP errors using Contract 3's error shape."""
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": str(exc.detail), "details": []},
    )


app.include_router(feedback.router)
app.include_router(import_csv.router)
app.include_router(themes.router)
app.include_router(demo.router)
app.include_router(customers.router)


@app.get("/")
def health():
    return {"status": "ok"}