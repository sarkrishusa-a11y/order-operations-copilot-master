from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from api import chat_routes, execute_routes, sql_routes, mcp_diagnosis_routes
from jose import jwt, JWTError
from tools.resources import initialize_all
from config import settings
import uvicorn

app = FastAPI(lifespan=initialize_all)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(sql_routes.router)
app.include_router(chat_routes.router)
app.include_router(execute_routes.router)
app.include_router(mcp_diagnosis_routes.router)

ALGORITHM = "HS256"

@app.middleware("http")
async def jwt_to_state(request: Request, call_next):
    auth = request.headers.get("Authorization", "")
    if auth.startswith("Bearer "):
        token = auth.split(" ", 1)[1]
        try:
            claims = jwt.decode(token, settings.JWT_SECRET, algorithms=[ALGORITHM])
            request.state.jwt_claims = claims
        except JWTError:
            raise HTTPException(status_code=401, detail="Invalid token")
    # (Optional) else: allow through for open routes
    return await call_next(request)

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8080, reload=True)