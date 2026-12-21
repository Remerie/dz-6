from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from api.routes import router
from repositories import repository
from services.task_service import ServiceError


@asynccontextmanager
async def lifespan(app: FastAPI):
    repository.init_db()
    yield


app = FastAPI(title="Task Service", lifespan=lifespan)
app.include_router(router)


@app.exception_handler(ServiceError)
def handle_service_error(request: Request, error: ServiceError):
    return JSONResponse(status_code=error.status_code, content={"detail": error.detail})


@app.get("/health")
def health():
    repository.health()
    return {"status": "ok"}
