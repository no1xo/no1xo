import unittest

from scripts.update_news_feed import classify_topic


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


if __name__ == "__main__":
    unittest.main()
