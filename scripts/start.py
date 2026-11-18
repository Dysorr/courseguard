import os

import uvicorn

from app.config import Settings
from scripts.init_db import main as initialize


if __name__ == "__main__":
    settings = Settings.from_env()
    initialize()
    uvicorn.run("app.main:app", host="127.0.0.1" if settings.local_http else "0.0.0.0",
                port=int(os.getenv("PORT", "8080")))
