"""Phase 12 defensive and lossless optimisation regressions."""
import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from PIL import Image

from backend.production import Worker
from backend.services import store_visuals


class ProductionWakeTests(unittest.IsolatedAsyncioTestCase):
    async def test_idle_worker_sleeps_and_control_wakes_it(self):
        worker=Worker(SimpleNamespace(state=SimpleNamespace(slots=asyncio.Semaphore(1))))
        with patch.object(worker,"claim",return_value=None) as claim:
            task=asyncio.create_task(worker.run())
            try:
                await asyncio.sleep(.45)
                self.assertEqual(claim.call_count,1)
                worker.notify()
                await asyncio.sleep(.30)
                self.assertEqual(claim.call_count,2)
            finally:
                worker.done.set()
                worker.wake.set()
                await task


class EncodingTests(unittest.TestCase):
    def test_saved_png_keeps_dimensions_and_exact_rgb_pixels(self):
        with TemporaryDirectory() as temp:
            root=Path(temp)
            rgb=Image.new("RGB",(33,21),(33,64,137))
            rgb.putpixel((9,10),(12,234,55))
            app=SimpleNamespace(artifacts=root)
            created=[]
            links=store_visuals(app,"fixture",{"heatmap":rgb},created)
            self.assertTrue(links["heatmap"].endswith("/heatmap"))
            with Image.open(created[0]) as readback:
                self.assertEqual((readback.mode,readback.size,readback.tobytes()),(rgb.mode,rgb.size,rgb.tobytes()))
