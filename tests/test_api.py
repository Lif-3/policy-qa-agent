import asyncio

from fastapi.testclient import TestClient

from qa import main

client = TestClient(main.app)


def test_ask_returns_cited_answer():
    r = client.post("/ask", json={"question": "How many sick days do I get?"})
    body = r.json()
    assert r.status_code == 200 and body["answerable"] and body["citations"][0]["id"] == "leave#sick-leave"


def test_ask_declines_what_the_policies_do_not_cover():
    body = client.post("/ask", json={"question": "What is the dress code?"}).json()
    assert not body["answerable"] and body["escalate_to"]


def test_search_health_and_page():
    assert client.get("/search", params={"q": "hotel"}).json()[0]["id"] == "expenses#hotels"
    assert client.get("/health").json()["sections"] == 27
    assert client.get("/").status_code == 200
    assert client.post("/ask", json={"question": ""}).status_code == 422


def test_mcp_server_lists_both_tools():
    from qa.mcp_server import server

    names = {t.name for t in asyncio.run(server.list_tools())}
    assert names == {"search_policies", "ask_policy"}
