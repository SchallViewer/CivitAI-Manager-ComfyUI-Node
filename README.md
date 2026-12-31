# CivitAI Manager for ComfyUI

This prototype lets you use local models in ComfyUI workflows through ComfyUI’s model folders and built-in loaders. Integration with the CivitAI Download Manager catalog and metadata is planned for the next stage.

## LoRA path window

Run `python lora_path_window.py` from a terminal to open the standalone Tkinter window. Enter a LoRA path and click **Send** to print it in that terminal.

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
| Load VAE | Outputs a standalone `VAE` for `VAE Encode` or `VAE Decode`. |
| Encode Prompt with Embedding | Takes `CLIP`, adds the selected embedding to the prompt, and outputs `CONDITIONING`. Connect the output to the positive or negative input, depending on the embedding. |
| Load ControlNet | Outputs a `CONTROL_NET` for a node that applies it to the conditioning. |

Embedding filenames and subfolders must work with ComfyUI’s `embedding:path/file.ext` syntax. If the relative path contains spaces, parentheses, `[`, or `<`, use a compatible path such as `styles/my_embedding.safetensors`. Choose an embedding compatible with the `CLIP` connected to the node.

[ComfyUI custom node documentation](https://docs.comfy.org/custom-nodes/backend/lifecycle)
