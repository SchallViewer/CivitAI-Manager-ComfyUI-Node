"""Manual values exceed the drag range and survive a workflow round trip."""


def test_drag_limit_and_typed_strength(graph_page):
    page = graph_page
    page.evaluate("""() => stacker.setManagerStack([
        {name: "test.safetensors", enabled: true, model: 1.99, clip: -1.99}
    ])""")
    page.wait_for_function("stacker.widgets.find(w => w.name === 'clip_1')?.last_y > 0")
    for key, direction in [("model", 1), ("clip", -1)]:
        x, y = page.evaluate("""key => {
            const w = stacker.widgets.find(w => w.name === key + '_1');
            return app.canvas.convertCanvasToOffset([
                stacker.pos[0] + stacker.size[0] / 2, stacker.pos[1] + w.last_y + 10
            ]);
        }""", key)
        page.mouse.move(x, y)
        page.mouse.down()
        page.mouse.move(x + 65 * direction, y, steps=8)
        page.mouse.up()
        assert page.evaluate("key => JSON.parse(stacker.widgets[0].value)[0][key]", key) == direction * 2
        page.mouse.click(x, y)
        page.wait_for_timeout(200)
        page.keyboard.press("Control+a")
        page.keyboard.type(str(direction * 164.25))
        page.keyboard.press("Enter")
        page.wait_for_timeout(150)
        assert page.evaluate("key => JSON.parse(stacker.widgets[0].value)[0][key]", key) == direction * 164.25
    result = page.evaluate("""async () => {
        const {workflow} = await app.graphToPrompt();
        await app.loadGraphData(workflow);
        const restored = app.graph.findNodesByType("CivitAIManagerLoraStacker")[0];
        return restored.widgets.filter(w => w.type === "number").map(w => w.value);
    }""")
    assert result == [164.25, -164.25]
