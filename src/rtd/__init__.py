from rtd.api import app


def main() -> None:
    import uvicorn

    uvicorn.run("rtd.api:app", host="127.0.0.1", port=8000, reload=False)
