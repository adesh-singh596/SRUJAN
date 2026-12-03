from contextlib import asynccontextmanager

from fastapi import FastAPI

if __package__:
    from .database import init_db
else:
    from database import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Run startup tasks when the FastAPI app boots."""
    # Ensure data/ folder exists and create database tables.
    init_db()
    yield


app = FastAPI(title="Srujan", lifespan=lifespan)


@app.get("/")
def health():
    return {"status": "ok"}