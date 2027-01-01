import json
import os
import re
import sys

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


class CivitAIManagerLoraStacker:
    CATEGORY = CATEGORY
    DESCRIPTION = "Applies enabled LoRAs from top to bottom, with separate model and CLIP strengths."
    RETURN_TYPES = ("MODEL", "CLIP")
    FUNCTION = "apply_stack"

    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "model": ("MODEL",),
            "clip": ("CLIP",),
            "stack": ("CIVITAI_LORA_STACK", {"default": "[]"}),
        }}

    @staticmethod
    def _active_rows(stack):
        try:
            rows = json.loads(stack)
        except (ValueError, TypeError) as exc:
            raise ValueError("Invalid LoRA stack JSON.") from exc
        if not isinstance(rows, list):
            raise ValueError("Expected a list of LoRAs.")

        active = []
        for index, row in enumerate(rows, 1):
            if not isinstance(row, dict) or not isinstance(row.get("enabled"), bool):
                raise ValueError(f"Invalid LoRA row {index}.")
            if not row["enabled"]:
                continue
            name = row.get("name")
            if not isinstance(name, str) or not name:
                raise ValueError(f"Missing LoRA name in row {index}.")
            for key in ("model", "clip"):
                value = row.get(key)
                if type(value) not in (int, float) or not -sys.float_info.max <= value <= sys.float_info.max:
                    raise ValueError(f"LoRA row {index}: {key} strength must be a finite number.")
            if row["model"] or row["clip"]:
                active.append((index, name, row["model"], row["clip"]))

        if active:
            available = set(folder_paths.get_filename_list("loras"))
            for index, name, _, _ in active:
                if name not in available:
                    raise ValueError(f"LoRA row {index}: {name!r} not found in ComfyUI.")
        return active

    @classmethod
    def VALIDATE_INPUTS(cls, stack):
        try:
            cls._active_rows(stack)
        except ValueError as exc:
            return str(exc)
        return True

    def apply_stack(self, model, clip, stack):
        loader = LoraLoader()
        for _, name, model_strength, clip_strength in self._active_rows(stack):
            model, clip = loader.load_lora(model, clip, name, model_strength, clip_strength)
        return model, clip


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
