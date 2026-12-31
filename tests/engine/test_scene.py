from app.features.engine import scene


def test_shapes_in_reads_sizes_from_words() -> None:
    shapes = scene.shapes_in(
        "A square stage has sides of 24 m. A square carpet with sides of 17 m is laid in the middle."
    )
    assert [(s["w"], s["h"], s["name"], s["unit"]) for s in shapes] == [
        (24, 24, "stage", "m"),
        (17, 17, "carpet", "m"),
    ]
    rects = scene.shapes_in("A garden 10 m by 8 m.")
    assert rects == [{"w": 10, "h": 8, "name": "garden", "unit": "m"}]


def test_scene_of_draws_the_inner_shape_and_never_the_answer() -> None:
    got = scene.scene_of(
        "A square stage has sides of 24 m. A square carpet with sides of 17 m is laid in the middle.",
        "How many square metres are not covered?",
    )
    assert got == {
        "concept": "area_scene",
        "outer": [24, 24],
        "inner": [17, 17],
        "outer_name": "stage",
        "inner_name": "carpet",
        "unit": "m",
        "place": "middle",
        "shade": "outer",
    }
    assert "287" not in str(got)


def test_scene_of_refuses_what_it_cannot_draw() -> None:
    assert scene.scene_of("A square stage has sides of 24 m.") is None
    assert scene.scene_of("A floor 10 m by 2 m. A mat 8 m by 5 m.") is None


def test_from_gpt() -> None:
    got = scene.from_gpt({"outer": [10, 8], "inner": [4.5, 2], "place": "corner", "unit": "m"})
    assert got and got["outer"] == [10, 8] and got["inner"] == [4.5, 2]
    assert got["place"] == "corner" and got["shade"] == "outer" and got["outer_name"] == "big shape"
    assert scene.from_gpt({"outer": [4, 4], "inner": [5, 1]}) is None
    assert scene.from_gpt({"outer": [4], "inner": [1, 1]}) is None
    assert scene.from_gpt({}) is None
