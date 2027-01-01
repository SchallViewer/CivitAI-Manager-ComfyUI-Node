import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest


@pytest.fixture
def stacker(monkeypatch):
    load = Mock(side_effect=lambda model, clip, name, m, c: (model + [m], clip + [c]))
    nodes = SimpleNamespace(
        LoraLoader=type("Loader", (), {"load_lora": load}),
        CheckpointLoaderSimple=object, ControlNetLoader=object,
        VAELoader=object, CLIPTextEncode=object,
    )
    paths = SimpleNamespace(get_filename_list=lambda category: ["a.safetensors", "b.safetensors"])
    monkeypatch.setitem(sys.modules, "nodes", nodes)
    monkeypatch.setitem(sys.modules, "folder_paths", paths)
    source = Path(__file__).resolve().parents[1] / "model_nodes.py"
    spec = importlib.util.spec_from_file_location("model_nodes", source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.CivitAIManagerLoraStacker(), load


def row(name="a.safetensors", model=1, clip=1, enabled=True):
    return dict(name=name, model=model, clip=clip, enabled=enabled)


def test_stack_chains_outputs_in_order_with_separate_strengths(stacker):
    node, load = stacker
    stack = json.dumps([
        row("b.safetensors", 0.75, -0.5),
        row("removed.safetensors", enabled=False),
        row("a.safetensors", 0, 2),
    ])
    assert node.VALIDATE_INPUTS(stack) is True
    assert node.apply_stack([], [], stack) == ([0.75, 0], [-0.5, 2])
    assert [call.args[2] for call in load.call_args_list] == ["b.safetensors", "a.safetensors"]


@pytest.mark.parametrize("rows", [[], [row(enabled=False)], [row(model=0, clip=0)]])
def test_inactive_stack_passes_through(stacker, rows):
    node, load = stacker
    model, clip = object(), object()
    assert node.apply_stack(model, clip, json.dumps(rows)) == (model, clip)
    load.assert_not_called()


@pytest.mark.parametrize("bad", [
    row("../outside.safetensors"), row(model=float("inf")), row(clip=-float("inf")), row(model=True),
    row(clip=float("nan")), row(enabled="false"), None,
])
def test_invalid_row_rejected_before_loading(stacker, bad):
    node, load = stacker
    stack = json.dumps([row(), bad])
    assert "row 2" in node.VALIDATE_INPUTS(stack)
    with pytest.raises(ValueError, match="row 2"):
        node.apply_stack([], [], stack)
    load.assert_not_called()


@pytest.mark.parametrize("stack", ["{", "null", "{}", "false"])
def test_invalid_stack_rejected(stacker, stack):
    node, _ = stacker
    assert isinstance(node.VALIDATE_INPUTS(stack), str)


def test_manually_entered_strengths_reach_native_loader(stacker):
    node, _ = stacker
    stack = json.dumps([row(model=2.01, clip=-3), row(model=-120.5, clip=101)])
    assert node.VALIDATE_INPUTS(stack) is True
    assert node.apply_stack([], [], stack) == ([2.01, -120.5], [-3, 101])
