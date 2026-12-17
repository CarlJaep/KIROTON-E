"""Start the server using FITMIRROR_HOST / FITMIRROR_PORT:  python run.py"""
import uvicorn

from app import config

if __name__ == "__main__":
    uvicorn.run("app.main:app", host=config.HOST, port=config.PORT, reload=False)
