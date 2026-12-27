from pathlib import Path
from queue import SimpleQueue
from tempfile import TemporaryDirectory
from types import MethodType, SimpleNamespace
import threading
import unittest
from unittest.mock import Mock, patch

from app import App
from engine import convert, presets
from i18n import get_language, set_language, tr
from preview_window import PreviewWindow


class TargetTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(set_language, get_language())
        set_language("tr")
        self.preset = presets.Preset("resize", "PNG", "png", group="Scale to 25%", scale=25, builtin=True)
        self.other = presets.Preset("other", "PNG", "png", group="Scale to 25%",
                                    scale=75, action="archive", builtin=True)
        info = dict(category="image", format="png", engine_ok=True,
                    targets=[{"key": "webp", "label": "WEBP", "ext": "webp"}])
        self.ui = SimpleNamespace(
            files=[{"path": "test.png", "info": info}], preview_path="test.png",
            primary_cat=None, target_map={}, presets=[self.preset, self.other],
            target=Mock(), src_icon=Mock(), src_lbl=Mock(), _target_changed=Mock(),
        )
        self.ui.target.get.return_value = "—"
        self.ui.target.set.side_effect = lambda label: setattr(self.ui.target.get, "return_value", label)
        with patch("app.icon"):
            App._update_targets(self.ui)
        self.ui.target.set(next(label for label, route in self.ui.target_map.items()
                                if route.get("preset") == self.other))

    def test_language_change_keeps_the_selected_preset(self):
        set_language("en")
        with patch("app.icon"):
            App._update_targets(self.ui)
        selected = self.ui.target.get()
        self.assertIn("Scale to 25%", selected)
        self.assertEqual(self.ui.target_map[selected]["preset"].id, "other")

    def test_save_mode_describes_the_actual_source_action(self):
        ui = self.ui
        ui.busy, ui._pending_files, ui.preview_details = False, set(), None
        ui.route_detail, ui.convert_btn, ui.save_mode = Mock(), Mock(), Mock()
        ui._source_action = MethodType(App._source_action, ui)
        ui._jobs_for = MethodType(App._jobs_for, ui)
        ui.save_mode.cget.return_value = [tr("Create a copy"), tr("Replace original")]
        ui.save_mode.get.return_value = tr("Create a copy")
        App._update_route_detail(ui)
        ui.save_mode.set.assert_called_once_with(tr("Use preset"))
        self.assertIn(tr("Source action: archive"), ui.route_detail.configure.call_args.kwargs["text"])
        ui.save_mode.get.return_value = tr("Replace original")
        App._update_route_detail(ui)
        self.assertIn(tr("Source action: recycle"), ui.route_detail.configure.call_args.kwargs["text"])

    def test_preset_reordering_cannot_select_a_different_action_with_the_same_title(self):
        self.ui.presets.reverse()
        with patch("app.icon"):
            App._update_targets(self.ui)
        self.assertEqual(self.ui.target_map[self.ui.target.get()]["preset"].id, "other")


class ImagePreviewTests(unittest.TestCase):
    def test_expanded_svg_uses_the_same_reader_as_the_thumbnail(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "çizim.svg"
            path.write_text(
                '<svg xmlns="http://www.w3.org/2000/svg" width="64" height="32">'
                '<rect width="64" height="32" fill="red"/></svg>',
                encoding="utf-8",
            )
            view = SimpleNamespace(
                path=str(path), info=convert.analyze(str(path)),
                stop_video=threading.Event(), loaded=SimpleQueue(),
            )
            PreviewWindow._load(view)
            kind, image = view.loaded.get_nowait()
            self.assertEqual(kind, "image")
            with image:
                self.assertEqual(image.size, (64, 32))
                self.assertEqual(image.convert("RGB").getpixel((0, 0)), (255, 0, 0))


if __name__ == "__main__":
    unittest.main()
