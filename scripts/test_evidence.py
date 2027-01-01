import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from evidence import AERIALS, aerial_key, digest, pack, unpack


def feed(name="Example", extra=None):
    row = dict(id=7, name=name, status="OPEN", stallCount=4, gps=dict(latitude=45.0, longitude=8.0))
    return json.dumps([row] + ([extra] if extra else [])).encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


class Evidence(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.old = feed()
        self.slug = sha(b"way/1")
        self.write("one", f"reviews/{self.slug}.json", dict(id="way/1", fingerprint="a", note="Checked"))
        self.write("one", "inventory/7.json", dict(id=7, name="Example", feedSha256=sha(self.old),
                                                   note="Checked", links=[]))
        self.write("one", f"{AERIALS}/reviews/7.json",
                   dict(id=7, note="Predates opening", fingerprint=aerial_key(sha(self.old), 7, "f" * 64)))
        self.index("one", self.old)

    def write(self, batch, name, data):
        path = self.root / batch / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data))

    def index(self, batch, raw, image="f" * 64):
        self.write(batch, f"{AERIALS}/index.json",
                   dict(feedSha256=sha(raw), sites=[dict(id=7, image=dict(sha256=image))]))

    def read(self, name):
        return json.loads((self.root / "two" / name).read_bytes())

    def test_unrelated_feed_changes_rebind_inventory_evidence(self):
        bundle, stale = pack(self.root / "one", self.old)
        self.assertEqual((len(bundle["files"]), stale), (3, []))
        new = feed(extra=dict(id=8, name="Other"))
        self.index("two", new)
        for _ in range(2):  # Importing again is harmless.
            written, skipped = unpack(bundle, self.root / "two", new)
            self.assertEqual((len(written), skipped), (3, []))
        self.assertEqual(self.read("inventory/7.json")["feedSha256"], sha(new))
        self.assertEqual(self.read(f"{AERIALS}/reviews/7.json")["fingerprint"],
                         aerial_key(sha(new), 7, "f" * 64))
        self.assertEqual(self.read(f"reviews/{self.slug}.json")["fingerprint"], "a")

    def test_changed_station_or_image_needs_another_review(self):
        bundle, _ = pack(self.root / "one", self.old)
        for raw, image, kept in ((feed("Moved"), "f" * 64, 1), (self.old, "e" * 64, 2)):
            self.index("two", raw, image)
            written, skipped = unpack(bundle, self.root / "two", raw)
            self.assertEqual((len(written), len(skipped)), (kept, 3 - kept))
        self.assertEqual(len(pack(self.root / "one", feed("Moved"))[1]), 2)

    def test_damaged_conflicting_and_unsafe_bundles_write_nothing(self):
        bundle, _ = pack(self.root / "one", self.old)
        bad = copy.deepcopy(bundle)
        bad["files"][0]["data"]["note"] = "Altered"
        with self.assertRaisesRegex(ValueError, "damaged"):
            unpack(bad, self.root / "two", self.old)
        for name in ("../escape.json", "reviews/short.json", f"reviews/{'0' * 64}.json", "inventory/8.json"):
            bad = copy.deepcopy(bundle)
            bad["files"][-1]["name"] = name
            if name.startswith("reviews/0"):
                bad["files"][-1]["data"]["id"] = "way/1"
            bad["sha256"] = digest(bad["files"])
            with self.assertRaises(ValueError):
                unpack(bad, self.root / "two", self.old)
        self.assertFalse((self.root / "two").exists())
        self.write("two", "inventory/7.json", dict(id=7, note="Different"))
        with self.assertRaisesRegex(ValueError, "conflicting"):
            unpack(bundle, self.root / "two", self.old)
        self.assertFalse((self.root / "two/reviews").exists())


if __name__ == "__main__":
    unittest.main()
