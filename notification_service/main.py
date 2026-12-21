from contextlib import asynccontextmanager

from fastapi import FastAPI

from api.routes import router
from repositories import repository


@asynccontextmanager
async def lifespan(app: FastAPI):
    repository.init_db()
    yield


app = FastAPI(title="Notification Service", lifespan=lifespan)
app.include_router(router)


@app.get("/health")
def health():
    repository.health()
    return {"status": "ok"}
