from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import get_settings, ENV_FILE
from app.routers import d365, fabric, jobs

settings = get_settings()

app = FastAPI(title="DynaSync Custom CDC Backend", version="2.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(d365.router)
app.include_router(fabric.router)
app.include_router(jobs.router)


@app.get("/health")
def health():
    return {
        "status": "ok",
        "service": "dynasync-custom-cdc-backend",
        "mode": settings.execution_mode,
        "is_mock": settings.is_mock,
        "env_file": str(ENV_FILE),
        "env_file_exists": ENV_FILE.exists(),
    }


@app.get("/healthz")
def healthz():
    return health()
