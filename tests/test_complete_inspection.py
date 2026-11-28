"""Migration and orchestration contracts for complete inspection."""
from contextlib import closing
from shutil import rmtree
from uuid import uuid4
import sqlite3
import unittest
from unittest.mock import patch

from backend.config import PROJECT
from backend.database import Base, Database, User, copy_database
from backend.security import add_user
from sqlalchemy import select


class MigrationTests(unittest.TestCase):
    def test_populated_v1_backup_rollback_restore_and_idempotence(self):
        directory = PROJECT / "runtime" / ("migration-test-" + uuid4().hex)
        directory.mkdir()
        self.addCleanup(rmtree, directory)
        path = directory / "source.sqlite3"
        database = Database(path)
        self.addCleanup(database.engine.dispose)
        with database.engine.begin() as connection:
            Base.metadata.create_all(connection)
            connection.exec_driver_sql("PRAGMA user_version=1")
        with database.transaction() as session:
            user = add_user(session, "migration-operator", "migration-local-pass", "OPERATOR")
            identifier = user.id
        with patch.object(Database, "apply_inspection_indexes", side_effect=RuntimeError("rollback probe")):
            with self.assertRaisesRegex(RuntimeError, "rollback probe"):
                database.initialize()
        with closing(sqlite3.connect(path)) as conn:
            self.assertIsNone(conn.execute("SELECT 1 FROM sqlite_master WHERE name='schema_extensions'").fetchone())
        first = next(directory.glob("*.pre-phase10-*.sqlite3"))
        restored = directory / "restored.sqlite3"
        copy_database(first, restored)
        for candidate in (database, Database(restored)):
            try:
                with candidate.sessions() as session:
                    self.assertEqual(session.scalar(select(User.id)), identifier)
            finally:
                if candidate is not database:
                    candidate.engine.dispose()
        database.initialize()
        database.initialize()
        self.assertEqual(len(list(directory.glob("*.pre-phase10-*.sqlite3"))), 2)
        with closing(sqlite3.connect(path)) as conn:
            self.assertEqual(conn.execute("SELECT version FROM schema_extensions").fetchone(), (2,))
            self.assertEqual(conn.execute("PRAGMA integrity_check").fetchone(), ("ok",))
