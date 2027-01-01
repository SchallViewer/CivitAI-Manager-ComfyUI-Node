"""Changing the first strength must not discard the click on the second."""


def test_clicking_clip_after_editing_model_preserves_focus(graph_page):
    page = graph_page
    page.evaluate("""() => stacker.setManagerStack([
        {name: "test.safetensors", enabled: true, model: 1, clip: 1}
    ])""")
    page.wait_for_function("stacker.widgets.find(w => w.name === 'clip_1')?.last_y > 0")
    for key, distance in [("model_1", -35), ("clip_1", 35)]:
        x, y = page.evaluate("""key => {
            const w = stacker.widgets.find(w => w.name === key);
            if (w.type !== "number") throw new Error("Expected a native draggable number");
            return app.canvas.convertCanvasToOffset([
                stacker.pos[0] + stacker.size[0] / 2, stacker.pos[1] + w.last_y + 10
            ]);
        }""", key)
        page.mouse.move(x, y)
        page.mouse.down()
        page.mouse.move(x + distance, y, steps=7)
        page.mouse.up()
    row = page.evaluate("JSON.parse(stacker.widgets[0].value)[0]")
    assert 0 < row["model"] < 1
    assert 1 < row["clip"] <= 2
