import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, AsyncMock, MagicMock
from fastapi.testclient import TestClient

tmp = tempfile.TemporaryDirectory()
os.environ.update(PRIVATEMIND_CLOUD_ORIGIN="https://test.example.com",
                  PRIVATEMIND_CLOUD_KEY="ab"*32,
                  PRIVATEMIND_CLOUD_DB=str(Path(tmp.name)/"test.sqlite3"))
import app

ORIGIN = {"Origin": app.APP_ORIGIN}
class CloudTests(unittest.TestCase):
    def setUp(self):
        app.limits.clear()
        with app.closing(app.db()) as c:
            c.execute("DELETE FROM users")
            c.commit()
        self.a = TestClient(app.app,base_url=app.APP_ORIGIN)
        self.b = TestClient(app.app,base_url=app.APP_ORIGIN)
    def register(self, client, email):
        result=client.post("/api/register",headers=ORIGIN,json={"email":email,"password":"Temporary-Password-123"})
        self.assertEqual(result.status_code,200,result.text)
        self.assertIn("HttpOnly",result.headers["set-cookie"])
        self.assertIn("Secure",result.headers["set-cookie"])
    def test_isolation_encryption_and_revision(self):
        self.register(self.a,"a@example.com")
        self.register(self.b,"b@example.com")
        data=self.a.get("/api/workspace").json()
        data["state"]["memories"]=[{"id":"x","text":"DEMO_PRIVATE_VALUE"}]
        self.assertEqual(self.a.put("/api/workspace",headers=ORIGIN,json=data).status_code,200)
        self.assertEqual(self.a.put("/api/workspace",headers=ORIGIN,json=data).status_code,409)
        self.assertEqual(self.b.get("/api/workspace").json()["state"]["memories"],[])
        self.assertNotIn(b"DEMO_PRIVATE_VALUE",app.DB.read_bytes())
        self.assertEqual(self.a.get("/api/workspace").json()["state"]["memories"][0]["text"],"DEMO_PRIVATE_VALUE")
    def test_login_logout(self):
        self.register(self.a,"a@example.com")
        self.assertEqual(self.a.post("/api/logout",headers=ORIGIN,json={}).status_code,200)
        self.assertEqual(self.a.get("/api/workspace").status_code,401)
        self.assertEqual(self.a.post("/api/login",headers=ORIGIN,json={"email":"a@example.com","password":"Wrong-Password-123"}).status_code,401)
        self.assertEqual(self.a.post("/api/login",headers=ORIGIN,json={"email":"a@example.com","password":"Temporary-Password-123"}).status_code,200)
    def test_origin_and_validation(self):
        self.assertEqual(self.a.post("/api/register",json={}).status_code,403)
        r=self.a.post("/api/register",headers=ORIGIN,json={"email":"a@example.com","password":{"private":"DEMO_PRIVATE_VALUE"}})
        self.assertEqual(r.status_code,422)
        self.assertNotIn("DEMO_PRIVATE_VALUE",r.text)
        self.assertEqual(r.headers["cache-control"],"no-store")
    def test_chat_requires_auth(self):
        self.assertEqual(self.a.post("/api/chat",headers=ORIGIN,json={"messages":[{"role":"user","content":"hello"}]}).status_code,401)
    def test_hosted_chat_mock(self):
        self.register(self.a,"a@example.com")
        response=MagicMock()
        response.json.return_value={"message":{"content":"Hello from mock"}}
        client=MagicMock()
        client.__aenter__=AsyncMock(return_value=client)
        client.__aexit__=AsyncMock(return_value=None)
        client.post=AsyncMock(return_value=response)
        with patch.object(app.httpx,"AsyncClient",return_value=client):
            result=self.a.post("/api/chat",headers=ORIGIN,json={"messages":[{"role":"user","content":"hello"}]})
        self.assertEqual(result.status_code,200,result.text)
        self.assertEqual(result.json()["answer"],"Hello from mock")
if __name__ == "__main__":
    unittest.main()
