import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from app import db

class IdempotencyPersistenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.data_patch = patch.object(db, 'DATA_DIR', root)
        self.path_patch = patch.object(db, 'DB_PATH', root / 'test.sqlite3')
        self.data_patch.start(); self.path_patch.start(); db.init_db()
    def tearDown(self):
        self.path_patch.stop(); self.data_patch.stop(); self.temp.cleanup()
    def test_key_and_hash_persist(self):
        db.create_task('task-1','workspace_research','Summarize these notes','offline-demo','request-0001','hash-a')
        found = db.get_task_by_idempotency('request-0001')
        self.assertEqual(found['id'], 'task-1'); self.assertEqual(found['request_hash'], 'hash-a')
    def test_unique_key_prevents_duplicate_rows(self):
        db.create_task('task-1','workspace_research','Summarize these notes','offline-demo','request-0001','hash-a')
        with self.assertRaises(Exception):
            db.create_task('task-2','workspace_research','Summarize these notes','offline-demo','request-0001','hash-a')
        self.assertEqual(db.get_task_by_idempotency('request-0001')['id'], 'task-1')
    def test_schema_migration_is_repeatable(self):
        db.init_db(); db.init_db()
        self.assertIsNone(db.get_task_by_idempotency('missing'))

if __name__ == '__main__':
    unittest.main()
