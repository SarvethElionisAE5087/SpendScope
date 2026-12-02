from fastapi import FastAPI

app = FastAPI(title="SpendScope")


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "healthy", "application": "SpendScope"}