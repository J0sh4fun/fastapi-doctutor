"""Pinned Qwen models for the Gradio and ZeroGPU runtime."""

from pathlib import Path

from langchain_core.messages import AIMessage, BaseMessage

from .rag import ModelAnswer, PYTHON_EXAMPLE, QUERY_INSTRUCTION

EMBEDDING_REPO = "Qwen/Qwen3-Embedding-0.6B"
EMBEDDING_REVISION = "97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3"
CHAT_REPO = "Qwen/Qwen3-4B-Instruct-2507"
CHAT_REVISION = "cdbee75f17c01a7cc42f958dc650907174af0554"
EMBEDDING_TOKENS = 1024
EMBEDDING_DTYPE = "bfloat16"
CHAT_INPUT_TOKENS = 6144
CHAT_OUTPUT_TOKENS = 550


def _tokenizer_data(tokenizer):
    """Adapt the Transformers 5 tokenizer to the enforcer's public token API."""
    from lmformatenforcer import TokenEnforcerTokenizerData

    regular = sorted(set(tokenizer.get_vocab().values()) - set(tokenizer.all_special_ids))
    prefix = tokenizer.encode("0", add_special_tokens=False)[0]
    tokens = tokenizer.batch_decode([[value] for value in regular], clean_up_tokenization_spaces=False)
    with_prefix = tokenizer.batch_decode([[prefix, value] for value in regular], clean_up_tokenization_spaces=False)
    entries = [(value, after[1:], len(after[1:]) > len(alone)) for value, after, alone in zip(regular, with_prefix, tokens, strict=True)]

    def decode(values):
        return tokenizer.decode(values, clean_up_tokenization_spaces=False).rstrip("\ufffd")

    return TokenEnforcerTokenizerData(entries, decode, tokenizer.eos_token_id, False, len(tokenizer))


class QwenEncoder:
    def __init__(self, device: str, *, cache_dir: Path | None = None, offline: bool = False):
        import torch
        from transformers import AutoModel, AutoTokenizer

        self.torch = torch
        self.device = device
        options = {"revision": EMBEDDING_REVISION, "cache_dir": cache_dir, "local_files_only": offline}
        self.tokenizer = AutoTokenizer.from_pretrained(EMBEDDING_REPO, padding_side="left", **options)
        self.model = AutoModel.from_pretrained(
            EMBEDDING_REPO, dtype=getattr(torch, EMBEDDING_DTYPE), **options
        ).to(device).eval()

    def _encode(self, texts: list[str]):
        with self.torch.inference_mode():
            tokens = self.tokenizer(
                texts, padding=True, truncation=True, max_length=EMBEDDING_TOKENS, return_tensors="pt",
            ).to(self.device)
            outputs = self.model(**tokens).last_hidden_state[:, -1].float()
            return self.torch.nn.functional.normalize(outputs, dim=1).cpu().numpy()

    def documents(self, passages: list[str]):
        return self._encode([PYTHON_EXAMPLE.sub("", text) for text in passages])

    def query(self, text: str):
        return self.queries([text])[0]

    def queries(self, texts: list[str]):
        return self._encode([f"Instruct: {QUERY_INSTRUCTION}\nQuery: {text}" for text in texts])


class QwenChat:
    def __init__(self, device: str, *, cache_dir: Path | None = None, offline: bool = False):
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer

        self.torch = torch
        self.device = device
        options = {"revision": CHAT_REVISION, "cache_dir": cache_dir, "local_files_only": offline}
        self.tokenizer = AutoTokenizer.from_pretrained(CHAT_REPO, **options)
        self.tokenizer_data = _tokenizer_data(self.tokenizer)
        self.schema = ModelAnswer.model_json_schema() | {"additionalProperties": False}
        self.model = AutoModelForCausalLM.from_pretrained(
            CHAT_REPO, dtype=torch.bfloat16, **options,
        ).to(device).eval()

    def invoke(self, messages: list[BaseMessage]) -> AIMessage:
        from lmformatenforcer import JsonSchemaParser, TokenEnforcer

        roles = {"human": "user", "ai": "assistant", "system": "system"}
        prompt = [{"role": roles[message.type], "content": message.content} for message in messages]
        with self.torch.inference_mode():
            inputs = self.tokenizer.apply_chat_template(
                prompt, tokenize=True, add_generation_prompt=True, return_dict=True, return_tensors="pt",
            ).to(self.device)
            length = inputs.input_ids.shape[1]
            if length > CHAT_INPUT_TOKENS:
                raise ValueError("Ngữ cảnh vượt giới hạn. Hãy thu hẹp câu hỏi hoặc chọn chủ đề.")
            enforcer = TokenEnforcer(self.tokenizer_data, JsonSchemaParser(self.schema))

            def allowed_tokens(_, ids):
                return enforcer.get_allowed_tokens(ids.tolist()).allowed_tokens

            output = self.model.generate(
                **inputs, max_new_tokens=CHAT_OUTPUT_TOKENS, do_sample=False, prefix_allowed_tokens_fn=allowed_tokens,
            )
            generated = output[0, length:]
            text = self.tokenizer.decode(generated, skip_special_tokens=True)
        return AIMessage(content=text, response_metadata={
            "done_reason": "length" if len(generated) == CHAT_OUTPUT_TOKENS else "stop",
        })
