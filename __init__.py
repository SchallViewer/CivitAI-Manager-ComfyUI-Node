"""Register the local CivitAI model loaders with ComfyUI."""

from .model_nodes import (
    CivitAIManagerCheckpointLoader,
    CivitAIManagerControlNetLoader,
    CivitAIManagerEmbeddingPrompt,
    CivitAIManagerLoraLoader,
    CivitAIManagerVAELoader,
)


NODE_CLASS_MAPPINGS = {
    "CivitAIManagerCheckpointLoader": CivitAIManagerCheckpointLoader,
    "CivitAIManagerLoraLoader": CivitAIManagerLoraLoader,
    "CivitAIManagerVAELoader": CivitAIManagerVAELoader,
    "CivitAIManagerEmbeddingPrompt": CivitAIManagerEmbeddingPrompt,
    "CivitAIManagerControlNetLoader": CivitAIManagerControlNetLoader,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "CivitAIManagerCheckpointLoader": "CivitAI Manager - Load Checkpoint",
    "CivitAIManagerLoraLoader": "CivitAI Manager - Load LoRA",
    "CivitAIManagerVAELoader": "CivitAI Manager - Load VAE",
    "CivitAIManagerEmbeddingPrompt": "CivitAI Manager - Encode Prompt with Embedding",
    "CivitAIManagerControlNetLoader": "CivitAI Manager - Load ControlNet",
}

__all__ = ["NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS"]
