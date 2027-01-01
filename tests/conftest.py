"""Fixtures for a disposable ComfyUI server with this project loaded."""

import os

import pytest


@pytest.fixture
def graph_page():
    url = os.getenv("COMFYUI_TEST_URL")
    if not url:
        pytest.skip("Set COMFYUI_TEST_URL to an isolated ComfyUI test server")
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome")
        page = browser.new_page()
        page.goto(url)
        page.wait_for_function(
            "window.app?.graph && !!window.LiteGraph?.registered_node_types?.CivitAIManagerLoraStacker"
        )
        page.keyboard.press("Escape")
        page.evaluate("""() => {
            app.graph.clear();
            window.stacker = LiteGraph.createNode("CivitAIManagerLoraStacker");
            stacker.pos = [450, 200];
            app.graph.add(stacker);
            app.canvas.ds.scale = 1;
            app.canvas.ds.offset = [0, 0];
            app.canvas.setDirty(true, true);
        }""")
        yield page
        browser.close()
