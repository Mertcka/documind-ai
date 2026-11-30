import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from pypdf import PdfWriter
from pypdf.generic import DictionaryObject, NameObject, DecodedStreamObject
from io import BytesIO
from documind.main import app, documents
from documind.engine import synthesize
from documind.retrieval import DocumentIndex

def pdf_bytes():
    writer = PdfWriter()
    for line in ["Solar energy powers the building.", "The budget is 84000 euros."]:
        page = writer.add_blank_page(width=612, height=792)
        font = DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"), NameObject("/BaseFont"): NameObject("/Helvetica")})
        page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})})
        stream = DecodedStreamObject()
        stream.set_data(f"BT /F1 12 Tf 72 720 Td ({line}) Tj ET".encode())
        page[NameObject("/Contents")] = writer._add_object(stream)
    buffer = BytesIO()
    writer.write(buffer)
    return buffer.getvalue()

class APITests(unittest.TestCase):
    def setUp(self):
        documents.clear()
        self.client = TestClient(app)

    def test_health_and_home(self):
        self.assertEqual(self.client.get("/api/status").status_code, 200)
        self.assertIn("DocuMind AI", self.client.get("/").text)

    def test_upload_ask_remove(self):
        upload = self.client.post("/api/documents?filename=example.pdf", content=pdf_bytes())
        self.assertEqual(upload.status_code, 200, upload.text)
        doc = upload.json()
        self.assertEqual(doc["pages"], 2)
        payload = {"document_id": doc["id"], "question": "What is the budget?"}
        answer = self.client.post("/api/ask", json=payload).json()
        self.assertIn("84000 euros", answer["answer"])
        self.assertEqual(answer["sources"][0]["page"], 2)
        self.assertEqual(self.client.delete("/api/documents/" + doc["id"]).status_code, 204)
        self.assertEqual(self.client.post("/api/ask", json=payload).status_code, 404)

    def test_invalid_pdf(self):
        self.assertEqual(self.client.post("/api/documents", content=b"not a pdf").status_code, 422)

    def test_demo(self):
        doc = self.client.post("/api/demo").json()
        answer = self.client.post("/api/ask", json={"document_id":doc["id"], "question":"What is the project budget?"}).json()
        self.assertIn("84,000", answer["answer"])
        self.assertEqual(answer["sources"][0]["page"], 2)

    def test_local_ai_unavailable_falls_back(self):
        hits = DocumentIndex(["The budget is 100 euros."]).search("budget")
        with patch.dict("os.environ", {"DOCUMIND_MODEL": "test"}), patch("documind.engine.urlopen", side_effect=OSError("offline")):
            answer, mode = synthesize("budget", hits, "local-ai")
        self.assertEqual(mode, "evidence-fallback")
        self.assertIn("100 euros", answer)
