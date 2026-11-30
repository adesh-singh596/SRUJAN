from fastapi import FastAPI

app = FastAPI(title="Srujan")

@app.get("/")
def health():
    return {"status": "ok"}