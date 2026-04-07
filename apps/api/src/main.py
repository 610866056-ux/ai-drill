from fastapi import FastAPI

app = FastAPI(title="AI Drill API", version="0.1.0")


@app.get("/")
def root():
    return {
        "name": "ai-drill",
        "status": "ok",
        "message": "AI Drill backend is running"
    }


@app.get("/health")
def health():
    return {
        "status": "healthy"
    }