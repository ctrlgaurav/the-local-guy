---
description: Get an Unsloth model into Ollama, from Hugging Face or from your own fine-tune
argument-hint: <hf repo, gguf path, or model idea>
---
Get an Unsloth model running in Ollama for: $ARGUMENTS

- **Published Unsloth GGUF** (huggingface.co/unsloth): pull it with `local_pull` as `hf.co/unsloth/<Repo>-GGUF:<quant>`. Pick the quant by VRAM: Q4_K_M by default, Q8_0 if memory allows, UD-Q2_K_XL / IQ quants for tight memory.
- **Your own Unsloth fine-tune:** in the training notebook export with `model.save_pretrained_gguf("out", tokenizer, quantization_method="q4_k_m")` (or `push_to_hub_gguf` and then pull from `hf.co/<user>/<repo>`). Unsloth writes a `Modelfile` next to the GGUF; then run `ollama create <name> -f out/Modelfile`. If there is no Modelfile, write one with `FROM ./<file>.gguf` and the model's chat TEMPLATE.

Finish by running `local_models` and a short `local_ask` against the new model.
