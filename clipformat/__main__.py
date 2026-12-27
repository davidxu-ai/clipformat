"""`python -m clipformat` arranca la aplicación en http://127.0.0.1:8000"""
import os

import uvicorn

uvicorn.run("clipformat.api:app", host=os.getenv("HOST", "127.0.0.1"), port=int(os.getenv("PORT", "8000")))
