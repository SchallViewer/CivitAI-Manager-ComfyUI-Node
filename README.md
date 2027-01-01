# CivitAI Manager for ComfyUI

Use local models with ComfyUI’s built-in loaders. This extension works with the desktop [CivitAI Download Manager](https://github.com/SchallViewer/CivitAI-Download-Manager). Use its **Connection** view to sync checkpoints, LoRA stacks, and supported prompt fields with your open workflow.

![Swapping to WAI-illustrious-SDXL v17.0 in Manager updates ComfyUI’s Load Checkpoint node. Both apps show the same three LoRAs in order and a Dynamic Poses strength of 1.23. Positive prompt edits sync with Manager’s trigger-word controls.](docs/images/manager-comfyui-workflow.png)

## Installation

1. Place this repository in `ComfyUI/custom_nodes/CivitAI-Manager-ComfyUI-Node`. In ComfyUI Portable, `custom_nodes` is inside the inner `ComfyUI` folder.
2. Restart ComfyUI and search for `CivitAI Manager` in the node menu. The extension uses your existing ComfyUI dependencies.

## Local models

ComfyUI searches its `models/` folders and any additional paths you configure. If your downloads are outside `models/`, add their paths to `extra_model_paths.yaml` in the inner `ComfyUI` folder. Replace the example paths below with your folders for each model type, then restart ComfyUI.

```yaml
civitai_downloads:
  checkpoints: 'D:/Models/Checkpoints'
  loras: 'D:/Models/LoRAs'
  vae: 'D:/Models/VAEs'
  embeddings: 'D:/Models/Embeddings'
  controlnet: 'D:/Models/ControlNet'
```

## Nodes

| Node | Workflow use |
| --- | --- |
| Load Checkpoint | Selects a local checkpoint and outputs `MODEL`, `CLIP`, and `VAE`. |
| Load LoRA | Takes `MODEL` and `CLIP`, applies the LoRA with separate strengths, and outputs both modified components. |
| LoRA Stacker | Applies multiple local LoRAs in order and outputs the modified `MODEL` and `CLIP`. |
| Load VAE | Outputs a standalone `VAE` for `VAE Encode` or `VAE Decode`. |
| Encode Prompt with Embedding | Takes `CLIP`, adds the selected embedding to the prompt, and outputs `CONDITIONING`. Connect the output to the positive or negative input, depending on the embedding. |
| Load ControlNet | Outputs a `CONTROL_NET` for a node that applies it to the conditioning. |

Embedding filenames and subfolders must work with ComfyUI’s `embedding:path/file.ext` syntax. If the relative path contains spaces, parentheses, `[`, or `<`, use a compatible path such as `styles/my_embedding.safetensors`. Choose an embedding compatible with the `CLIP` connected to the node.

## LoRA Stacker

1. Search for **CivitAI Manager - LoRA Stacker**. Connect the checkpoint loader’s `MODEL` and `CLIP` outputs to the stacker.
2. Click **Add LoRA** and search by filename or folder. Manager accepts LoRA, DoRA, LoCon and LyCORIS models from ComfyUI's LoRA paths. Each row starts enabled with both strengths at 1.00.
3. Drag **strength_model** and **strength_clip** horizontally between −2 and 2. Click either native float control to type any finite value, including `.4` or `3.75`. Select a different filename to swap a LoRA. Open **Choose action…** to move or remove the row.
4. Connect the stacker’s `MODEL` to the sampler and its `CLIP` to both prompt encoders. Keep the checkpoint’s `VAE` connected as usual.

The workflow stores relative filenames, strengths, order, and bypass states. The stacker skips bypassed rows and rows with both strengths at zero. An empty stack passes both inputs through. Manager controls bypass and shows model previews. You can still edit and run the stack independently in ComfyUI.

## Connect Manager

1. Restart ComfyUI and reload its browser tab after updating the extension. Open the workflow on `localhost` or `127.0.0.1`.
2. Use **CivitAI Manager - Load Checkpoint** and/or **CivitAI Manager - LoRA Stacker**. A stacker also recognizes the standard checkpoint loader directly connected to its model input when no Manager checkpoint loader is present.
3. Run Manager with `run_new_style.bat`. Open **Connection**, enter the ComfyUI port (usually `8188`), and click **Connect**.
4. Check for **Manager · Connected** on the node and **Connected · In sync** in Manager. If several nodes of one type exist, click **Use this node in Manager** on the intended one.
5. Select downloaded versions in Manager or change the nodes in ComfyUI. Save the workflow in ComfyUI to keep edits. Sync never starts a generation.

The open workflow supplies the initial selection. If unsent changes conflict, **Use workflow** loads the workflow selection and **Send local** applies the pending Manager selection. For missing or ambiguous files, check ComfyUI's model paths and subfolders. Bypass unavailable LoRAs in Manager or remove them in ComfyUI.

### Edit trigger words

![Manager highlights trigger words already in the selected prompt in purple. In the example, clicking the gray camera on belt button adds the phrase to the positive prompt and turns the button purple.](docs/images/manager-trigger-words.png)

1. Connect the stacker's `CLIP` output to **CLIP Text Encode** and route its conditioning to **KSampler → positive**.
2. In Manager's **Connection** view, click a library card to open **Model Preview**. The square still adds or removes the model. The arrow hides or restores the preview.
3. Manager selects a single confirmed positive field automatically. Use **Prompt** to choose among multiple or unconfirmed fields. Check the node number before editing an unconfirmed prompt.
4. Click a trigger word to append it. A purple button with white text means the prompt already contains that word. Click again to remove all complete matches. Edits in ComfyUI also update the highlights.

Discovery follows connections in the current graph. It skips known negative and mixed branches, fields supplied by another node, and encoders inside nested subgraphs.

### Connection details

One local Manager and one browser tab share the existing ComfyUI port. Close other tabs containing Manager nodes if the intended tab reports another browser connection. Manager reconnects automatically after interruptions. A missing workflow leaves Manager waiting. A workflow with only one supported target syncs only that target.

The WebSocket route is `/civitai-manager/sync?role=manager` or `?role=browser`. Protocol v1 uses JSON text messages up to 1 MiB. The relay reports peer availability with `status`. The browser publishes `state` with a revision, checkpoint filename and ordered LoRA rows. A null target is unavailable. An empty list clears the stack. The `manualStrengths` flag tells Manager that the node accepts typed values outside the drag range.

While connected, the browser sends the local Manager the text, title, ID and polarity of each eligible prompt in `prompts`. Manager sends a `set` message with the base revision and a request ID for model changes or a single `prompt` edit containing the field ID and replacement text. The browser validates the edit and acknowledges its ID in the new state. A stale or invalid edit returns `error` and the current state. Manager never retries a stale prompt edit automatically. The relay stores no workflow history.

## Testing

Run `pytest -q` for loader and configuration tests. Run `node --test tests/test_prompt_targets.mjs` for prompt discovery. For browser integration tests, set `COMFYUI_TEST_URL` to a disposable local ComfyUI server with this extension and two checkpoint filenames. These tests use Playwright, Chrome, and the Python `websockets` package. They edit a temporary workflow without running inference.

[ComfyUI custom node documentation](https://docs.comfy.org/custom-nodes/backend/lifecycle)
