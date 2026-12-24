import unittest

from seo_agent.phase2_audit_pilot import audit_candidate, build_minimal_candidate


class Phase2AuditPilotTests(unittest.TestCase):
    def test_minimal_candidate_requires_numeric_evidence_and_preserves_blocks(self):
        original = (
            '<em>Intro nước tẩy rửa dầu mỡ nhà bếp.</em>'
            '<h2><strong>Vì Sao Dầu Mỡ Nhà Bếp Khó Làm Sạch?</strong></h2>Old section '
            '[caption id="attachment_19565"]<img class="wp-image-19565" src="https://example.test/1.jpg" /> old[/caption]'
            '<h2><strong>Có Nhất Thiết Phải Sử Dụng Nước Tẩy Rửa Dầu Mỡ Nhà Bếp Chuyên Dụng?</strong></h2>Old section '
            '[caption id="attachment_19567"]<img class="wp-image-19567" src="https://example.test/2.jpg" /> old[/caption]'
            '<h2><strong>Cách Sử Dụng Nước Tẩy Rửa Dầu Mỡ Nhà Bếp Hiệu Quả</strong></h2>'
            'Cách thực hiện cơ bản thường gồm:\n'
            '• <strong>Bước 1</strong> – cũ\n'
            '<h3><strong>Những Sai Lầm Nhiều Người Mắc Phải</strong></h3>Old steps '
            '[caption id="attachment_19557"]<img class="wp-image-19557" src="https://example.test/3.jpg" /> old[/caption]'
            '<h2><strong>Nước Tẩy Rửa Dầu Mỡ Nhà Bếp Nào Đáng Mua Hiện Nay?</strong></h2>'
            'Theo <strong>Nielsen</strong> có 60% và Một trong những giải pháp đang được nhiều người tiêu dùng quan tâm hiện nay là sản phẩm cũ '
            '[caption id="attachment_19411"]<img class="wp-image-19411" src="https://example.test/4.jpg" /> old[/caption]'
            '<h2><b>Các Câu Hỏi Thường Gặp (FAQ)</b></h2><strong>1. Vì sao dầu mỡ trong nhà bếp càng để lâu càng khó làm sạch?</strong>Old answer '
            '<strong>2. Có nên pha loãng nước tẩy rửa dầu mỡ nhà bếp không?</strong>Old answer '
            '<strong>3. Nước tẩy dầu mỡ có giúp khử mùi nhà bếp không?</strong>Old answer '
            '<strong>4. Có cần đeo găng tay khi sử dụng chất tẩy rửa dầu mỡ không?</strong>Old answer '
            '<h2><strong>Kết Luận</strong></h2>Trên đây là những chia sẻ chi tiết của Fuwa3e. góc bên phải màn hình'
        )
        candidate = build_minimal_candidate(original)
        report = audit_candidate(original, candidate)
        self.assertEqual(report["status"], "QA_PASS", report)
        self.assertIn("<img class=\"wp-image-19557\"", candidate)
        self.assertIn("<img class=\"wp-image-19411\"", candidate)
        self.assertNotIn("<strong>Nielsen</strong>", candidate)
        self.assertIn("The Conference Board", candidate)
        self.assertEqual(report["numeric_evidence_count"], 2)
        self.assertEqual(report["numeric_evidence_sources"], 2)


if __name__ == "__main__":
    unittest.main()

