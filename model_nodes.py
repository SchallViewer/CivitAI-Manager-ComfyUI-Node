import os
import re

import folder_paths
from nodes import (
    CLIPTextEncode,
    CheckpointLoaderSimple,
    ControlNetLoader,
    LoraLoader,
    VAELoader,
)


CATEGORY = "CivitAI Manager"


class CivitAIManagerCheckpointLoader(CheckpointLoaderSimple):
    CATEGORY = CATEGORY


class CivitAIManagerLoraLoader(LoraLoader):
    CATEGORY = CATEGORY


class CivitAIManagerVAELoader(VAELoader):
    CATEGORY = CATEGORY


class CivitAIManagerControlNetLoader(ControlNetLoader):
    CATEGORY = CATEGORY


class CivitAIManagerEmbeddingPrompt(CLIPTextEncode):
    CATEGORY = CATEGORY
    DESCRIPTION = "Encodes the prompt with a selected textual inversion embedding."

    @classmethod
    def INPUT_TYPES(cls):
        inputs = super().INPUT_TYPES()
        inputs["required"]["embedding_name"] = (
            folder_paths.get_filename_list("embeddings"),
            {"tooltip": "The embedding to append to the prompt."},
        )
        return inputs

    def encode(self, clip, text, embedding_name):
        if folder_paths.get_full_path("embeddings", embedding_name) is None:
            raise FileNotFoundError(f"Embedding not found in ComfyUI: {embedding_name!r}")

        # The native prompt tokenizer splits embedding references on whitespace
        # and treats brackets, angle brackets and parentheses as prompt syntax.
        reference = embedding_name.replace(os.sep, "/")
        if re.search(r"[\s()\[<]", reference):
            raise ValueError(
                f"ComfyUI cannot use {embedding_name!r} as an embedding reference. "
                "Rename the file or its subfolders to remove spaces and prompt syntax."
            )

        prompt = f"{text.rstrip()} embedding:{reference}".lstrip()
        return super().encode(clip, prompt)
