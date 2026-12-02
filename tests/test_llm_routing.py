from processlens import llm_routing as LR


def test_rules_are_sandboxed_and_checked():
    rules, refused = LR.compile_rules([
        {"when": "km == 'KM1'", "team": "T1", "sure": 0.9},
        {"when": "__import__('os').system('echo hi')", "team": "T1", "sure": 1},
        {"when": "km == 'KM2'", "team": "NOT_A_TEAM", "sure": 1},
    ], {"T1", "T2", "OTHER"})
    assert len(rules) == 1 and refused == 2
    assert LR.predict(rules, {"km": "KM1"}, "sure") == ("T1", 0.9)
    assert LR.predict(rules, {"km": "KM9"}, "sure") == (None, 0.0)
