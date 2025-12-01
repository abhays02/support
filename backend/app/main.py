import os
import random
import string
import csv
from datetime import datetime
from fastapi import FastAPI, HTTPException, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import Optional, List
from dotenv import load_dotenv
from pathlib import Path

from app.models import TriageRequest, TriageResponse, CategoryEnum, SeverityEnum, IssueTypeEnum
from app.kb_search import kb_engine
from app.llm_service import llm_service
from app.conversation import conversation_manager

load_dotenv()

app = FastAPI(
    title="Support Ticket Triage Agent",
    description="AI-powered support ticket classification and routing",
    version="2.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(exist_ok=True)

DATA_DIR = Path("data")
DATA_DIR.mkdir(exist_ok=True)
TICKETS_FILE = DATA_DIR / "tickets.csv"

SIMILARITY_THRESHOLD = 0.55


def save_ticket_to_csv(ticket_data: dict):
    """Save ticket data to CSV file"""
    file_exists = TICKETS_FILE.exists()
    
    with open(TICKETS_FILE, 'a', newline='', encoding='utf-8') as f:
        fieldnames = ['ticket_id', 'created_at', 'summary', 'category', 'severity', 
                      'issue_type', 'next_step', 'suggested_steps', 'conversation_id']
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        
        if not file_exists:
            writer.writeheader()
        
        writer.writerow(ticket_data)


class KBMatchInfo(BaseModel):
    title: str
    score: int
    suggested_steps: str
    resolution_time: str


class ChatRequest(BaseModel):
    conversation_id: Optional[str] = None
    message: str
    has_attachment: bool = False


class ChatResponse(BaseModel):
    conversation_id: str
    message: str
    needs_more_info: bool
    suggested_action: Optional[str] = None
    detected_category: Optional[str] = None
    detected_severity: Optional[str] = None
    is_off_topic: bool = False
    ready_to_triage: bool = False
    issue_type: Optional[str] = None  # "known_issue" or "new_issue"
    kb_matches: Optional[List[KBMatchInfo]] = None


class StartConversationResponse(BaseModel):
    conversation_id: str
    message: str


def generate_ticket_id() -> str:
    """Generate a user-friendly ticket ID"""
    date_part = datetime.now().strftime("%Y%m%d")
    random_part = ''.join(random.choices(string.ascii_uppercase + string.digits, k=4))
    return f"TKT-{date_part}-{random_part}"


@app.get("/health")
async def health_check():
    return {"status": "healthy", "version": "2.0.0"}


@app.post("/conversation/start", response_model=StartConversationResponse)
async def start_conversation():
    conv_id = conversation_manager.create_conversation()
    return StartConversationResponse(
        conversation_id=conv_id,
        message="Hi! I'm here to help you with any issues. What's going on?"
    )


@app.post("/conversation/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    if not request.message.strip():
        raise HTTPException(status_code=400, detail="Message cannot be empty")
    
    conv_id = request.conversation_id
    if not conv_id:
        conv_id = conversation_manager.create_conversation()
    
    response = await conversation_manager.chat(
        conv_id, 
        request.message, 
        has_attachment=request.has_attachment
    )
    
    # Process KB matches if present
    kb_matches = None
    if response.get("kb_matches"):
        kb_matches = [KBMatchInfo(**m) for m in response["kb_matches"]]
    elif response.get("kb_match"):
        kb_matches = [KBMatchInfo(**response["kb_match"])]
    
    return ChatResponse(
        conversation_id=conv_id,
        message=response.get("message", "I'm having trouble understanding. Could you rephrase that?"),
        needs_more_info=response.get("needs_more_info", True),
        suggested_action=response.get("suggested_action"),
        detected_category=response.get("detected_category"),
        detected_severity=response.get("detected_severity"),
        is_off_topic=response.get("is_off_topic", False),
        ready_to_triage=response.get("ready_to_triage", False),
        issue_type=response.get("issue_type"),
        kb_matches=kb_matches
    )


@app.post("/conversation/{conv_id}/upload")
async def upload_file(conv_id: str, file: UploadFile = File(...)):
    allowed_types = ["image/png", "image/jpeg", "image/gif", "image/webp", "application/pdf"]
    
    if file.content_type not in allowed_types:
        raise HTTPException(
            status_code=400, 
            detail=f"File type not allowed. Supported: PNG, JPEG, GIF, WebP, PDF"
        )
    
    max_size = 10 * 1024 * 1024
    content = await file.read()
    if len(content) > max_size:
        raise HTTPException(status_code=400, detail="File too large. Maximum 10MB allowed.")
    
    file_ext = file.filename.split(".")[-1] if file.filename else "bin"
    saved_filename = f"{conv_id}_{file.filename}"
    file_path = UPLOAD_DIR / saved_filename
    
    with open(file_path, "wb") as f:
        f.write(content)
    
    conversation_manager.add_attachment_info(conv_id, file.filename, file.content_type)
    
    return {
        "success": True,
        "filename": file.filename,
        "message": "File uploaded successfully. I'll take this into account for your issue."
    }


@app.post("/conversation/{conv_id}/submit", response_model=TriageResponse)
async def submit_ticket(conv_id: str):
    context = conversation_manager.get_full_context(conv_id)
    
    if not context.strip():
        raise HTTPException(status_code=400, detail="No conversation context found")
    
    classification = await llm_service.classify_ticket(context)
    related_issues = kb_engine.get_related_issues(context, top_k=3)
    
    if related_issues and related_issues[0].score >= SIMILARITY_THRESHOLD:
        issue_type = IssueTypeEnum.KNOWN_ISSUE
        suggested_steps = related_issues[0].suggested_steps
    else:
        issue_type = IssueTypeEnum.NEW_ISSUE
        suggested_steps = "Our support team will review your issue and get back to you within 2-4 hours."
    
    meta = conversation_manager.conversation_meta.get(conv_id, {})
    has_attachment = meta.get("has_attachment", False)
    
    next_step = await llm_service.generate_next_step(
        summary=classification.summary,
        category=classification.category,
        severity=classification.severity,
        kb_matches=related_issues,
        issue_type=issue_type.value,
        has_attachment=has_attachment
    )
    
    ticket_id = generate_ticket_id()
    
    # Save ticket to CSV
    save_ticket_to_csv({
        'ticket_id': ticket_id,
        'created_at': datetime.now().isoformat(),
        'summary': classification.summary,
        'category': classification.category,
        'severity': classification.severity,
        'issue_type': issue_type.value,
        'next_step': next_step,
        'suggested_steps': suggested_steps,
        'conversation_id': conv_id
    })
    
    return TriageResponse(
        ticket_id=ticket_id,
        summary=classification.summary,
        category=CategoryEnum(classification.category),
        severity=SeverityEnum(classification.severity),
        related_issues=related_issues,
        issue_type=issue_type,
        next_step=next_step,
        suggested_steps=suggested_steps
    )


@app.post("/triage", response_model=TriageResponse)
async def triage_ticket(request: TriageRequest):
    description = request.description.strip()
    
    if not description:
        raise HTTPException(status_code=400, detail="description is required")
    
    classification = await llm_service.classify_ticket(description)
    related_issues = kb_engine.get_related_issues(description, top_k=3)
    
    if related_issues and related_issues[0].score >= SIMILARITY_THRESHOLD:
        issue_type = IssueTypeEnum.KNOWN_ISSUE
    else:
        issue_type = IssueTypeEnum.NEW_ISSUE
    
    next_step = await llm_service.generate_next_step(
        summary=classification.summary,
        category=classification.category,
        severity=classification.severity,
        kb_matches=related_issues,
        issue_type=issue_type.value
    )
    
    # Get suggested steps from the best matching KB entry
    suggested_steps = None
    if related_issues and related_issues[0].score >= SIMILARITY_THRESHOLD:
        suggested_steps = related_issues[0].suggested_steps
    
    # Generate ticket ID
    ticket_id = generate_ticket_id()
    
    return TriageResponse(
        ticket_id=ticket_id,
        summary=classification.summary,
        category=CategoryEnum(classification.category),
        severity=SeverityEnum(classification.severity),
        related_issues=related_issues,
        issue_type=issue_type,
        next_step=next_step,
        suggested_steps=suggested_steps
    )


# Serve static frontend files (must be after all API routes)
STATIC_DIR = Path(__file__).parent.parent / "static"
if STATIC_DIR.exists():
    app.mount("/assets", StaticFiles(directory=STATIC_DIR / "assets"), name="assets")
    
    @app.get("/{full_path:path}")
    async def serve_frontend(full_path: str):
        file_path = STATIC_DIR / full_path
        if file_path.exists() and file_path.is_file():
            return FileResponse(file_path)
        return FileResponse(STATIC_DIR / "index.html")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
