import unittest

from docfoundry.pipeline import DocPipeline, StageCache


class CacheTests(unittest.TestCase):
    def test_shared_cache_respects_chunk_size(self):
        cache = StageCache()
        self.addCleanup(cache.close)
        text = "one two three four"
        large = DocPipeline(cache, max_tokens=4).process("doc", text)
        small = DocPipeline(cache, max_tokens=2)
        parts = small.process("doc", text)
        self.assertEqual([part.text for part in parts], ["one two", "three four"])
        self.assertNotEqual(large[0].chunk_id, parts[0].chunk_id)
        self.assertTrue(all(c.cache_hit for c in small.process("doc", text)))

    def test_invalid_size_fails_before_processing(self):
        with self.assertRaises(ValueError):
            DocPipeline(max_tokens=0)

