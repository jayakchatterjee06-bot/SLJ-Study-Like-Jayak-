"""The session memory: what was said and shown."""

from app.features.engine.memory import Memory, nums, step_index, words


def _filled() -> Memory:
    m = Memory()
    m.record(
        "",
        {
            "lesson": {
                "stage": "intro",
                "problem": {"story": "A stage carpet is 9 m wide", "question": "How many tiles?"},
            }
        },
        snapshot={"p": 1},
    )
    m.record(
        "example with three negatives",
        {
            "lesson": {
                "stage": "example",
                "board": {"lines": ["**−2 + −3 + −4**", "= −5 + −4", "= **−9**"]},
            }
        },
    )
    m.record(
        "show a list",
        {"lesson": {"stage": "explain", "board": {"lines": ["Squares: 1, 4, 9, 16", "25, 36"]}}},
    )
    m.record(
        "hi", {"chat": {"say": "Squares can never end in 7, because no digit squared ends in 7."}}
    )
    return m


def test_memory_finds_things_by_name_number_and_order() -> None:
    m = _filled()
    carpet = m.find("the carpet problem")
    assert carpet and carpet["kind"] == "problem" and carpet["snapshot"] == {"p": 1}
    negatives = m.find("the one with three negatives")
    assert negatives and "−2" in negatives["title"]
    first = m.find("the first example")
    assert first and first["lines"][0].startswith("**−2")
    that = m.find("that list")
    assert that and that["lines"][0].startswith("Squares")
    said = m.said_about("you said squares can't end in 7, why?")
    assert said and "never end in 7" in said["say"]
    b = m.board_for_step("why was the second step in the example with negatives like that")
    assert b and b["lines"][1] == "= −5 + −4"


def test_nothing_matching_gives_none() -> None:
    assert Memory().find("that example") is None
    m = _filled()
    assert m.find("the zebra and the volcano") is None
    assert m.said_about("zebra volcano") is None
    assert m.find("the sixth example") is None


def test_record_kinds_and_limit() -> None:
    m = Memory()
    m.record("v", {"stage": "video", "video": {"captions": ["one", "two", "three"]}})
    m.record("c", {"stage": "play", "canvas": {"title": "Tiles"}})
    m.record("a", {"stage": "other", "say": "Well done"})
    m.record("nothing", {})
    assert [(x["kind"], x["title"]) for x in m.items] == [
        ("video", "one two"),
        ("picture", "Tiles"),
        ("answer", "Well done"),
    ]
    assert m.turn == 4
    for i in range(70):
        m.record("q", {"chat": {"say": f"line {i}"}})
    assert len(m.items) == 60


def test_step_index_words_and_nums() -> None:
    assert step_index("why is the second step", 3) == 1
    assert step_index("last line?", 3) == 2
    assert step_index("step 3", 3) == 2
    assert step_index("why", 3) is None
    assert words("The **carpets** are here") == {"carpets", "carpet"}
    assert nums("−2 and 3.5") == {"-2", "3.5"}
