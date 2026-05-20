import unittest

import ops_services as ops


class OpsServicesTest(unittest.TestCase):
    def setUp(self):
        self.state = ops.default_state()

    def test_ingest_generates_clips_and_platform_variants(self):
        asset = ops.create_content_asset(self.state, {"title": "Founder Podcast", "clip_count": 12}, mock_clips=True)
        clips = [clip for clip in self.state["clips"] if clip["asset_id"] == asset["id"]]
        variants = [variant for variant in self.state["platform_variants"] if variant["clip_id"] in {clip["id"] for clip in clips}]
        self.assertEqual(len(clips), 12)
        self.assertEqual(len(variants), 12 * len(ops.PLATFORMS))
        self.assertTrue(all(variant["caption"] for variant in variants))

    def test_clip_approval_updates_status(self):
        asset = ops.create_content_asset(self.state, {"title": "Clip Approval", "clip_count": 1}, mock_clips=True)
        clip = next(clip for clip in self.state["clips"] if clip["asset_id"] == asset["id"])
        updated = ops.update_clip(self.state, clip["id"], {"approval_status": "approved", "title": "New title"})
        self.assertEqual(updated["approval_status"], "approved")
        self.assertEqual(updated["status"], "approved")
        self.assertEqual(updated["title"], "New title")

    def test_bulk_schedule_prevents_duplicate_variants(self):
        asset = ops.create_content_asset(self.state, {"title": "Schedule Test", "clip_count": 2}, mock_clips=True)
        clip_ids = [clip["id"] for clip in self.state["clips"] if clip["asset_id"] == asset["id"]]
        variant_ids = [variant["id"] for variant in self.state["platform_variants"] if variant["clip_id"] in clip_ids]
        first = ops.schedule_posts(self.state, variant_ids, "2026-05-17T00:00:00+00:00", days=2)
        second = ops.schedule_posts(self.state, variant_ids, "2026-05-17T00:00:00+00:00", days=2)
        self.assertEqual(len(first["created"]), len(variant_ids))
        self.assertEqual(len(second["created"]), 0)
        self.assertTrue(second["warnings"])

    def test_mock_publish_and_retry_failed_post(self):
        asset = ops.create_content_asset(self.state, {"title": "Publish Test", "clip_count": 1}, mock_clips=True)
        clip = next(clip for clip in self.state["clips"] if clip["asset_id"] == asset["id"])
        variant_id = next(variant["id"] for variant in self.state["platform_variants"] if variant["clip_id"] == clip["id"])
        scheduled = ops.schedule_posts(self.state, [variant_id], "2026-05-17T00:00:00+00:00", days=1)["created"][0]
        failed_job = ops.publish_post(self.state, scheduled["id"], force_fail=True)
        self.assertEqual(failed_job["status"], "failed")
        retry_job = ops.retry_failed_post(self.state, scheduled["id"])
        self.assertEqual(retry_job["status"], "published")
        self.assertEqual(ops.find_one(self.state["scheduled_posts"], scheduled["id"])["status"], "published")

    def test_weekly_report_contains_core_counts(self):
        ops.create_content_asset(self.state, {"title": "Report Test", "clip_count": 3}, mock_clips=True)
        report = ops.weekly_report(self.state)
        self.assertEqual(report["clips_generated"], 3)
        self.assertIn("Weekly Content Operations Report", report["copy_text"])
        self.assertIn("Recommendations", report["copy_text"])


if __name__ == "__main__":
    unittest.main()
