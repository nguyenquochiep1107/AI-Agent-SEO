import tempfile
import unittest
from pathlib import Path

from PIL import Image

import cf_generate_image as cf


class CloudflareImageTests(unittest.TestCase):
    def test_square_and_under_limit(self) -> None:
        image = Image.blend(Image.linear_gradient("L").resize((1280, 960)).convert("RGB"), Image.effect_noise((1280, 960), 40).convert("RGB"), 0.3)
        squared = cf.square(image, 1024)
        self.assertEqual(squared.size, (1024, 1024))
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "x.jpg"
            pixels, size_bytes, _ = cf.save_under(squared, out, 100 * 1024)
            self.assertLessEqual(size_bytes, 100 * 1024)
            with Image.open(out) as check:
                self.assertEqual(check.size[0], check.size[1])

    def test_env_file_parser_reads_values_without_quotes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            env = Path(tmp) / ".env"
            env.write_text('# c\nCLOUDFLARE_ACCOUNT_ID="abc"\nCLOUDFLARE_API_TOKEN=tok\n', encoding="utf-8")
            values = cf._read_env_file(env)
            self.assertEqual(values["CLOUDFLARE_ACCOUNT_ID"], "abc")
            self.assertEqual(values["CLOUDFLARE_API_TOKEN"], "tok")

    def test_average_hash_detects_same_image(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            a = Path(tmp) / "a.jpg"
            b = Path(tmp) / "b.jpg"
            # Ảnh có cấu trúc cố định (gradient + khối), không dùng nhiễu ngẫu nhiên:
            # với nhiễu, ảnh thu nhỏ 8x8 có mọi điểm sát giá trị trung bình nên test chập chờn.
            base = Image.linear_gradient("L").resize((256, 256)).convert("RGB")
            base.paste((200, 60, 40), (40, 40, 120, 120))
            base.paste((20, 120, 200), (150, 140, 230, 220))
            base.save(a, quality=90)
            base.save(b, quality=60)
            self.assertLessEqual(bin(cf.average_hash(a) ^ cf.average_hash(b)).count("1"), cf.DUPLICATE_DISTANCE)


if __name__ == "__main__":
    unittest.main()
