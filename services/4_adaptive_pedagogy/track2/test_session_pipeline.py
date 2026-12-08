"""Track-2 harness: one test per requested Service-4 function (6) + integrity."""
import session_pipeline as sp


def _record():
    return sp.run_session()


def test_1_bloom_generation_covers_all_levels():
    f = _record()["functions"]["1_bloom_generation"]
    assert set(f["levels_covered"]) == {"REMEMBER", "UNDERSTAND", "APPLY", "ANALYZE", "EVALUATE"}
    assert f["total_mcqs"] >= 10


def test_2_grading_mcq_and_essay():
    r = _record()["functions"]
    assert r["2_grading_mcq"]["graded"] == r["1_bloom_generation"]["total_mcqs"]
    assert 0 < r["2_grading_mcq"]["correct"] < r["2_grading_mcq"]["graded"]  # scripted mix
    assert 0.0 <= r["2_grading_essay_v2"]["percentage"] <= 100.0


def test_3_mastery_tracked_per_concept_and_moves():
    m = _record()["functions"]["3_mastery_per_concept"]
    assert set(m) == {"tok", "emb", "attn"}
    assert all(0.0 <= v["bkt_p_mastery"] <= 1.0 for v in m.values())
    assert m["emb"]["bkt_p_mastery"] > 0.15  # rose above BKT prior after correct answers


def test_4_next_review_scheduled_for_practised_concepts():
    s = _record()["functions"]["4_next_review_scheduling"]
    assert s["tok"] and s["emb"]  # non-empty ISO due dates after practice


def test_5_error_diagnosis_finds_scripted_misconception():
    d = _record()["functions"]["5_error_diagnosis"]
    assert d, "expected at least one diagnosis from the scripted wrong answer"
    assert all(0.0 < x["confidence"] <= 1.0 for x in d)


def test_6_next_session_plan_has_steps():
    p = _record()["functions"]["6_next_session_plan"]
    assert len(p["steps"]) >= 1
    assert all(s["minutes"] > 0 for s in p["steps"])


def test_unified_report_consistent():
    u = _record()["unified_report"]
    assert u["concepts_tracked"] >= 2 and u["recommendations_ar"]
