import os
import tempfile
import unittest

from app import create_app


class TaskManagerTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp_dir.name, "test_tasks.db")
        self.app = create_app({"TESTING": True, "DATABASE": self.db_path})
        self.client = self.app.test_client()

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_empty_home_page(self) -> None:
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Task Manager", response.data)
        self.assertIn(b"No tasks yet. Add one above to get started.", response.data)

    def test_add_and_display_task(self) -> None:
        response = self.client.post("/add", data={"title": "Buy groceries"}, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Buy groceries", response.data)
        self.assertIn(b"1 remaining", response.data)

    def test_reject_blank_or_overlong_task(self) -> None:
        blank_resp = self.client.post("/add", data={"title": "   "}, follow_redirects=True)
        self.assertIn(b"Please enter a task before adding.", blank_resp.data)

        long_resp = self.client.post("/add", data={"title": "x" * 201}, follow_redirects=True)
        self.assertIn(b"Task title must be 200 characters or fewer.", long_resp.data)

    def test_toggle_filter_and_clear_completed(self) -> None:
        self.client.post("/add", data={"title": "Task A"})
        self.client.post("/add", data={"title": "Task B"})

        # Task A has id=1, Task B has id=2
        self.client.post("/toggle/1", data={"filter": "all"})

        active_page = self.client.get("/?filter=active")
        self.assertIn(b"Task B", active_page.data)
        self.assertNotIn(b"Task A", active_page.data)

        completed_page = self.client.get("/?filter=completed")
        self.assertIn(b"Task A", completed_page.data)
        self.assertNotIn(b"Task B", completed_page.data)

        invalid_filter_page = self.client.get("/?filter=unknown")
        self.assertIn(b"Task A", invalid_filter_page.data)
        self.assertIn(b"Task B", invalid_filter_page.data)

        clear_resp = self.client.post("/clear-completed", data={"filter": "all"}, follow_redirects=True)
        self.assertNotIn(b"Task A", clear_resp.data)
        self.assertIn(b"Task B", clear_resp.data)

    def test_delete_task(self) -> None:
        self.client.post("/add", data={"title": "Temporary task"})
        delete_resp = self.client.post("/delete/1", data={"filter": "all"}, follow_redirects=True)
        self.assertEqual(delete_resp.status_code, 200)
        self.assertNotIn(b"Temporary task", delete_resp.data)
        self.assertIn(b"No tasks yet.", delete_resp.data)


if __name__ == "__main__":
    unittest.main()
