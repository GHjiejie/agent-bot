from __future__ import annotations

from fastapi.testclient import TestClient


def build_client(tmp_path, monkeypatch) -> TestClient:
    database_url = f"sqlite+aiosqlite:///{tmp_path / 'test.db'}"
    monkeypatch.setenv("DATABASE_URL", database_url)
    monkeypatch.setenv("API_KEY", "test-api-key")

    from agent_backend.core.config import get_settings
    from agent_backend.db.session import reset_session_resources

    get_settings.cache_clear()
    reset_session_resources()

    from agent_backend.main import create_app

    app = create_app()
    return TestClient(app)


def test_backend_flow(tmp_path, monkeypatch):
    with build_client(tmp_path, monkeypatch) as client:
        create_user_response = client.post(
            "/api/users",
            json={
                "user_uid": "user_1001",
                "username": "jiejie",
                "nickname": "Jie",
                "email": "jie@example.com",
            },
        )
        assert create_user_response.status_code == 200

        api_headers = {"X-User-Uid": "user_1001"}
        openai_headers = {"X-API-Key": "test-api-key"}

        session_response = client.post(
            "/api/sessions",
            headers=api_headers,
            json={"user_uid": "user_1001", "title": "需求分析"},
        )
        assert session_response.status_code == 200
        session_uid = session_response.json()["data"]["session_uid"]

        models_response = client.get("/v1/models", headers=openai_headers)
        assert models_response.status_code == 200
        assert any(item["id"] == "agent-langgraph-v1" for item in models_response.json()["data"])

        response_payload = {
            "model": "agent-langgraph-v1",
            "input": [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "input_text",
                            "text": "帮我从产品、技术、测试三个角度分析这个需求",
                        }
                    ],
                }
            ],
            "stream": False,
            "user": "user_1001",
            "metadata": {"session_uid": session_uid},
        }
        response = client.post("/v1/responses", headers=openai_headers, json=response_payload)
        assert response.status_code == 200
        response_data = response.json()
        execution_uid = response_data["metadata"]["execution_uid"]

        messages_response = client.get(
            f"/api/sessions/{session_uid}/messages",
            headers=api_headers,
        )
        assert messages_response.status_code == 200
        assert messages_response.json()["data"]["total"] == 2

        execution_response = client.get(
            f"/api/executions/{execution_uid}",
            headers=api_headers,
        )
        assert execution_response.status_code == 200
        assert execution_response.json()["data"]["execution_status"] == "success"

        subagents_response = client.get(
            f"/api/executions/{execution_uid}/subagents",
            headers=api_headers,
        )
        assert subagents_response.status_code == 200
        assert len(subagents_response.json()["data"]) == 3

        events_response = client.get(
            f"/api/executions/{execution_uid}/events",
            headers=api_headers,
        )
        assert events_response.status_code == 200
        event_types = [item["event_type"] for item in events_response.json()["data"]]
        assert "thought_summary" in event_types
        assert "message_end" in event_types
