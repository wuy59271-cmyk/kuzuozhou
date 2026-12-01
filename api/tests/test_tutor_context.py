"""第一层体积控制测试。不连接数据库，也不假定第二层字段。"""

from __future__ import annotations

import unittest
from pathlib import Path

from catalog import REPO_ROOT
from tutor_context import (
    LAYER1_MAX_CHARS,
    LAYER1_TRUNCATION_NOTE,
    SPINE_PATH,
    assemble_tutor_prompt,
    load_core_spine,
    load_item_excerpt,
    render_layer1,
)

MANUSCRIPT_SENTENCE = (
    "支持向量网络是一种针对两类问题的新学习机器"
)


class TutorContextLayer1Test(unittest.TestCase):
    def test_spine_file_fits_and_has_no_learner_records(self) -> None:
        spine = load_core_spine()
        self.assertIn("Python 基础", spine)
        self.assertIn("强化学习", spine)
        rendered = render_layer1(spine=spine, excerpt=None)
        self.assertLessEqual(len(rendered), LAYER1_MAX_CHARS)
        self.assertIn(spine, rendered)
        file_text = SPINE_PATH.read_text(encoding="utf-8")
        self.assertNotIn("user_id", file_text)
        self.assertNotIn("submitted_at", file_text)
        self.assertNotIn("讲解偏好", file_text)

    def test_item_excerpt_uses_guide_not_manuscript(self) -> None:
        excerpt = load_item_excerpt("ml-001-svm-1995")
        self.assertIsNotNone(excerpt)
        assert excerpt is not None
        self.assertIn("几何间隔", excerpt)
        self.assertNotIn(MANUSCRIPT_SENTENCE, excerpt)
        rendered = render_layer1(spine=load_core_spine(), excerpt=excerpt)
        self.assertLessEqual(len(rendered), LAYER1_MAX_CHARS)
        self.assertIn(load_core_spine(), rendered)
        self.assertNotIn(MANUSCRIPT_SENTENCE, rendered)
        self.assertNotIn(LAYER1_TRUNCATION_NOTE, rendered)

    def test_unknown_item_has_no_excerpt(self) -> None:
        self.assertIsNone(load_item_excerpt("not-a-real-item"))

    def test_oversized_excerpt_keeps_spine_and_respects_cap(self) -> None:
        spine = load_core_spine()
        excerpt = "节选起点-" + ("材" * 20000)
        rendered = render_layer1(spine=spine, excerpt=excerpt)
        self.assertLessEqual(len(rendered), LAYER1_MAX_CHARS)
        self.assertIn(spine, rendered)
        self.assertIn("节选起点-", rendered)
        self.assertIn(LAYER1_TRUNCATION_NOTE, rendered)
        self.assertLess(rendered.count("材"), excerpt.count("材"))
        self.assertLess(len(rendered), len(excerpt))

    def test_oversized_spine_is_kept_and_excerpt_is_dropped(self) -> None:
        spine = "主线核心-" + ("段" * (LAYER1_MAX_CHARS + 80))
        rendered = render_layer1(spine=spine, excerpt="不应出现的节选")
        self.assertIn(spine, rendered)
        self.assertNotIn("不应出现的节选", rendered)

    def test_layer2_is_not_squeezed_when_layer1_hits_the_cap(self) -> None:
        layer2 = (
            "[第二层 学习状态]\n"
            "卡点哨兵-STUCK-7c2\n"
            "偏好哨兵-PREF-7c2\n"
        )
        layer1 = render_layer1(
            spine=load_core_spine(),
            excerpt="材" * 20000,
        )
        prompt = assemble_tutor_prompt(
            layer1=layer1,
            layer2=layer2,
            reading_lines=[
                "当前阅读材料：支持向量网络（1995）",
                "阅读状态：尚无进度记录",
            ],
            user_message="这题怎么做？",
        )
        self.assertLessEqual(len(layer1), LAYER1_MAX_CHARS)
        self.assertIn(load_core_spine(), layer1)
        self.assertIn(layer2.strip(), prompt)
        self.assertNotIn("卡点哨兵-STUCK-7c2", layer1)
        self.assertNotIn("偏好哨兵-PREF-7c2", layer1)
        self.assertLess(
            prompt.index("[第一层 核心教材]"),
            prompt.index("[第二层 学习状态]"),
        )
        self.assertIn(
            "[平台阅读上下文]\n当前阅读材料：支持向量网络（1995）",
            prompt,
        )
        self.assertIn("[用户问题]\n这题怎么做？", prompt)
        self.assertNotIn("milvus", prompt.lower())

    def test_no_rag_dependencies_in_requirements(self) -> None:
        requirements = (
            Path(REPO_ROOT) / "api" / "requirements.txt"
        ).read_text(encoding="utf-8").lower()
        for name in ("milvus", "minio", "mineru"):
            self.assertNotIn(name, requirements)


if __name__ == "__main__":
    unittest.main()
