# LFM3-1.7B on Mac

LFM3 can be run independently of Bonsai 2 from this folder. This setup uses
Liquid AI's official Q4_K_M GGUF and a private llama.cpp b12017 build. It does
not modify the existing Homebrew llama.cpp or Ollama installation.

## Start a chat

```sh
cd /Users/YOU/Desktop/Void/LFM3
./chat.sh
```

For a one-shot prompt:

```sh
./chat.sh -p '質問を書く'
```

The default context limit is 8192 tokens and the output limit is 1024 tokens.
Override them with `LFM3_CTX_SIZE` and `LFM3_MAX_TOKENS` if needed.

## Start a local API

```sh
cd /Users/YOU/Desktop/Void/LFM3
./server.sh
```

The OpenAI-compatible endpoint is `http://127.0.0.1:8082/v1/chat/completions`.
The server binds only to the local Mac and does not enable llama.cpp's built-in
file or shell tools. Reasoning is disabled in the API server's default
configuration, so the response contains the answer without a separate
`reasoning_content` field. Stop the server with `Ctrl-C`.

Example request from another terminal:

```sh
curl http://127.0.0.1:8082/v1/chat/completions \
  -H 'Content-Type: application/json' \
  -d '{"model":"LFM3-1.7B","messages":[{"role":"user","content":"質問を書く"}],"max_tokens":512}'
```

## Installed artifacts

- Model: `LiquidAI/LFM3-1.7B-GGUF`, `LFM3-1.7B-Q4_K_M.gguf`
- HF revision: `bad5729bba61d076fff20d2548e62526665af215`
- Model size: 1,099,627,808 bytes
- Model SHA-256: `3793e1e6e2266919d6e015287221b41100175a98eddaba92e111aed3b05c93c4`
- Runtime: llama.cpp build 12017 (`5047748f1`), Apple Silicon Metal build
- Runtime archive SHA-256: `4cfa51501cc3c602b404f43682e713405b4b946847876c5081d0a3f93ff26914`
- License and model card: https://huggingface.co/LiquidAI/LFM3-1.7B (the model is not included here).

## Verification and limits

- On this 24 GiB Mac, the model loaded with Metal and answered `2` to `1+1=?`
  with a 128-token generation limit. The first 16-token attempt ended during
  the model's thinking text, so it did not produce a final answer.
- The CLI and API server are separate from the Bonsai 2 MLX commands. Running
  both models resident at the same time has not been measured.
- Liquid AI describes LFM3-1.7B as suitable for local agents and tool calling,
  but does not recommend it for agentic coding or complex multi-step reasoning.
  This standalone setup does not connect it to SecondWind's Verifier.
- The official LFM3 MLX card currently says mlx-lm support is in progress, so
  this installation uses GGUF/llama.cpp instead.
