import json,sys
base=sys.argv[1]
J={
"T1":{2:([1,1,1],"Video-to-mocap description counted as a concrete method."),
      7:([1,1,0],"The third sentence is a garbled example prompt, not a step."),
      9:([1,1,1],"Tool feature description (auto jitter removal, keyframe reduction) counted as a concrete tool/setting.")},
"T2":{2:([0,0,0],"Generic TTSMaker usage steps, nothing about backchannels or natural insertion."),
      4:([0,0,0],"Section pause setting is generic TTS control, not about inserting backchannels."),
      8:([0,0,0],"About installing Microsoft natural voices, another topic."),
      9:([1,1,1],"Sentences 2-3 are fragments of the inline-tag example, counted as part of the concrete method."),
      13:([0,0,0],"Punctuation and chunking are general naturalness tips, not backchannel insertion; third is narrative."),
      14:([1,0,1],"Whole-script style prompt judged as tone control, not a way to insert backchannels."),
      16:([1,1,1],"Outputting 'un' as a backchannel within the parallel design counted as a concrete step.")},
"T3":{1:([1,1,0],"Third sentence is only a lead-in to the explanation."),
      2:([1,1,1],"The start.sh setup instruction counted as a concrete configuration step."),
      7:([0,1,0],"Intro sentence and the bare llama-server binary line carry no arguments."),
      9:([1,1,1],"The MTP-GGUF requirement counted as a concrete setting constraint."),
      11:([1,1,0],"Third is a heading."),
      12:([1,0,1],"Architecture-diagram node label judged as description, not an argument example."),
      16:([0,1,1],"Bare ExecStart binary line carries no arguments.")},
"N1":{1:([0,0,0],"Generic keyboard shortcuts, not about character consistency."),
      3:([1,1,1],"Denoise schedule explanation counted as a concrete setting insight used in the consistency experiment."),
      4:([0,0,0],"Wikipedia edit-link residue."),
      5:([0,0,0],"Product marketing text."),
      6:([0,0,0],"Documentation navigation links."),
      8:([1,1,1],"The pose sentence is part of the reference-image instruction example, counted true."),
      14:([0,0,1],"Restoring settings from a dropped PNG counted as a reproducibility way; node-wiring sentences are generic."),
      15:([0,0,1],"Generic txt2img and node-connection steps judged off-request; denoise 0.7-0.8 to keep features counted."),
      16:([0,0,0],"Generic overview and installer help text.")},
"N2":{2:([1,1,1],"Table rows of spec types and stage keys counted as settings."),
      5:([1,1,1],"All are concrete flags."),
      6:([0,0,1],"Algorithm illustration and a bare step heading judged false."),
      8:([1,1,0],"Bare llama-cli binary line carries no settings."),
      15:([0,1,1],"Opening 'what you will be able to do' sentence judged as intro despite the flag mention.")},
}
for f,d in J.items():
    r=json.load(open(f"{base}/{f}/run.json"))
    ents=[];v=t=0
    pages=[p for p in r["pages"] if p.get("out") is None and p.get("sentences")]
    assert sorted(d)==sorted(p["n"] for p in pages),f
    for p in pages:
        s,note=d[p["n"]]; assert len(s)==len(p["sentences"])
        ents.append({"n":p["n"],"url":p["url"],"sentences":[bool(x) for x in s],"note":note})
        v+=sum(s);t+=len(s)
    out={"judge":"opus subagent","request":r["request"],"entries":ents,"summary":{"pages":len(ents),"sents_valid":v,"sents_total":t}}
    json.dump(out,open(f"{base}/{f}/judge_sentences.json","w"),ensure_ascii=False,indent=1)
    print(f,json.dumps(out["summary"]))
