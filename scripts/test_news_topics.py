import unittest
from datetime import datetime, timedelta, timezone

from scripts.update_news_feed import FEEDS, canonical_https, classify_topic, parse_date


class TopicClassifierTests(unittest.TestCase):
    def test_agentic_ai(self):
        self.assertEqual(classify_topic("Measuring human oversight of agent-mediated AI research"), "Agents & Tool Use")

    def test_safety_and_evaluation(self):
        self.assertEqual(classify_topic("Small model edits can remove AI refusal behavior, but a training-based defense persists"), "AI Safety & Evaluation")

    def test_robotics(self):
        self.assertEqual(classify_topic("Learning manipulation policies for embodied robotics"), "Robotics & Embodied AI")

    def test_speech(self):
        self.assertEqual(classify_topic("Automatic Speech Recognition for low-resource languages"), "Speech & Audio")

    def test_multimodal_vision(self):
        self.assertEqual(classify_topic("Image generation with native text rendering"), "Multimodal & Vision")

    def test_nlp(self):
        self.assertEqual(classify_topic("Linguistic features in lexical complexity"), "NLP & Language")

    def test_ml_systems(self):
        self.assertEqual(classify_topic("Efficient inference with low-rank model adaptation"), "ML Systems & Efficiency")

    def test_foundation_models(self):
        self.assertEqual(classify_topic("Introducing GLM 5.4 on Amazon Bedrock"), "LLMs & Foundation Models")

    def test_llm_fine_tuning(self):
        self.assertEqual(classify_topic("Fine-Tune NVIDIA Nemotron 3.5 Decision with PyTorch"), "LLMs & Foundation Models")

    def test_fallback(self):
        self.assertEqual(classify_topic("A new research announcement"), "General AI Research")


class FeedQualityTests(unittest.TestCase):
    def test_tracking_parameters_and_fragment_are_removed(self):
        self.assertEqual(
            canonical_https("https://Example.com/story?utm_source=x&id=7&fbclid=abc#section"),
            "https://example.com/story?id=7",
        )

    def test_non_tracking_query_parameters_are_preserved(self):
        self.assertEqual(
            canonical_https("https://example.com/article?id=7&lang=en"),
            "https://example.com/article?id=7&lang=en",
        )

    def test_http_is_upgraded_only_for_jmlr(self):
        self.assertEqual(canonical_https("http://jmlr.org/paper"), "https://jmlr.org/paper")
        self.assertEqual(canonical_https("http://example.com/paper"), "")

    def test_invalid_or_non_https_urls_are_rejected(self):
        self.assertEqual(canonical_https("javascript:alert(1)"), "")
        self.assertEqual(canonical_https("https:///missing-host"), "")

    def test_iso_and_rfc_dates_are_normalized_to_utc(self):
        self.assertEqual(parse_date("2026-12-18T12:00:00Z"), "2026-12-18T12:00:00+00:00")
        self.assertEqual(parse_date("Fri, 18 Dec 2026 12:00:00 GMT"), "2026-12-18T12:00:00+00:00")

    def test_invalid_and_far_future_dates_are_blank(self):
        self.assertEqual(parse_date("not-a-date"), "")
        future = (datetime.now(timezone.utc) + timedelta(days=10)).isoformat()
        self.assertEqual(parse_date(future), "")

    def test_missing_date_is_blank(self):
        self.assertEqual(parse_date(""), "")


class ExistingFeedIndexTests(unittest.TestCase):
    def test_checked_in_index_has_unique_https_links_and_consistent_counts(self):
        import json
        from pathlib import Path
        payload = json.loads(Path("site/data/news.json").read_text(encoding="utf-8"))
        items = payload["items"]
        urls = [item["url"] for item in items]
        self.assertEqual(payload["item_count"], len(items))
        self.assertEqual(len(urls), len(set(urls)))
        self.assertTrue(all(url.startswith("https://") for url in urls))
        self.assertTrue(all(item.get("topic") for item in items))
        self.assertTrue(all(item.get("title") and item.get("source") for item in items))
        failed_sources = payload.get("failed_sources", [])
        self.assertEqual(payload["source_count"] + len(failed_sources), len(FEEDS))
        feed_names = {feed["name"] for feed in FEEDS}
        self.assertTrue(set(failed_sources).issubset(feed_names))


if __name__ == "__main__":
    unittest.main()
