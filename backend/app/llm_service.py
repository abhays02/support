import os
import json
import httpx
from typing import Optional

from app.models import LLMClassification, CategoryEnum, SeverityEnum


OPENROUTER_API_URL = "https://openrouter.ai/api/v1/chat/completions"

CLASSIFICATION_SYSTEM_PROMPT = """You are a concise technical support triage assistant. Extract: summary (1-2 lines), category (Billing, Login, Performance, Bug, Feature, Question, Other), severity (Low, Medium, High, Critical). Return ONLY JSON."""

NEXT_STEP_SYSTEM_PROMPT = """You are a helpful triage assistant. Given summary/category/severity and KB matches, output a <=30 word next step."""

CRITICAL_KEYWORDS = ["security", "data loss", "breach", "vulnerability", "exploit", "hack"]
HIGH_KEYWORDS = ["500", "exception", "crash", "error", "fail", "down", "outage"]


class LLMService:
    def __init__(self):
        self.api_key = os.getenv("OPENROUTER_API_KEY")
        self.model = "openai/gpt-oss-20b:free"
    
    async def classify_ticket(self, description: str) -> LLMClassification:
        if not self.api_key:
            return self._fallback_classification(description)
        
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    OPENROUTER_API_URL,
                    headers={
                        "Authorization": f"Bearer {self.api_key}",
                        "Content-Type": "application/json",
                        "HTTP-Referer": "http://localhost:8000",
                        "X-Title": "Support Ticket Triage Agent"
                    },
                    json={
                        "model": self.model,
                        "messages": [
                            {"role": "system", "content": CLASSIFICATION_SYSTEM_PROMPT},
                            {"role": "user", "content": f'Ticket description:\n"""{description}"""\nReturn JSON only.'}
                        ],
                        "temperature": 0.1,
                        "max_tokens": 500
                    }
                )
                
                if response.status_code != 200:
                    return self._fallback_classification(description)
                
                data = response.json()
                content = data["choices"][0]["message"]["content"]
                
                content = content.strip()
                if content.startswith("```json"):
                    content = content[7:]
                if content.startswith("```"):
                    content = content[3:]
                if content.endswith("```"):
                    content = content[:-3]
                content = content.strip()
                
                parsed = json.loads(content)
                
                category = parsed.get("category", "Other")
                if category not in [e.value for e in CategoryEnum]:
                    category = "Other"
                
                severity = self._adjust_severity(
                    parsed.get("severity", "Medium"),
                    description
                )
                
                return LLMClassification(
                    summary=parsed.get("summary", description[:100]),
                    category=category,
                    severity=severity
                )
                
        except Exception as e:
            print(f"LLM API error: {e}")
            return self._fallback_classification(description)
    
    def _fallback_classification(self, description: str) -> LLMClassification:
        description_lower = description.lower()
        
        category = "Other"
        if any(kw in description_lower for kw in ["login", "password", "sign in", "auth", "2fa", "sso"]):
            category = "Login"
        elif any(kw in description_lower for kw in ["bill", "invoice", "payment", "charge", "subscription"]):
            category = "Billing"
        elif any(kw in description_lower for kw in ["slow", "performance", "lag", "timeout", "speed"]):
            category = "Performance"
        elif any(kw in description_lower for kw in ["error", "bug", "crash", "fail", "broken", "not working"]):
            category = "Bug"
        elif any(kw in description_lower for kw in ["feature", "request", "would like", "suggestion"]):
            category = "Feature"
        elif any(kw in description_lower for kw in ["how", "what", "why", "when", "question", "help"]):
            category = "Question"
        
        severity = self._adjust_severity("Medium", description)
        
        summary = description[:150] + "..." if len(description) > 150 else description
        
        return LLMClassification(
            summary=summary,
            category=category,
            severity=severity
        )
    
    def _adjust_severity(self, base_severity: str, description: str) -> str:
        description_lower = description.lower()
        
        for keyword in CRITICAL_KEYWORDS:
            if keyword in description_lower:
                return "Critical"
        
        for keyword in HIGH_KEYWORDS:
            if keyword in description_lower:
                if base_severity in ["Low", "Medium"]:
                    return "High"
        
        if base_severity in [e.value for e in SeverityEnum]:
            return base_severity
        
        return "Medium"
    
    async def generate_next_step(
        self,
        summary: str,
        category: str,
        severity: str,
        kb_matches: list,
        issue_type: str,
        has_attachment: bool = False
    ) -> str:
        if issue_type == "known_issue" and kb_matches:
            top_match = kb_matches[0]
            return f"This is a known issue: {top_match.title}. Follow the suggested steps above - resolution expected {top_match.resolution_time}."
        
        if issue_type == "new_issue" and severity in ["High", "Critical"]:
            attachment_note = " Attachments received and will be reviewed." if has_attachment else ""
            return f"Escalate to backend team immediately. {severity} severity {category} issue requires urgent attention.{attachment_note}"
        
        if has_attachment:
            return f"New issue logged with attachment. Our team will review the provided files and get back to you within 24 hours."
        
        return "New issue logged. Our support team will review and follow up shortly."


llm_service = LLMService()
