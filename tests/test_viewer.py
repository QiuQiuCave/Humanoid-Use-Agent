import json
import tempfile
import unittest
from pathlib import Path

from hua.viewer import render

ROOT = Path(__file__).resolve().parents[1] / "examples" / "S6-D-T6"


class ViewerTest(unittest.TestCase):
    def test_json_only_viewer(self):
        page = render(ROOT)
        content = page.split('id="records">', 1)[1].split("</script>", 1)[0]
        bundle = json.loads(content)
        self.assertEqual(bundle["images"], {})
        self.assertEqual(bundle["videos"], {})
        self.assertEqual(set(bundle["traces"]), {"g1", "r2v2"})
        for item in bundle["traces"].values():
            self.assertIn(item["task"], item["turns"][0]["prompt"])

    def test_untrusted_text_does_not_close_script(self):
        with tempfile.TemporaryDirectory() as dest:
            for p in ROOT.glob("*.json"):
                d = json.loads(p.read_bytes())
                d["annotation"] = "</script><script>throw 42</script>"
                (Path(dest) / p.name).write_text(json.dumps(d), encoding="utf-8")
            self.assertNotIn("</script><script>throw", render(Path(dest)))

    def test_missing_media_is_not_silently_ignored(self):
        with tempfile.TemporaryDirectory() as dest, self.assertRaises(FileNotFoundError):
            render(ROOT, Path(dest))
