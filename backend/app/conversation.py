import os
import json
import httpx
import uuid
from typing import Optional, List, Dict, Any
from datetime import datetime

from app.kb_search import kb_engine

OPENROUTER_API_URL = "https://openrouter.ai/api/v1/chat/completions"

SYSTEM_PROMPT = """You are a support agent. Be brief.

After user describes their issue clearly (what happened), set ready=true.
If unclear, ask ONE short question and set ready=false.

RESPOND IN JSON ONLY:
{"message": "your response", "ready": true|false}"""


class ConversationManager:
    def __init__(self):
        self.api_key = os.getenv("OPENROUTER_API_KEY")
        self.model = "openai/gpt-oss-20b:free"
        self.conversations: Dict[str, List[Dict[str, str]]] = {}
        self.conversation_meta: Dict[str, Dict[str, Any]] = {}
    
    def create_conversation(self) -> str:
        conv_id = str(uuid.uuid4())[:8]
        self.conversations[conv_id] = []
        self.conversation_meta[conv_id] = {"kb_shown": False}
        return conv_id
    
    def get_conversation(self, conv_id: str) -> Optional[List[Dict[str, str]]]:
        return self.conversations.get(conv_id)
    
    def add_attachment_info(self, conv_id: str, filename: str, file_type: str):
        if conv_id in self.conversation_meta:
            self.conversation_meta[conv_id]["has_attachment"] = True
    
    async def chat(self, conv_id: str, user_message: str, has_attachment: bool = False) -> Dict[str, Any]:
        # Initialize if needed
        if conv_id not in self.conversations:
            self.conversations[conv_id] = []
            self.conversation_meta[conv_id] = {"kb_shown": False}
        
        meta = self.conversation_meta[conv_id]
        
        # Quick greeting
        if self._is_greeting(user_message):
            return {
                "message": "Hey! What issue can I help you with today?",
                "needs_more_info": True,
                "ready_to_triage": False,
                "issue_type": "new_issue"
            }
        
        # Add message to history
        self.conversations[conv_id].append({"role": "user", "content": user_message})
        
        # Search KB
        kb_matches = []
        is_known_issue = False
        if not meta.get("kb_shown"):
            kb_matches, is_known_issue = self._search_kb(user_message)
            if kb_matches:
                meta["kb_shown"] = True
        
        # KNOWN ISSUE - show steps and offer ticket
        if is_known_issue and kb_matches:
            top = kb_matches[0]
            response = {
                "message": f"I found a solution:\n\n{top['suggested_steps']}\n\nWould you like me to create a support ticket?",
                "needs_more_info": False,
                "ready_to_triage": True,
                "suggested_action": "submit_ticket",
                "issue_type": "known_issue",
                "kb_matches": kb_matches
            }
            self.conversations[conv_id].append({"role": "assistant", "content": response["message"]})
            return response
        
        # Ask LLM - it decides if we have enough info
        llm_response = await self._get_llm_response(conv_id)
        ready = llm_response.get("ready", False)
        
        response = {
            "message": llm_response.get("message", "Could you describe your issue?"),
            "needs_more_info": not ready,
            "ready_to_triage": ready,
            "issue_type": "new_issue"
        }
        if ready:
            response["suggested_action"] = "submit_ticket"
        
        self.conversations[conv_id].append({"role": "assistant", "content": response["message"]})
        return response
    
    def _is_greeting(self, msg: str) -> bool:
        words = msg.lower().strip().split()
        greetings = ["hi", "hello", "hey", "howdy", "hola"]
        return len(words) <= 3 and any(g in msg.lower() for g in greetings)
    
    def _search_kb(self, user_message: str) -> tuple:
        """Search KB and return (matches, is_known_issue)"""
        related = kb_engine.get_related_issues(user_message, top_k=3)
        
        if not related:
            return [], False
        
        matches = []
        for issue in related:
            if issue.score >= 0.50:
                matches.append({
                    "title": issue.title,
                    "score": round(issue.score * 100),
                    "suggested_steps": issue.suggested_steps,
                    "resolution_time": issue.resolution_time
                })
        
        # Known issue if top match is 55%+
        is_known = len(matches) > 0 and matches[0]["score"] >= 55
        return matches, is_known
    
    async def _get_llm_response(self, conv_id: str) -> Dict[str, Any]:
        """Get response from LLM"""
        
        if not self.api_key:
            return {"message": "What happened exactly? What were you trying to do?"}
        
        try:
            messages = [{"role": "system", "content": SYSTEM_PROMPT}]
            messages.extend(self.conversations[conv_id])
            
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(
                    OPENROUTER_API_URL,
                    headers={
                        "Authorization": f"Bearer {self.api_key}",
                        "Content-Type": "application/json",
                        "HTTP-Referer": "http://localhost:8000",
                        "X-Title": "Support Triage Agent"
                    },
                    json={
                        "model": self.model,
                        "messages": messages,
                        "temperature": 0.7,
                        "max_tokens": 200
                    }
                )
                
                if resp.status_code != 200:
                    return {"message": "What happened exactly? What were you trying to do?"}
                
                data = resp.json()
                content = data.get("choices", [{}])[0].get("message", {}).get("content", "")
                
                if not content.strip():
                    return {"message": "Can you tell me more about what went wrong?"}
                
                # Clean and parse
                content = content.strip()
                if "```" in content:
                    content = content.replace("```json", "").replace("```", "").strip()
                
                try:
                    parsed = json.loads(content)
                    if parsed.get("message"):
                        return parsed
                except:
                    pass
                
                return {"message": content if len(content) < 500 else "Can you describe the issue?"}
                    
        except Exception as e:
            print(f"LLM error: {e}")
            return {"message": "What exactly happened? What were you trying to do?"}
    
    def get_full_context(self, conv_id: str) -> str:
        if conv_id not in self.conversations:
            return ""
        return " ".join(msg["content"] for msg in self.conversations[conv_id] if msg["role"] == "user")


conversation_manager = ConversationManager()
