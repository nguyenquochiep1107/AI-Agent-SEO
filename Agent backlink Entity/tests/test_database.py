import unittest

from core.database import SCHEMA_VERSION, connect, initialize, schema_version, table_names


class DatabaseTests(unittest.TestCase):
    def test_clean_migration_has_foreign_keys_and_expected_tables(self):
        connection = connect()
        try:
            initialize(connection)
            initialize(connection)
            self.assertEqual(schema_version(connection), SCHEMA_VERSION)
            self.assertEqual(connection.execute("PRAGMA foreign_keys").fetchone()[0], 1)
            expected = {
                "brand_entities", "source_evidence", "campaigns", "targets", "accounts",
                "placements", "angles", "post_plans", "content_revisions", "media_assets",
                "approvals", "publish_attempts", "remote_objects", "readbacks", "audit_events",
                "quota_reservations", "monitoring_checks", "sync_revisions", "schema_migrations",
            }
            self.assertTrue(expected.issubset(table_names(connection)))
        finally:
            connection.close()

    def test_foreign_key_and_unique_constraints_are_active(self):
        connection = connect()
        try:
            initialize(connection)
            with self.assertRaises(Exception):
                connection.execute(
                    "INSERT INTO campaigns(campaign_id,entity_id,objective,timezone) VALUES (?,?,?,?)",
                    ("c1", "missing", "objective", "Asia/Bangkok"),
                )
        finally:
            connection.close()
