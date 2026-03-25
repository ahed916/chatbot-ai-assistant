from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import List, Dict
from openai import OpenAI
import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

app = FastAPI(title="RedMind Chat API")

# CORS Configuration - Allow your React frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:8080",
        "http://127.0.0.1:8080",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize OpenRouter client
client = OpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key=os.getenv("OPENROUTER_API_KEY"),
)

# Request model with proper types


class ChatRequest(BaseModel):
    messages: List[Dict[str, str]] = Field(..., description="Chat history in OpenAI format")

# Response model


class ChatResponse(BaseModel):
    reply: str
    model: str


@app.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest):
    try:
        response = client.chat.completions.create(
            model="nvidia/nemotron-3-super-120b-a12b:free",
            messages=req.messages,
            max_tokens=1024,
        )
        return ChatResponse(
            reply=response.choices[0].message.content,
            model=response.model
        )
    except Exception as e:
        print(f"API Error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to get AI response: {str(e)}")


@app.get("/health")
async def health():
    """Simple endpoint to check if the backend is running"""
    return {"status": "ok", "service": "RedMind Chat API"}
