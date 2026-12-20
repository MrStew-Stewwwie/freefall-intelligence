"""Tests for side-effect-free desired-state and semantic target helpers."""

from freefall.brain.verification import (
    DesiredProperty,
    preserved_values_match,
    rank_targets,
    unique_best_target,
    verify_property,
)


def test_exact_editable_target_beats_unrelated_text():
    elements = [
        {"n": 1, "role": "AXStaticText", "title": "Start time", "value": "3:00 PM"},
        {"n": 2, "role": "AXTextField", "title": "Title", "value": "Project sync"},
        {"n": 3, "role": "AXTextField", "title": "Start time", "value": "3:00 PM"},
    ]
    ranked = rank_targets(elements, target="Start time", property_name="time")
    assert [m.element["n"] for m in ranked] == [3]
    assert unique_best_target(ranked).element["n"] == 3


def test_disabled_and_explicitly_noneditable_controls_are_excluded():
    elements = [
        {"n": 1, "role": "AXTextField", "title": "Start time", "enabled": False},
        {"n": 2, "role": "AXTextField", "title": "Start time", "editable": False},
    ]
    assert rank_targets(elements, target="Start time", property_name="time") == []


def test_ambiguous_equal_targets_are_not_auto_selected():
    elements = [
        {"n": 1, "role": "AXTextField", "title": "Start time"},
        {"n": 2, "role": "AXTextField", "title": "Start time"},
    ]
    assert unique_best_target(rank_targets(elements, target="Start time", property_name="time")) is None


def test_weak_partial_match_does_not_meet_default_confidence():
    elements = [{"n": 1, "role": "AXTextField", "title": "Time"}]
    assert unique_best_target(rank_targets(elements, target="Start time", property_name="time")) is None


def test_property_label_can_disambiguate_candidate():
    elements = [
        {"n": 1, "role": "AXTextField", "title": "Meeting"},
        {"n": 2, "role": "AXTextField", "title": "Start time"},
    ]
    ranked = rank_targets(elements, target="Start time", property_name="time")
    assert unique_best_target(ranked).element["n"] == 2


def test_verification_requires_readback_and_exact_normalized_value():
    assert verify_property("4:00 PM", "  4:00   pm ").verified
    assert not verify_property("4:00 PM", "3:00 PM").verified
    assert not verify_property("4:00 PM", None).verified


def test_preserved_fields_detect_unintended_title_change():
    before = {"title": "Project sync", "start": "3:00 PM", "attendees": ["A", "B"]}
    good = {"title": "Project sync", "start": "4:00 PM", "attendees": ["A", "B"]}
    bad = {"title": "4:00 PM", "start": "3:00 PM", "attendees": ["A", "B"]}
    assert preserved_values_match(before, good, ("title", "attendees"))
    assert not preserved_values_match(before, bad, ("title", "attendees"))


def test_desired_property_is_an_immutable_description():
    plan = DesiredProperty("weekly review", "start time", "4:00 PM", ("title", "attendees"))
    assert plan.expected_value == "4:00 PM"
    assert plan.preserve == ("title", "attendees")


def test_element_table_retains_noneditable_metadata():
    from freefall.elements import parse_table

    table = parse_table({
        "table": "t1",
        "frame_seq": 1,
        "frame": [100, 100],
        "elements": [
            {"n": 1, "role": "AXTextField", "title": "Start time", "x": 1, "y": 1, "w": 20, "h": 10, "editable": False}
        ],
    })
    assert table.get(1)["editable"] is False
    assert "(not editable)" in table.lines()[0]
