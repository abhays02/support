import pytest
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient

from app.main import app
from app.models import LLMClassification


client = TestClient(app)


class TestHealthEndpoint:
    """Test health check endpoint"""
    
    def test_health_check(self):
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"


class TestTriageEndpoint:
    """Tests for basic request/response shape"""
    
    def test_basic_request_response_shape(self):
        """Test that triage endpoint returns expected response shape"""
        response = client.post("/triage", json={
            "description": "I cannot login after resetting my password"
        })
        
        assert response.status_code == 200
        data = response.json()
        
        # Check all required fields exist
        assert "ticket_id" in data
        assert "summary" in data
        assert "category" in data
        assert "severity" in data
        assert "related_issues" in data
        assert "issue_type" in data
        assert "next_step" in data
        
        # Check enum values are valid
        assert data["category"] in ["Billing", "Login", "Performance", "Bug", "Question", "Feature", "Other"]
        assert data["severity"] in ["Low", "Medium", "High", "Critical"]
        assert data["issue_type"] in ["known_issue", "new_issue"]
        
        # Check related_issues structure
        assert isinstance(data["related_issues"], list)
        for issue in data["related_issues"]:
            assert "id" in issue
            assert "title" in issue
            assert "score" in issue
    
    def test_response_has_ticket_id(self):
        """Test that response includes a generated ticket ID"""
        response = client.post("/triage", json={
            "description": "My order is stuck and showing wrong status"
        })
        
        assert response.status_code == 200
        data = response.json()
        assert "ticket_id" in data
        assert data["ticket_id"].startswith("TKT-")


class TestEdgeCases:
    """Edge case tests: empty description, very long description"""
    
    def test_empty_description_returns_422(self):
        """Empty description should return 422 validation error"""
        response = client.post("/triage", json={"description": ""})
        assert response.status_code == 422  # Pydantic validation error
    
    def test_whitespace_only_description_returns_400(self):
        """Whitespace-only description should return 400 error"""
        response = client.post("/triage", json={"description": "   "})
        assert response.status_code == 400
        assert "description is required" in response.json()["detail"]
    
    def test_missing_description_returns_422(self):
        """Missing description field should return 422 validation error"""
        response = client.post("/triage", json={})
        assert response.status_code == 422
    
    def test_very_long_description(self):
        """Very long descriptions should be handled without error"""
        long_description = "I have a problem with my order. " * 500  # ~16000 chars
        
        response = client.post("/triage", json={
            "description": long_description
        })
        
        assert response.status_code == 200
        data = response.json()
        assert "summary" in data
        assert "category" in data
        assert "severity" in data
        assert "ticket_id" in data


class TestKBSearch:
    """Knowledge base search tests"""
    
    def test_kb_search_returns_results(self):
        from app.kb_search import kb_engine
        
        results = kb_engine.search("checkout 500 error mobile")
        assert len(results) > 0
        
        entry, score = results[0]
        assert entry.id == "KB-001"  # Checkout fails on mobile
        assert score > 0.3
    
    def test_kb_search_login_issues(self):
        from app.kb_search import kb_engine
        
        results = kb_engine.search("cannot login password reset")
        assert len(results) > 0
        
        ids = [entry.id for entry, _ in results]
        assert "KB-002" in ids  # Cannot login after password reset
    
    def test_kb_search_empty_query(self):
        from app.kb_search import kb_engine
        
        results = kb_engine.search("")
        assert len(results) == 0


class TestLLMService:
    """LLM service fallback tests"""
    
    def test_fallback_classification_login(self):
        from app.llm_service import llm_service
        
        result = llm_service._fallback_classification(
            "I can't login to my account after resetting password"
        )
        
        assert result.category == "Login"
    
    def test_fallback_classification_billing(self):
        from app.llm_service import llm_service
        
        result = llm_service._fallback_classification(
            "My invoice shows wrong amount for this month"
        )
        
        assert result.category == "Billing"
    
    def test_severity_adjustment_critical(self):
        from app.llm_service import llm_service
        
        severity = llm_service._adjust_severity(
            "Medium",
            "There is a security vulnerability that could cause data breach"
        )
        
        assert severity == "Critical"
    
    def test_severity_adjustment_high(self):
        from app.llm_service import llm_service
        
        severity = llm_service._adjust_severity(
            "Low",
            "Getting 500 error on the checkout page"
        )
        
        assert severity == "High"