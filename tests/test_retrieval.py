import unittest
from documind.retrieval import chunk_pages, DocumentIndex, evidence_answer

class RetrievalTests(unittest.TestCase):
    def test_page_identity_is_preserved(self):
        chunks = chunk_pages(["one two three four five", "", "six seven"], size=3, overlap=1)
        self.assertEqual([c.page for c in chunks], [1, 1, 3])
        self.assertEqual(chunks[1].text, "three four five")

    def test_search_prioritizes_relevant_page(self):
        index = DocumentIndex(["The team uses Python.", "The budget is 84,000 euros."])
        hits = index.search("What is the budget?")
        self.assertEqual(hits[0][0].page, 2)
        self.assertIn("84,000 euros", evidence_answer("What is the budget?", hits))
        self.assertIn("[p. 2]", evidence_answer("What is the budget?", hits))

    def test_unknown_term_does_not_invent_answer(self):
        hits = DocumentIndex(["Solar panels produce electricity."]).search("penguins?")
        self.assertEqual(hits, [])
        self.assertIn("No matching evidence", evidence_answer("penguins", hits))

    def test_german_question(self):
        index = DocumentIndex(["Das Budget beträgt 100 Euro."])
        self.assertEqual(index.search("Wie hoch ist das Budget?")[0][0].page, 1)
