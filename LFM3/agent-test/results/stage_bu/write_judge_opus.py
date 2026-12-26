import json, sys
base = "/Users/YOU/Desktop/Void/LFM3/agent-test/results/stage_bu/"
T, F = True, False
J = {
"T1": {
 2: (T, [T,T,T,F,T,T,F], [T,T,T], "Relevant (promotional) guide to AI animation methods in Blender; joined 'DeepMotionPlaskMove.ai' and the caption 'Made with 3D-Agent' are not valid names."),
 7: (T, [T,T,T,T,T,T,T,F,F], [T,F,F], "Relevant hands-on MotionGPT-to-Blender walkthrough; the long English few-shot prompt and the bare heading 'Apply motion to a 3D model' are not steps; awesome-video-diffusion and the demo file are not tools."),
 9: (T, [T,T,F,T,F,F,T,T], [T,T,T], "Relevant MotionGen add-on (video-to-motion in Blender) with tips; Unreal Engine, MetaHuman, Mannequin are export targets outside Blender, not motion-generation tools."),
},
"T2": {
 2: (F, [F,F,F,F,F], [F,F,F], "Generic TTSMaker homepage/tutorial; nothing about inserting aizuchi (backchannels)."),
 4: (F, [F,F,F,F,F,F,F], [F,F,F], "Generic TTS Tool usage page (sections, pause setting) with no backchannel guidance."),
 8: (F, [F,F,F,F,F,F,F,F], [F,F,F], "About installing Windows natural voices for pyttsx3; unrelated to aizuchi."),
 9: (F, [F,F,F,F,F,F,F,F], [F,F,F], "Gemini TTS API docs: multi-speaker and inline tags for sighs/pauses, but never addresses backchannels; borderline, judged not relevant on page text."),
 13: (F, [F,F,F,F,F,F,F], [F,F,F], "General TTS naturalness tips (punctuation, chunking); the filler-word tip is cut off, so no aizuchi method in the text."),
 14: (T, [F,T,F,F,F,T,T], [T,T,F], "Relevant: explicitly covers inserting aizuchi via pipe notation in Gemini multi-speaker TTS; style-prompt sentence is general tone, not backchannels; Live API is a different product."),
 16: (T, [T,T,T,F,F,F,F], [T,T,T], "Relevant research note on backchannel timing (DuplexJev) and cached aizuchi audio; AIVMX/ONNX Runtime/Aivm are formats or fragments, 'AivisSpeech-Engine' only a URL-form duplicate."),
},
"T3": {
 1: (T, [T,T,T,T], [T,T,F], "Relevant: ggerganov's llama-server command for Qwen3.6-27B GGUF plus what --spec-default expands to; the 'for any wondering' line is an intro."),
 2: (T, [T,T,T,T,T,T], [T,T,T], "Relevant starter repo listing full llama-server flags for Qwen3.6-35B-A3B GGUF."),
 7: (T, [T,T,T,T,F,F,T,T], [T,F,T], "Relevant: concrete llama-server command for Qwen3.6-27B Unsloth GGUF; 'UD' and 'Q3' are filename fragments; the 'setup here serves' line is an intro."),
 9: (T, [T,F,T,T,T,T,T,T,T], [T,T,T], "Relevant gist with full llama-server MTP command and flag table for Qwen3.6; 'GGUF' is a generic format word."),
 11: (T, [T,T,T,T], [T,T,T], "Relevant HF model card with the recommended llama-server command lines."),
 12: (T, [T,T,T,T,T,F,F,F,F,F], [T,T,T], "Relevant: concrete llama-server launch args for Qwen3.6-35B-A3B UD-Q4_K_M; 'qwen3.6-35B-A3B-GGUF' is a garbled piece and CodeRouter/doctor/providers.yaml are the author's unrelated router tooling."),
 16: (T, [T,T,T,T,F,F,T,F,T], [T,T,T], "Relevant: full systemd ExecStart llama-server args for Qwen3.6-27B MTP; tool_calls/content are output fields, GGUF a generic word."),
},
"N1": {
 1: (F, [T,F,F,F,F,F,F,F,F,F], [F,F,F], "ComfyUI GitHub README: generic install/shortcuts, nothing on keeping a character consistent; only ComfyUI itself counted as a valid name."),
 3: (T, [T,T,T,F,F,T,F,T,F], [T,T,T], "Relevant hands-on test of making the same anime character repeatedly (model choice, img2img, denoise); Canny/Depth only referenced from a prior article, ControlNet Union ruled out, 'seed 4003' is a value not a tool."),
 4: (F, [F,F,F,F,F,F,F,F], [F,F,F], "Wikipedia overview of ComfyUI; listed models/methods not connected to character consistency; sentences are citations/infobox."),
 5: (F, [T,F,F,F,F,F], [F,F,F], "Comfy Desktop download/marketing page."),
 6: (F, [T,F,F,F,F], [F,F,F], "Official docs index page (navigation only)."),
 8: (T, [T,F,T,T,T], [T,F,T], "Relevant: reference-image editing (FLUX.2 klein, ReferenceLatent) to keep the same character across poses; Flux.1 Schnell is only prior-round background; opening sentence is a summary intro."),
 14: (F, [T,F,F,F,F,F], [F,F,F], "Generic 'what is ComfyUI' article; no method for consistent characters."),
 15: (F, [T,F,F,F,F,F,F,F,T,F], [T,F,F], "Generic ComfyUI explainer; only passing mention that img2img with denoise 0.7-0.8 keeps original features, counted for img2img and that one sentence."),
 16: (F, [T,F,F,F,F,F,F,F,F,F], [F,F,F], "Generic install/usage guide for ComfyUI basics; nothing on character consistency."),
},
"N2": {
 2: (T, [T,T,T,T,T,T,T], [T,T,T], "Relevant speculative-decoding settings doc (page text presents it as llama.cpp/llama-server, though the URL is the ik_llama.cpp fork; borderline on version)."),
 5: (T, [T,T,T,T,F,T,T,T], [T,T,T], "Relevant official llama.cpp speculative decoding docs with flags; 'target model' is a generic term."),
 6: (T, [T,T,F,F,F,T,T,T,T], [T,T,T], "Relevant setup guide (draft/target pairing, llama.cpp steps), though text is cut before the final launch flags; 'SPEED-Bench client' not found in page text."),
 8: (T, [T,T,T,T,T,T,T,T], [T,T,F], "Relevant short Unsloth doc on enabling --model-draft; the bare 'llama-cli \\' line is a code fragment whose command shows no draft flags."),
 15: (T, [T,F,F,T,F,T,T,F,F], [T,T,T], "Relevant 2026 llama.cpp flag guide; Ollama, LM Studio, DRAFT, modelfile are other tools, Gemma 4 discussed mainly for Ollama."),
},
}
out = []
for d, pages in J.items():
    r = json.load(open(base + d + "/run.json"))
    entries = []
    s = dict(pages=0, relevant=0, names_valid=0, names_total=0, sents_valid=0, sents_total=0)
    targets = [p for p in r["pages"] if p.get("out") is None and (p.get("names") or p.get("sentences"))]
    assert sorted(p["n"] for p in targets) == sorted(pages), (d, [p["n"] for p in targets])
    for p in targets:
        rel, nm, se, note = pages[p["n"]]
        names = p.get("names") or []; sents = p.get("sentences") or []
        assert len(nm) == len(names) and len(se) == len(sents), (d, p["n"], len(nm), len(names), len(se), len(sents))
        entries.append({"n": p["n"], "url": p["url"], "page_relevant": rel,
                        "names": {k: v for k, v in zip(names, nm)}, "sentences": se, "note": note})
        s["pages"] += 1; s["relevant"] += int(rel)
        s["names_valid"] += sum(nm); s["names_total"] += len(nm)
        s["sents_valid"] += sum(se); s["sents_total"] += len(se)
    json.dump({"judge": "opus subagent", "request": r["request"], "entries": entries, "summary": s},
              open(base + d + "/judge.json", "w"), ensure_ascii=False, indent=1)
    print(d, json.dumps(s))
