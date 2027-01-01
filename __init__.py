"""Register the local CivitAI model loaders and Manager connection with ComfyUI."""

from server import PromptServer

from .model_nodes import (
    CivitAIManagerCheckpointLoader,
    CivitAIManagerControlNetLoader,
    CivitAIManagerEmbeddingPrompt,
    CivitAIManagerLoraLoader,
    CivitAIManagerLoraStacker,
    CivitAIManagerVAELoader,
)
from .sync_bridge import ROUTE, SyncBridge

NODE_CLASS_MAPPINGS = {
    "CivitAIManagerCheckpointLoader": CivitAIManagerCheckpointLoader,
    "CivitAIManagerLoraLoader": CivitAIManagerLoraLoader,
    "CivitAIManagerLoraStacker": CivitAIManagerLoraStacker,
    "CivitAIManagerVAELoader": CivitAIManagerVAELoader,
    "CivitAIManagerEmbeddingPrompt": CivitAIManagerEmbeddingPrompt,
    "CivitAIManagerControlNetLoader": CivitAIManagerControlNetLoader,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "CivitAIManagerCheckpointLoader": "CivitAI Manager - Load Checkpoint",
    "CivitAIManagerLoraLoader": "CivitAI Manager - Load LoRA",
    "CivitAIManagerLoraStacker": "CivitAI Manager - LoRA Stacker",
    "CivitAIManagerVAELoader": "CivitAI Manager - Load VAE",
    "CivitAIManagerEmbeddingPrompt": "CivitAI Manager - Encode Prompt with Embedding",
    "CivitAIManagerControlNetLoader": "CivitAI Manager - Load ControlNet",
}

__all__ = ["NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS"]

# Standalone loaders have no running UI server.
if hasattr(PromptServer, "instance"):
    PromptServer.instance.routes.get(ROUTE)(SyncBridge().handle)
