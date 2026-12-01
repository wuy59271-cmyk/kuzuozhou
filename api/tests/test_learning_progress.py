"""学习记录、隔离、测验失败和两层上下文注入。"""

from __future__ import annotations

import os
import unittest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

import agent_session_store
import main
from agent_chat_service import get_agent_chat_service
from agent_session_store import READING_STATUS_EMPTY, READING_STATUS_UNAVAILABLE
from agent_providers.base import AgentChatResult, AgentHistoryMessage
from auth import get_current_user_id
from config import get_settings
from database import SessionLocal, get_db
from models import Agent, PlatformUser, TeachingPreference
from tutor_context import SPINE_PATH

LEARNER_A = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"
LEARNER_B = "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb"
ADMIN_ID = "cccccccc-cccc-cccc-cccc-cccccccccccc"
CROSS_LEARNER = "dddddddd-dddd-dddd-dddd-dddddddddddd"
LEARNER_IDS = (LEARNER_A, LEARNER_B, CROSS_LEARNER)
ITEM_ID = "py-01"
QUIZ_ID = "py-01-quiz"
ANSWER_LEAK = "UNIQUE_ANSWER_SHOULD_NOT_LEAK_9f3a"
STUCK_SUMMARY = "分不清 for 和 while-STUCK-7c2"
OLD_STYLE = "intuition_then_formula"
NEW_STYLE = "formula_first"


class LearningProgressApiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        database_name = get_settings().mysql_database
        if (
            os.environ.get("KUZUOZHOU_TEST_DATABASE") != "1"
            or not database_name.endswith("_test")
        ):
            raise RuntimeError(
                "集成测试拒绝运行：必须设置 KUZUOZHOU_TEST_DATABASE=1，"
                "并使用名称以 _test 结尾的隔离数据库"
            )
        cls.engine = create_engine(get_settings().mysql_sync_url)
        cls._wipe_learning_rows()
        with Session(cls.engine) as session:
            session.query(PlatformUser).filter(
                PlatformUser.user_id.in_([*LEARNER_IDS, ADMIN_ID])
            ).delete(synchronize_session=False)
            session.add_all(
                [
                    PlatformUser(user_id=ADMIN_ID, role="admin", is_enabled=True),
                    PlatformUser(user_id=LEARNER_A, role="member", is_enabled=True),
                    PlatformUser(user_id=LEARNER_B, role="member", is_enabled=True),
                    PlatformUser(
                        user_id=CROSS_LEARNER,
                        role="member",
                        is_enabled=True,
                    ),
                ]
            )
            session.commit()
        cls.client = TestClient(main.app)
        cls.client.__enter__()
        cls.spine_before = SPINE_PATH.read_text(encoding="utf-8")

    @classmethod
    def tearDownClass(cls) -> None:
        cls.client.__exit__(None, None, None)
        main.app.dependency_overrides.clear()
        cls._wipe_learning_rows()
        with Session(cls.engine) as session:
            session.query(Agent).filter(
                Agent.agent_key.in_(
                    ["learning-context-agent", "cross-lesson-agent"]
                )
            ).delete(synchronize_session=False)
            session.query(PlatformUser).filter(
                PlatformUser.user_id.in_([*LEARNER_IDS, ADMIN_ID])
            ).delete(synchronize_session=False)
            session.commit()
        cls.engine.dispose()

    @classmethod
    def _wipe_learning_rows(cls) -> None:
        with Session(cls.engine) as session:
            session.execute(
                text(
                    "DELETE FROM quiz_answers WHERE user_id IN (:a, :b, :c)"
                ),
                {"a": LEARNER_A, "b": LEARNER_B, "c": CROSS_LEARNER},
            )
            session.execute(
                text(
                    "DELETE FROM quiz_attempts WHERE user_id IN (:a, :b, :c)"
                ),
                {"a": LEARNER_A, "b": LEARNER_B, "c": CROSS_LEARNER},
            )
            session.execute(
                text(
                    "DELETE FROM learner_concepts WHERE user_id IN (:a, :b, :c)"
                ),
                {"a": LEARNER_A, "b": LEARNER_B, "c": CROSS_LEARNER},
            )
            session.execute(
                text(
                    "DELETE FROM learner_stuck_points WHERE user_id IN "
                    "(:a, :b, :c)"
                ),
                {"a": LEARNER_A, "b": LEARNER_B, "c": CROSS_LEARNER},
            )
            session.execute(
                text(
                    "DELETE FROM teaching_preferences WHERE user_id IN "
                    "(:a, :b, :c)"
                ),
                {"a": LEARNER_A, "b": LEARNER_B, "c": CROSS_LEARNER},
            )
            session.commit()

    def setUp(self) -> None:
        self.as_user(LEARNER_A)

    def as_user(self, user_id: str) -> None:
        main.app.dependency_overrides[get_current_user_id] = lambda: user_id

    def test_unauthenticated_requests_are_rejected(self) -> None:
        main.app.dependency_overrides.pop(get_current_user_id, None)
        paths = [
            ("get", "/api/v1/learning/quiz-attempts?item_id=py-01", None),
            ("get", "/api/v1/learning/concepts", None),
            ("get", "/api/v1/learning/stuck-points", None),
            ("get", "/api/v1/learning/preferences", None),
            ("get", "/api/v1/learning/lessons/py-01/summary", None),
            ("get", "/api/v1/progress", None),
        ]
        for method, path, _body in paths:
            response = getattr(self.client, method)(path)
            self.assertEqual(response.status_code, 401, response.text)
        rejected = self.client.post(
            "/api/v1/learning/quiz-attempts",
            json={
                "item_id": ITEM_ID,
                "quiz_id": QUIZ_ID,
                "answers": [
                    {
                        "question_id": "q1",
                        "answer": "x",
                        "is_correct": True,
                    }
                ],
            },
        )
        self.assertEqual(rejected.status_code, 401, rejected.text)

    def test_quiz_persist_history_isolation_and_failure(self) -> None:
        first = self.client.post(
            "/api/v1/learning/quiz-attempts",
            json={
                "item_id": ITEM_ID,
                "quiz_id": QUIZ_ID,
                "answers": [
                    {
                        "question_id": "q1",
                        "answer": ANSWER_LEAK,
                        "is_correct": False,
                    },
                    {
                        "question_id": "q2",
                        "answer": "for item in items",
                        "is_correct": True,
                    },
                ],
                "concepts": [
                    {
                        "concept_id": "py-01-quiz-loops",
                        "status": "needs_review",
                    }
                ],
            },
        )
        self.assertEqual(first.status_code, 201, first.text)
        saved = first.json()
        self.assertTrue(saved["persisted"])
        self.assertEqual(saved["score"], 1)
        self.assertEqual(saved["question_count"], 2)
        self.assertEqual(saved["user_id"], LEARNER_A)
        self.assertEqual(saved["answers"][0]["question_id"], "q1")
        self.assertFalse(saved["answers"][0]["is_correct"])
        self.assertIn("submitted_at", saved)
        attempt_id = saved["attempt_id"]

        second = self.client.post(
            "/api/v1/learning/quiz-attempts",
            json={
                "item_id": ITEM_ID,
                "quiz_id": "py-01-quiz-retry",
                "answers": [
                    {
                        "question_id": "q1",
                        "answer": "for",
                        "is_correct": True,
                    }
                ],
            },
        )
        self.assertEqual(second.status_code, 201, second.text)

        listed = self.client.get(
            "/api/v1/learning/quiz-attempts",
            params={"item_id": ITEM_ID},
        )
        self.assertEqual(listed.status_code, 200, listed.text)
        items = listed.json()["items"]
        self.assertEqual(
            {item["quiz_id"] for item in items},
            {QUIZ_ID, "py-01-quiz-retry"},
        )
        self.assertGreaterEqual(
            items[0]["submitted_at"],
            items[1]["submitted_at"],
        )

        fetched = self.client.get(f"/api/v1/learning/quiz-attempts/{attempt_id}")
        self.assertEqual(fetched.status_code, 200, fetched.text)
        self.assertEqual(fetched.json()["answers"][0]["answer"], ANSWER_LEAK)

        concepts = self.client.get(
            "/api/v1/learning/concepts",
            params={"item_id": ITEM_ID},
        )
        self.assertEqual(concepts.status_code, 200, concepts.text)
        self.assertEqual(
            concepts.json()["items"][0]["status"],
            "needs_review",
        )
        summary = self.client.get(f"/api/v1/learning/lessons/{ITEM_ID}/summary")
        self.assertEqual(summary.status_code, 200, summary.text)
        self.assertTrue(summary.json()["quizzed"])
        self.assertEqual(summary.json()["latest_score"], 1)
        self.assertEqual(summary.json()["needs_review_count"], 1)
        self.assertNotIn("progress_percent", summary.json())
        self.assertNotIn(ANSWER_LEAK, summary.text)

        self.as_user(LEARNER_B)
        hidden = self.client.get(
            "/api/v1/learning/quiz-attempts",
            params={"item_id": ITEM_ID},
        )
        self.assertEqual(hidden.json()["items"], [])
        missing = self.client.get(f"/api/v1/learning/quiz-attempts/{attempt_id}")
        self.assertEqual(missing.status_code, 404, missing.text)
        foreign_concepts = self.client.get("/api/v1/learning/concepts")
        self.assertEqual(foreign_concepts.json()["items"], [])

        self.as_user(LEARNER_A)
        forbidden_score = self.client.post(
            "/api/v1/learning/quiz-attempts",
            json={
                "item_id": ITEM_ID,
                "quiz_id": QUIZ_ID,
                "score": 100,
                "progress_percent": 100,
                "answers": [
                    {
                        "question_id": "q1",
                        "answer": "x",
                        "is_correct": True,
                    }
                ],
            },
        )
        self.assertEqual(forbidden_score.status_code, 422, forbidden_score.text)

        async def failing_db():
            async with SessionLocal() as session:
                async def boom() -> None:
                    raise RuntimeError("simulated persist failure")

                session.commit = boom  # type: ignore[method-assign]
                try:
                    yield session
                finally:
                    await session.rollback()

        main.app.dependency_overrides[get_db] = failing_db
        try:
            failed = self.client.post(
                "/api/v1/learning/quiz-attempts",
                json={
                    "item_id": ITEM_ID,
                    "quiz_id": "py-01-quiz-failed",
                    "answers": [
                        {
                            "question_id": "q-fail",
                            "answer": "没有写入",
                            "is_correct": False,
                        }
                    ],
                    "concepts": [
                        {
                            "concept_id": "py-01-fail",
                            "status": "covered",
                        }
                    ],
                },
            )
        finally:
            main.app.dependency_overrides.pop(get_db, None)
        self.assertEqual(failed.status_code, 503, failed.text)
        self.assertEqual(failed.json()["detail"]["code"], "quiz_not_persisted")
        self.assertNotIn("persisted", failed.json())
        self.assertNotIn("py-01-quiz-failed", listed.json()["items"].__repr__())
        again = self.client.get(
            "/api/v1/learning/quiz-attempts",
            params={"item_id": ITEM_ID},
        )
        self.assertNotIn(
            "py-01-quiz-failed",
            {item["quiz_id"] for item in again.json()["items"]},
        )
        failed_concept = self.client.get(
            "/api/v1/learning/concepts",
            params={"item_id": ITEM_ID},
        )
        self.assertNotIn(
            "py-01-fail",
            {item["concept_id"] for item in failed_concept.json()["items"]},
        )
        self.assertEqual(
            SPINE_PATH.read_text(encoding="utf-8"),
            self.spine_before,
        )

    def test_concepts_stuck_points_and_preference_replacement(self) -> None:
        covered = self.client.put(
            "/api/v1/learning/concepts",
            json={
                "concepts": [
                    {
                        "concept_id": "py-01-variables",
                        "status": "covered",
                        "item_id": ITEM_ID,
                    }
                ]
            },
        )
        self.assertEqual(covered.status_code, 200, covered.text)
        self.assertTrue(covered.json()["persisted"])
        stored = self.client.get(
            "/api/v1/learning/concepts",
            params={"item_id": ITEM_ID},
        )
        created_at = stored.json()["items"][0]["created_at"]

        reviewed = self.client.put(
            "/api/v1/learning/concepts",
            json={
                "concepts": [
                    {
                        "concept_id": "py-01-variables",
                        "status": "needs_review",
                        "item_id": ITEM_ID,
                    }
                ]
            },
        )
        self.assertEqual(reviewed.status_code, 200, reviewed.text)
        self.assertEqual(reviewed.json()["items"][0]["status"], "needs_review")
        self.assertEqual(reviewed.json()["items"][0]["created_at"], created_at)

        cleared = self.client.put(
            "/api/v1/learning/concepts",
            json={
                "concepts": [
                    {
                        "concept_id": "py-01-variables",
                        "status": "not_covered",
                        "item_id": ITEM_ID,
                    }
                ]
            },
        )
        self.assertEqual(cleared.status_code, 200, cleared.text)
        self.assertEqual(cleared.json()["items"], [])
        remaining = self.client.get(
            "/api/v1/learning/concepts",
            params={"item_id": ITEM_ID},
        )
        self.assertNotIn(
            "py-01-variables",
            {item["concept_id"] for item in remaining.json()["items"]},
        )

        strength = self.client.put(
            "/api/v1/learning/concepts",
            json={
                "concepts": [
                    {
                        "concept_id": "py-01-variables",
                        "status": "covered",
                        "item_id": ITEM_ID,
                        "knowledge_strength": 3,
                    }
                ]
            },
        )
        self.assertEqual(strength.status_code, 422, strength.text)

        stuck = self.client.post(
            "/api/v1/learning/stuck-points",
            json={
                "summary": STUCK_SUMMARY,
                "item_id": ITEM_ID,
                "concept_id": "py-01-loops",
            },
        )
        self.assertEqual(stuck.status_code, 201, stuck.text)
        self.assertEqual(stuck.json()["status"], "open")
        self.assertIsNone(stuck.json()["resolved_at"])
        stuck_id = stuck.json()["stuck_id"]

        self.as_user(LEARNER_B)
        hidden_stuck = self.client.get("/api/v1/learning/stuck-points")
        self.assertEqual(hidden_stuck.json()["items"], [])
        cannot_resolve = self.client.put(
            f"/api/v1/learning/stuck-points/{stuck_id}",
            json={"status": "resolved"},
        )
        self.assertEqual(cannot_resolve.status_code, 404, cannot_resolve.text)

        self.as_user(LEARNER_A)
        first_pref = self.client.put(
            "/api/v1/learning/preferences",
            json={
                "explanation_style": OLD_STYLE,
                "verbosity": "detailed",
                "note": "旧备注",
            },
        )
        self.assertEqual(first_pref.status_code, 200, first_pref.text)
        pref_created = self.client.get("/api/v1/learning/preferences").json()[
            "preference"
        ]["created_at"]

        replaced = self.client.put(
            "/api/v1/learning/preferences",
            json={
                "explanation_style": NEW_STYLE,
                "verbosity": "short",
                "note": "先看公式",
            },
        )
        self.assertEqual(replaced.status_code, 200, replaced.text)
        preference = replaced.json()["preference"]
        self.assertEqual(preference["explanation_style"], NEW_STYLE)
        self.assertEqual(preference["verbosity"], "short")
        self.assertEqual(preference["created_at"], pref_created)
        self.assertNotEqual(preference["explanation_style"], OLD_STYLE)

        current = self.client.get("/api/v1/learning/preferences")
        self.assertEqual(
            current.json()["preference"]["explanation_style"],
            NEW_STYLE,
        )
        with Session(self.engine) as db:
            rows = (
                db.query(TeachingPreference)
                .filter(TeachingPreference.user_id == LEARNER_A)
                .all()
            )
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0].explanation_style, NEW_STYLE)
            self.assertNotEqual(rows[0].explanation_style, OLD_STYLE)

        self.as_user(LEARNER_B)
        self.assertIsNone(
            self.client.get("/api/v1/learning/preferences").json()["preference"]
        )

        summary = self.client.get(f"/api/v1/learning/lessons/{ITEM_ID}/summary")
        self.assertEqual(summary.status_code, 200, summary.text)
        self.assertNotIn("progress_percent", summary.json())
        self.assertNotIn("knowledge_strength", summary.json())

        self.as_user(LEARNER_A)
        resolved = self.client.put(
            f"/api/v1/learning/stuck-points/{stuck_id}",
            json={"status": "resolved"},
        )
        self.assertEqual(resolved.status_code, 200, resolved.text)
        self.assertEqual(resolved.json()["status"], "resolved")
        self.assertIsNotNone(resolved.json()["resolved_at"])

    def test_prepare_chat_injects_both_layers_without_mixing(self) -> None:
        self.client.put(
            "/api/v1/learning/concepts",
            json={
                "concepts": [
                    {
                        "concept_id": "py-01-loops",
                        "status": "needs_review",
                        "item_id": "ml-001-svm-1995",
                    }
                ]
            },
        )
        self.client.post(
            "/api/v1/learning/stuck-points",
            json={
                "summary": STUCK_SUMMARY,
                "item_id": "ml-001-svm-1995",
                "concept_id": "py-01-loops",
            },
        )
        self.client.put(
            "/api/v1/learning/preferences",
            json={
                "explanation_style": NEW_STYLE,
                "verbosity": "short",
                "note": None,
            },
        )
        submitted = self.client.post(
            "/api/v1/learning/quiz-attempts",
            json={
                "item_id": "ml-001-svm-1995",
                "quiz_id": "svm-check",
                "answers": [
                    {
                        "question_id": "q-loop-7c2",
                        "answer": ANSWER_LEAK,
                        "is_correct": False,
                    }
                ],
            },
        )
        self.assertEqual(submitted.status_code, 201, submitted.text)

        class FakeChatService:
            def __init__(self) -> None:
                self.calls: list[dict] = []

            async def chat(
                self,
                agent,
                message: str,
                *,
                user_id: str,
                session_id: str,
                history: list[AgentHistoryMessage],
            ) -> AgentChatResult:
                self.calls.append(
                    {
                        "message": message,
                        "user_id": user_id,
                        "history": history,
                    }
                )
                return AgentChatResult(text="继续讲", reply_id="learning-reply")

        fake = FakeChatService()
        main.app.dependency_overrides[get_agent_chat_service] = lambda: fake
        try:
            self.as_user(ADMIN_ID)
            created = self.client.post(
                "/api/v1/agents",
                json={
                    "agent_key": "learning-context-agent",
                    "display_name": "学习上下文测试",
                    "agent_type": "agentscope",
                    "agentscope_config": {
                        "model_provider": "deepseek",
                        "model_name": "deepseek-chat",
                        "system_prompt": "你是测试助手",
                        "runtime_config": {},
                    },
                },
            )
            self.assertEqual(created.status_code, 201, created.text)

            self.as_user(LEARNER_B)
            empty = self.client.post(
                "/api/v1/agents/learning-context-agent/chat",
                json={"message": "我是另一个人"},
            )
            self.assertEqual(empty.status_code, 200, empty.text)
            empty_prompt = fake.calls[0]["message"]
            self.assertIn("[第一层 核心教材]", empty_prompt)
            self.assertIn("Python 基础", empty_prompt)
            self.assertIn("[第二层 学习状态]", empty_prompt)
            self.assertIn("当前没有已保存的测验、知识点、卡点或讲解偏好。", empty_prompt)
            self.assertNotIn(NEW_STYLE, empty_prompt)
            self.assertNotIn(STUCK_SUMMARY, empty_prompt)

            self.as_user(LEARNER_A)
            chat = self.client.post(
                "/api/v1/agents/learning-context-agent/chat",
                json={
                    "message": "我卡在循环上了",
                    "reading_context": {
                        "item_id": "ml-001-svm-1995",
                        "selected_text": "支持向量机寻找最大间隔超平面。",
                    },
                },
            )
            self.assertEqual(chat.status_code, 200, chat.text)
            prompt = fake.calls[1]["message"]
            self.assertLess(
                prompt.index("[第一层 核心教材]"),
                prompt.index("[第二层 学习状态]"),
            )
            self.assertIn("Python 基础", prompt)
            self.assertIn("强化学习", prompt)
            self.assertIn(f"explanation_style={NEW_STYLE}", prompt)
            self.assertIn("verbosity=short", prompt)
            self.assertIn("py-01-loops", prompt)
            self.assertIn("需复习", prompt)
            self.assertIn(STUCK_SUMMARY, prompt)
            self.assertIn("quiz_id=svm-check", prompt)
            self.assertIn("score=0/1", prompt)
            self.assertIn("q-loop-7c2", prompt)
            self.assertNotIn(ANSWER_LEAK, prompt)
            self.assertNotIn(
                "支持向量网络是一种针对两类问题的新学习机器",
                prompt,
            )
            self.assertIn("当前阅读材料：支持向量网络（1995）", prompt)
            self.assertIn("支持向量机寻找最大间隔超平面。", prompt)
            self.assertIn("[用户问题]\n我卡在循环上了", prompt)
            self.assertNotIn(OLD_STYLE, prompt)
            self.assertEqual(
                SPINE_PATH.read_text(encoding="utf-8"),
                self.spine_before,
            )

            with Session(self.engine) as db:
                from models import AgentMessage

                stored = (
                    db.query(AgentMessage)
                    .filter(AgentMessage.content == "我卡在循环上了")
                    .one()
                )
                self.assertNotIn("[第一层 核心教材]", stored.content)
        finally:
            main.app.dependency_overrides.pop(get_agent_chat_service, None)
            self.as_user(ADMIN_ID)
            self.client.delete("/api/v1/agents/learning-context-agent")

    def test_other_lesson_records_stay_in_layer2(self) -> None:
        lesson_a = "ml-001-svm-1995"
        lesson_b = "ml-003-bagging-1996"
        concept_id = "py-cross-variables"
        quiz_id = "cross-quiz-a"
        self.as_user(CROSS_LEARNER)
        created_concept = self.client.put(
            "/api/v1/learning/concepts",
            json={
                "concepts": [
                    {
                        "concept_id": concept_id,
                        "status": "needs_review",
                        "item_id": lesson_a,
                    }
                ]
            },
        )
        self.assertEqual(created_concept.status_code, 200, created_concept.text)
        submitted = self.client.post(
            "/api/v1/learning/quiz-attempts",
            json={
                "item_id": lesson_a,
                "quiz_id": quiz_id,
                "answers": [
                    {
                        "question_id": "q-cross-a",
                        "answer": "只属于课 A 的作答",
                        "is_correct": False,
                    }
                ],
            },
        )
        self.assertEqual(submitted.status_code, 201, submitted.text)

        class FakeChatService:
            def __init__(self) -> None:
                self.messages: list[str] = []

            async def chat(
                self,
                agent,
                message: str,
                *,
                user_id: str,
                session_id: str,
                history: list[AgentHistoryMessage],
            ) -> AgentChatResult:
                del agent, user_id, session_id, history
                self.messages.append(message)
                return AgentChatResult(text="继续", reply_id="cross-reply")

        fake = FakeChatService()
        main.app.dependency_overrides[get_agent_chat_service] = lambda: fake
        try:
            self.as_user(ADMIN_ID)
            created = self.client.post(
                "/api/v1/agents",
                json={
                    "agent_key": "cross-lesson-agent",
                    "display_name": "跨课上下文测试",
                    "agent_type": "agentscope",
                    "agentscope_config": {
                        "model_provider": "deepseek",
                        "model_name": "deepseek-chat",
                        "system_prompt": "你是测试助手",
                        "runtime_config": {},
                    },
                },
            )
            self.assertEqual(created.status_code, 201, created.text)

            self.as_user(CROSS_LEARNER)
            chat = self.client.post(
                "/api/v1/agents/cross-lesson-agent/chat",
                json={
                    "message": "换一课还记得我吗",
                    "reading_context": {"item_id": lesson_b},
                },
            )
            self.assertEqual(chat.status_code, 200, chat.text)
            prompt = fake.messages[-1]
            self.assertIn(
                "不要把该学习者当成第一次上课的新学员。",
                prompt,
            )
            self.assertNotIn(
                "当前没有已保存的测验、知识点、卡点或讲解偏好。",
                prompt,
            )
            self.assertIn(concept_id, prompt)
            self.assertIn(f"quiz_id={quiz_id}", prompt)
            self.assertIn("q-cross-a", prompt)
            self.assertNotIn("只属于课 A 的作答", prompt)

            moved = self.client.post(
                "/api/v1/learning/quiz-attempts",
                json={
                    "item_id": lesson_b,
                    "quiz_id": "cross-quiz-b",
                    "answers": [
                        {
                            "question_id": "q-cross-b",
                            "answer": "课 B",
                            "is_correct": True,
                        }
                    ],
                    "concepts": [
                        {
                            "concept_id": concept_id,
                            "status": "covered",
                        }
                    ],
                },
            )
            self.assertEqual(moved.status_code, 201, moved.text)
            listed = self.client.get("/api/v1/learning/concepts")
            saved = next(
                item
                for item in listed.json()["items"]
                if item["concept_id"] == concept_id
            )
            self.assertEqual(saved["item_id"], lesson_a)
            self.assertEqual(saved["status"], "covered")

            again = self.client.post(
                "/api/v1/agents/cross-lesson-agent/chat",
                json={
                    "message": "回到第一课",
                    "reading_context": {"item_id": lesson_a},
                },
            )
            self.assertEqual(again.status_code, 200, again.text)
            again_prompt = fake.messages[-1]
            self.assertIn(concept_id, again_prompt)
            self.assertIn("quiz_id=cross-quiz-a", again_prompt)
            self.assertIn("quiz_id=cross-quiz-b", again_prompt)
            self.assertIn(
                "不要把该学习者当成第一次上课的新学员。",
                again_prompt,
            )
        finally:
            main.app.dependency_overrides.pop(get_agent_chat_service, None)
            self.as_user(ADMIN_ID)
            self.client.delete("/api/v1/agents/cross-lesson-agent")

    def test_schema_has_no_rejected_score_fields(self) -> None:
        with Session(self.engine) as db:
            rows = db.execute(
                text(
                    """
                    SELECT COLUMN_NAME
                    FROM information_schema.columns
                    WHERE table_schema = DATABASE()
                      AND COLUMN_NAME IN (
                        'progress_percent',
                        'knowledge_strength',
                        'mastery'
                      )
                    """
                )
            ).all()
        self.assertEqual(rows, [])

    def test_mark_as_read_route_still_updates_progress(self) -> None:
        async def fake_upsert(user_id: str, item_id: str, status: str) -> dict:
            return {
                "user_id": user_id,
                "item_id": item_id,
                "status": status,
                "read_at": "2026-11-30T00:00:00+00:00",
                "created_at": "2026-11-30T00:00:00+00:00",
                "updated_at": "2026-11-30T00:00:00+00:00",
            }

        original = main.upsert_progress
        main.upsert_progress = fake_upsert
        try:
            response = self.client.put(
                "/api/v1/progress/ml-001-svm-1995",
                json={"status": "completed"},
            )
        finally:
            main.upsert_progress = original
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["status"], "completed")
        self.assertEqual(response.json()["user_id"], LEARNER_A)

    def test_progress_lookup_failure_is_not_reported_as_empty(self) -> None:
        self.assertNotIn(READING_STATUS_EMPTY, READING_STATUS_UNAVAILABLE)

        async def fail_progress(user_id: str) -> list[dict]:
            del user_id
            raise RuntimeError(
                "list_progress failed: 400 "
                "column user_progress.created_at does not exist"
            )

        async def empty_progress(user_id: str) -> list[dict]:
            del user_id
            return []

        async def completed_progress(user_id: str) -> list[dict]:
            return [
                {
                    "user_id": user_id,
                    "item_id": "ml-001-svm-1995",
                    "status": "completed",
                    "read_at": "2026-11-30T00:00:00+00:00",
                    "created_at": "2026-11-30T00:00:00+00:00",
                    "updated_at": "2026-11-30T00:00:00+00:00",
                }
            ]

        original_main = main.list_progress
        main.list_progress = fail_progress
        try:
            failed_list = self.client.get("/api/v1/progress")
        finally:
            main.list_progress = original_main
        self.assertEqual(failed_list.status_code, 502, failed_list.text)
        self.assertIn("created_at", failed_list.json()["detail"])

        class FakeChatService:
            def __init__(self) -> None:
                self.messages: list[str] = []

            async def chat(
                self,
                agent,
                message: str,
                *,
                user_id: str,
                session_id: str,
                history: list[AgentHistoryMessage],
            ) -> AgentChatResult:
                del agent, user_id, session_id, history
                self.messages.append(message)
                return AgentChatResult(text="继续", reply_id="progress-reply")

        fake = FakeChatService()
        main.app.dependency_overrides[get_agent_chat_service] = lambda: fake
        original_chat = agent_session_store.list_progress
        try:
            self.as_user(ADMIN_ID)
            created = self.client.post(
                "/api/v1/agents",
                json={
                    "agent_key": "progress-status-agent",
                    "display_name": "阅读状态测试",
                    "agent_type": "agentscope",
                    "agentscope_config": {
                        "model_provider": "deepseek",
                        "model_name": "deepseek-chat",
                        "system_prompt": "你是测试助手",
                        "runtime_config": {},
                    },
                },
            )
            self.assertEqual(created.status_code, 201, created.text)

            self.as_user(LEARNER_A)
            body = {
                "message": "这篇读到哪了",
                "reading_context": {"item_id": "ml-001-svm-1995"},
            }

            agent_session_store.list_progress = fail_progress
            failed_chat = self.client.post(
                "/api/v1/agents/progress-status-agent/chat",
                json=body,
            )
            self.assertEqual(failed_chat.status_code, 200, failed_chat.text)
            failed_prompt = fake.messages[-1]
            self.assertIn(
                f"阅读状态：{READING_STATUS_UNAVAILABLE}",
                failed_prompt,
            )
            self.assertNotIn(READING_STATUS_EMPTY, failed_prompt)
            self.assertIn("[第一层 核心教材]", failed_prompt)
            self.assertIn("[第二层 学习状态]", failed_prompt)

            agent_session_store.list_progress = empty_progress
            empty_chat = self.client.post(
                "/api/v1/agents/progress-status-agent/chat",
                json=body,
            )
            self.assertEqual(empty_chat.status_code, 200, empty_chat.text)
            empty_prompt = fake.messages[-1]
            self.assertIn(f"阅读状态：{READING_STATUS_EMPTY}", empty_prompt)
            self.assertNotIn(READING_STATUS_UNAVAILABLE, empty_prompt)

            agent_session_store.list_progress = completed_progress
            done_chat = self.client.post(
                "/api/v1/agents/progress-status-agent/chat",
                json=body,
            )
            self.assertEqual(done_chat.status_code, 200, done_chat.text)
            done_prompt = fake.messages[-1]
            self.assertIn("阅读状态：已读完", done_prompt)
            self.assertNotIn(READING_STATUS_EMPTY, done_prompt)
            self.assertNotIn(READING_STATUS_UNAVAILABLE, done_prompt)
        finally:
            agent_session_store.list_progress = original_chat
            main.app.dependency_overrides.pop(get_agent_chat_service, None)
            self.as_user(ADMIN_ID)
            self.client.delete("/api/v1/agents/progress-status-agent")
