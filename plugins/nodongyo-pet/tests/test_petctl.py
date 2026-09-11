import importlib.util
import json
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).parents[1] / "scripts" / "petctl.py"
SPEC = importlib.util.spec_from_file_location("petctl", SCRIPT)
petctl = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(petctl)


class PetCtlTests(unittest.TestCase):
    def make_image(self, path: Path) -> None:
        # petctl validates paths and extensions; image decoding belongs to AppKit.
        path.write_bytes(b"not-a-real-png")

    def test_package_install_and_state(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            image = root / "reference.png"
            package = root / "package"
            home = root / "home"
            self.make_image(image)
            made = petctl.create_package("my-pet", "내 펫", package, [f"idle={image}", f"done={image}"])
            self.assertEqual(made["states"], ["done", "idle"])
            manifest = petctl.validate_manifest(package)
            self.assertEqual(set(manifest["states"]), set(petctl.STATES))
            petctl.install_package(package, home)
            self.assertEqual(petctl.list_pets(home)[0]["id"], "my-pet")
            state = petctl.update_state(home, pet_id="my-pet", state="working", message="일하는 중")
            self.assertEqual(state["state"], "working")
            self.assertEqual(json.loads((home / "state.json").read_text())["pet_id"], "my-pet")

    def test_manifest_rejects_parent_escape(self):
        with tempfile.TemporaryDirectory() as temporary:
            package = Path(temporary) / "package"
            package.mkdir()
            (package / "manifest.json").write_text(json.dumps({
                "id": "bad-pet",
                "name": "Bad",
                "version": 1,
                "states": {"idle": "../outside.png"},
            }))
            with self.assertRaises(petctl.PetCtlError):
                petctl.validate_manifest(package)

    def test_hook_mapping(self):
        self.assertEqual(petctl.event_to_update({"hook_event_name": "UserPromptSubmit"})["state"], "working")
        self.assertEqual(petctl.event_to_update({"hook_event_name": "PermissionRequest"})["state"], "question")
        self.assertEqual(petctl.event_to_update({"hook_event_name": "Stop"})["state"], "done")
        self.assertEqual(petctl.event_to_update({"hook_event_name": "PostToolUse", "is_error": True})["state"], "error")
        self.assertIsNone(petctl.event_to_update({"hook_event_name": "PostToolUse", "is_error": False}))


if __name__ == "__main__":
    unittest.main()
