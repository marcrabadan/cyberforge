"""REL-01 / D-14: the container image ships no SQLite. The application must run on PostgreSQL
without it, fail early and clearly if no database URL is configured, and keep the training
service fixture working.
"""
import os
import sys
import unittest
from unittest import mock

from cyberforge import service_lab, settings, store


class WithoutSqlite:
    """Make `import sqlite3` fail, as it does in the container image."""
    def __enter__(self):
        self.patch = mock.patch.dict(sys.modules, {"sqlite3": None, "_sqlite3": None})
        self.patch.start()
        return self

    def __exit__(self, *exc):
        self.patch.stop()


class SqliteOptionalTest(unittest.TestCase):
    def test_store_reports_a_clear_error_without_sqlite_and_a_database_url(self):
        env = {k: v for k, v in os.environ.items() if k != "CYBERFORGE_DATABASE_URL"}
        with mock.patch.dict(os.environ, env, clear=True), WithoutSqlite():
            self.assertFalse(store.sqlite_available())
            with self.assertRaises(RuntimeError) as err:
                with store.connection():
                    pass
            self.assertIn("CYBERFORGE_DATABASE_URL", str(err.exception))

    def test_startup_validation_fails_early_without_sqlite_and_a_database_url(self):
        env = {k: v for k, v in os.environ.items() if not k.startswith("CYBERFORGE_")}
        with mock.patch.dict(os.environ, env, clear=True), WithoutSqlite():
            with self.assertRaises(ValueError) as err:
                settings.validate()
            self.assertIn("CYBERFORGE_DATABASE_URL", str(err.exception))

    def test_startup_validation_accepts_postgresql_without_sqlite(self):
        env = {k: v for k, v in os.environ.items() if not k.startswith("CYBERFORGE_")}
        env["CYBERFORGE_DATABASE_URL"] = "postgresql://user@db.invalid:5432/cyberforge"
        with mock.patch.dict(os.environ, env, clear=True), WithoutSqlite():
            settings.validate()

    def test_application_modules_import_without_sqlite(self):
        with WithoutSqlite():
            for name in ("cyberforge.api", "cyberforge.migrate", "cyberforge.service_lab", "cyberforge.store"):
                saved = sys.modules.pop(name, None)
                try:
                    __import__(name)
                finally:
                    if saved is not None:
                        sys.modules[name] = saved

    def test_training_database_fixture_works_without_sqlite(self):
        with WithoutSqlite():
            self.assertTrue(service_lab.check("database"))

    def test_sqlite_is_still_available_for_source_installs(self):
        self.assertTrue(store.sqlite_available())


if __name__ == "__main__":
    unittest.main()
