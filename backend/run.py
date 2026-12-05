"""
LangkahTani Backend - Run Script
Start the FastAPI server with uvicorn.
"""

import os
import uvicorn
from app.config import get_settings

settings = get_settings()

if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 8000)),
        reload=settings.DEBUG,
        log_level="info",
    )
