import base64
import io
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import dotagent


class PortableReview(unittest.TestCase):
    @patch('sys.platform', 'linux')
    @patch('subprocess.run')
    def test_linux_never_launches_swift(self, launch):
        launch.return_value.stdout = b'approved'
        dotagent.review('Allow once?', {'id': 'demo'})
        command = launch.call_args.args[0]
        self.assertEqual(command[0], sys.executable)
        self.assertEqual(Path(command[-2]).name, 'dotreview.py')
        self.assertNotIn('demo', str(command))

    def test_piped_input_cannot_approve(self):
        helper = Path(dotagent.__file__).with_name('dotreview.py')
        self.assertTrue(helper.is_file())
        result = subprocess.run([sys.executable, str(helper), 'review'],
                                input=b'approved\n', capture_output=True,
                                start_new_session=True, timeout=5)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(result.stdout)

    @patch('sys.platform', 'linux')
    def test_inline_pixels_without_desktop(self):
        try:
            from PIL import Image, PngImagePlugin
        except ImportError:
            self.skipTest('optional Pillow missing')
        meta = PngImagePlugin.PngInfo()
        meta.add_text('Comment', 'private metadata')
        data = io.BytesIO()
        Image.new('RGB', (3, 2), 'blue').save(data, 'PNG', pnginfo=meta)
        url = 'data:image/png;base64,' + base64.b64encode(data.getvalue()).decode()
        _, images = dotagent.user([{'type': 'image_url', 'image_url': {'url': url}}],
                                  auto_images=True)
        self.assertNotIn(b'private metadata', images[0])
        with Image.open(io.BytesIO(images[0])) as image:
            self.assertEqual(image.convert('RGB').tobytes()[:3], b'\x00\x00\xff')
