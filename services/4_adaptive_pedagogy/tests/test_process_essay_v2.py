"""
Conversion proof: PedagogyCoordinator.process_essay_response must grade
with the deterministic EssayEvaluatorV2, not the Gemini-dependent v1
EssayEvaluator — without breaking the EssayFeedback contract.

Proof strategy:
1. Booby-trap the coordinator's v1 evaluator: any call to its
   ``evaluate_answer`` raises. process_essay_response must still succeed.
2. Spy on the v2 evaluator: process_essay_response must call it exactly
   once, and its EssayFeedback.evaluation must equal a direct v2
   evaluation of the same question/answer (deterministic equality).
3. Contract: EssayFeedback fields, BKT mastery movement and the FSRS
   next-review date behave exactly as before the conversion.
"""
import sys
from pathlib import Path

_service_root = Path(__file__).resolve().parent.parent
if str(_service_root) not in sys.path:
    sys.path.insert(0, str(_service_root))

import pytest
from common.contracts import BloomLevel, EssayQuestion, RubricCriterion

from bloom_engine.essay_evaluator_v2 import EssayEvaluatorV2
from pedagogy_coordinator import EssayFeedback, PedagogyCoordinator


@pytest.fixture
def question():
    return EssayQuestion(
        item_id="essay_conv_1",
        concept_id="concept_attention",
        stem="حلّل آلية الانتباه في معالجة اللغات الطبيعية وقارنها بالأساليب التقليدية.",
        bloom_level=BloomLevel.ANALYZE,
        model_answer=(
            "تقوم آلية الانتباه على حساب أوزان تركيز لكل عنصر في التسلسل، "
            "مما يسمح للنموذج بربط المعطيات بالاستنتاجات وتقليل التشوهات في المعالجة."
        ),
        rubric=[
            RubricCriterion(name="الدقة المفاهيمية", description="تعريف آلية الانتباه وأوزان التركيز", max_score=4.0),
            RubricCriterion(name="العمق التحليلي", description="تحليل آلية العمل والمقارنة بالبدائل", max_score=3.0),
            RubricCriterion(name="الاستدلال", description="حجج وأمثلة مدعومة", max_score=3.0),
        ],
        grounding_span_ids=["span_1"],
    )


ANSWER = (
    "تقوم آلية الانتباه على حساب أوزان تركيز لكل عنصر في التسلسل، ولذلك فهي تربط المعطيات بالاستنتاجات مباشرة.\n\n"
    "أولاً، حلّل الباحثون آلية العمل فوجدوا أنها تقلل التشوهات في المعالجة مقارنة بالأساليب التقليدية، "
    "لأن النموذج يركز على العناصر الأكثر صلة بالسياق. ثانياً، قارن بين الانتباه والأساليب التسلسلية القديمة "
    "يُظهر تفوقه في ربط العناصر البعيدة، بينما كانت الأساليب التقليدية تفقد المعلومات الطويلة.\n\n"
    "أخيراً، قيّم النتائج يوضح أن الانتباه حسّن دقة المعالجة، وبالتالي أصبح أساس النماذج الحديثة."
)


class _BoobyTrappedV1:
    """Stand-in for the v1 evaluator: grading through it must never happen."""

    def evaluate_answer(self, *args, **kwargs):
        raise AssertionError("v1 EssayEvaluator.evaluate_answer was called — "
                             "process_essay_response must use v2")


class _SpyV2(EssayEvaluatorV2):
    def __init__(self):
        super().__init__()
        self.calls = 0

    def evaluate(self, question, student_answer):
        self.calls += 1
        return super().evaluate(question, student_answer)


def test_process_essay_response_uses_v2_not_v1(question):
    coord = PedagogyCoordinator()  # no Gemini key, as in production fallback
    coord.essay_eval = _BoobyTrappedV1()
    spy = _SpyV2()
    coord.essay_eval_v2 = spy

    fb = coord.process_essay_response("std_conv", question, ANSWER)

    assert spy.calls == 1, "v2 evaluator must be called exactly once"
    assert isinstance(fb, EssayFeedback)


def test_process_essay_response_matches_direct_v2_result(question):
    coord = PedagogyCoordinator()
    direct = EssayEvaluatorV2().evaluate(question, ANSWER)

    fb = coord.process_essay_response("std_conv", question, ANSWER)

    # Same EssayEvaluationResult contract, same deterministic numbers.
    assert fb.evaluation.score_percentage == direct.score_percentage
    assert fb.evaluation.total_score == direct.total_score
    assert fb.evaluation.max_score == direct.max_score
    assert fb.evaluation.criterion_scores == direct.criterion_scores
    assert fb.evaluation.feedback_text == direct.feedback_text


def test_process_essay_response_is_deterministic(question):
    fb1 = PedagogyCoordinator().process_essay_response("s1", question, ANSWER)
    fb2 = PedagogyCoordinator().process_essay_response("s2", question, ANSWER)
    assert fb1.evaluation.score_percentage == fb2.evaluation.score_percentage


def test_process_essay_response_contract_and_state_update(question):
    coord = PedagogyCoordinator()
    fb = coord.process_essay_response("std_conv", question, ANSWER)
    assert fb.student_id == "std_conv"
    assert fb.concept_id == question.concept_id
    assert fb.item_id == question.item_id
    assert 0.0 <= fb.evaluation.score_percentage <= 100.0
    assert fb.updated_mastery != fb.previous_mastery  # BKT moved
    assert fb.next_review_due is not None             # FSRS rescheduled
    assert fb.mastery_level                             # classification present
