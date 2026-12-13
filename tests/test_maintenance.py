import json
import os
import tempfile
import unittest

from museum.maintenance import audit_runtime


class MaintenanceAuditTests(unittest.TestCase):
    def test_healthy_save_backup_and_artwork_are_reported_without_mutation(self):
        with tempfile.TemporaryDirectory() as root:
            save = os.path.join(root, "save.json")
            backup = save + ".bak"
            assets = os.path.join(root, "assets")
            os.makedirs(assets)
            with open(save, "w", encoding="utf-8") as handle:
                json.dump({"123": {"coins": 10}, "_meta": {"version": 1}}, handle)
            with open(backup, "w", encoding="utf-8") as handle:
                json.dump({"123": {"coins": 10}}, handle)
            artwork = os.path.join(assets, "item.webp")
            from PIL import Image
            Image.new("RGB", (8, 8), "navy").save(artwork, format="WEBP")

            before = (os.path.getmtime(save), os.path.getmtime(backup), os.path.getsize(artwork))
            result = audit_runtime(save, backup, asset_roots=(assets,))
            after = (os.path.getmtime(save), os.path.getmtime(backup), os.path.getsize(artwork))

            self.assertEqual(result["severity"], "ok")
            self.assertEqual(result["save_records"], 1)
            self.assertEqual(result["backup_records"], 1)
            self.assertEqual(result["bytes_per_player"], result["save_bytes"])
            self.assertEqual(
                result["estimated_total_players"],
                1 + result["disk_free_bytes"] // (result["bytes_per_player"] * 2),
            )
            self.assertEqual(result["artwork_files"], 1)
            self.assertEqual(result["empty_artwork"], 0)
            self.assertEqual(before, after)

    def test_missing_primary_save_is_critical(self):
        with tempfile.TemporaryDirectory() as root:
            result = audit_runtime(os.path.join(root, "missing.json"), asset_roots=())
            self.assertEqual(result["severity"], "critical")
            self.assertIn("Primary save: Missing", result["issues"])

    def test_corrupt_backup_is_warning_and_does_not_modify_primary(self):
        with tempfile.TemporaryDirectory() as root:
            save = os.path.join(root, "save.json")
            backup = save + ".bak"
            with open(save, "w", encoding="utf-8") as handle:
                json.dump({"123": {"coins": 10}}, handle)
            with open(backup, "w", encoding="utf-8") as handle:
                handle.write("{broken")
            before = open(save, "rb").read()
            result = audit_runtime(save, backup, asset_roots=())
            after = open(save, "rb").read()
            self.assertEqual(result["severity"], "warning")
            self.assertIn("Local backup: Unreadable or invalid JSON", result["issues"])
            self.assertEqual(before, after)

    def test_nonempty_but_corrupt_artwork_is_flagged(self):
        with tempfile.TemporaryDirectory() as root:
            save = os.path.join(root, "save.json")
            with open(save, "w", encoding="utf-8") as handle:
                json.dump({}, handle)
            assets = os.path.join(root, "assets")
            os.makedirs(assets)
            with open(os.path.join(assets, "broken.webp"), "wb") as handle:
                handle.write(b"not-an-image-but-not-empty")
            result = audit_runtime(save, asset_roots=(assets,))
            self.assertEqual(result["severity"], "critical")
            self.assertEqual(result["empty_artwork"], 1)

    def test_empty_artwork_is_flagged(self):
        with tempfile.TemporaryDirectory() as root:
            save = os.path.join(root, "save.json")
            with open(save, "w", encoding="utf-8") as handle:
                json.dump({}, handle)
            assets = os.path.join(root, "assets")
            os.makedirs(assets)
            open(os.path.join(assets, "broken.png"), "wb").close()
            result = audit_runtime(save, asset_roots=(assets,))
            self.assertEqual(result["severity"], "critical")
            self.assertEqual(result["empty_artwork"], 1)

    def test_remote_backup_conflict_is_critical_and_push_pause_is_warning(self):
        with tempfile.TemporaryDirectory() as root:
            save = os.path.join(root, "save.json")
            with open(save, "w", encoding="utf-8") as handle:
                json.dump({}, handle)
            warning = audit_runtime(save, asset_roots=(), remote_push_blocked=True)
            critical = audit_runtime(save, asset_roots=(), remote_conflict=True)
            self.assertEqual(warning["severity"], "warning")
            self.assertEqual(critical["severity"], "critical")


if __name__ == "__main__":
    unittest.main()