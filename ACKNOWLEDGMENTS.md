# 先人への感謝

Grap:Ht3r は、一から作ったものではありません。
モデルを作って公開した方、それを手元の機械で動かせるようにした方、考え方を論文や道具として残してくださった方がいて、初めて試せたことばかりです。ここに感謝とともに記します。

名前を挙げた方々が、この研究に関わっている、あるいは支持しているという意味ではありません。この研究の誤りは、すべてこちらの責任です。
書き漏らしや誤りがあれば、issue で教えてください。直します。

## 台木と穂木 — モデル

| モデル | 作った方 | ここでの役 |
|---|---|---|
| [LFM3-1.7B](https://huggingface.co/LiquidAI/LFM3-1.7B)（[LFM3 Technical Report](https://arxiv.org/abs/2612.00514)） | Liquid AI | 作成役。この研究の主役 |
| [LFM3-1.7B-DSpark](https://huggingface.co/LiquidAI/LFM3-1.7B-DSpark)、[LFM3-1.7B-DFlash2](https://huggingface.co/LiquidAI/LFM3-1.7B-DFlash2) | Liquid AI | 生成を速くする補助モデル |
| [d1-2B](https://huggingface.co/LiquidAI/d1-2B) | Liquid AI | 短い判定 |
| [Ternary Bonsai 2.5 27B](https://huggingface.co/prism-ml/Ternary-Bonsai-2.5-27B-mlx-2bit) | PrismML | 計画役。27B を手元の Mac に載せられたのは、この量子化のおかげ |
| [Qwen3.8-27B](https://huggingface.co/Qwen/Qwen3.8-27B) | Qwen チーム | Bonsai 2.5 の元のモデル |
| [MiniCPM5-15B-A2.5B](https://huggingface.co/openbmb/MiniCPM5-15B-A2.5B) | OpenBMB | アプリ版で選べるモデルの一つ |
| [Jev](https://docs.typesafe.ai/) | TypeSafe | 差分と依頼の照らし合わせ。問いの立て方としきい値の初めの値も、公式の手引きに学んだ |

## 土 — ソフトウェア

| ソフトウェア | 作った方 | ライセンス | ここでの役 |
|---|---|---|---|
| [Pi Coding Agent](https://github.com/earendil-works/pi) | Mario Zechner さんと貢献者の方々 | MIT | エージェントの本体。アプリ版はこれを動かす画面 |
| [llama.cpp](https://github.com/ggml-org/llama.cpp) | Georgi Gerganov さんと貢献者の方々 | MIT | LFM3 と d1 を動かす |
| [MLX](https://github.com/ml-explore/mlx)、[mlx-lm](https://github.com/ml-explore/mlx-lm) | Apple と貢献者の方々 | MIT | Bonsai を動かす土台 |
| [mlx-vlm](https://github.com/Neywa-Labs/mlx-vlm) | Prince Canuma さんと貢献者の方々 | MIT | Bonsai 2.5 のサーバー |
| [Bonsai-demo](https://github.com/PrismML-Eng/Bonsai-demo) | PrismML | Apache-2.0 | 研究の初めに、起動の道具一式を使わせてもらった。写しはここに含めず、元へリンクする |
| [SearXNG](https://github.com/searxng/searxng) | SearXNG の貢献者の方々 | AGPL-3.0 | Web 検索。別のサービスとして使い、コードは含まない |

どのソフトウェアも、このリポジトリには含まれていません。
検索の試験では、arXiv、OpenAlex、Wikidata、Wikipedia、GitHub、Hugging Face の公開 API も使わせてもらいました。

## 接ぎ方を教えてくれた仕事

### 使ったもの

- **編集のたびに検査を返す。** John Yang さんほか [SWE-agent: Agent-Computer Interfaces Enable Automated Software Engineering](https://arxiv.org/abs/2405.15793)（2024）。編集の操作に構文の検査を組み込む考え方を受け取り、`LFM3/agent-test/guard/check.js` と `undefined_names.py` では、プロジェクト全体の検査に広げました。
- **小さなモデルのための道具立て。** [little-coder](https://github.com/itayinbarr/little-coder)（Itay Inbar さん）と [SmallCode](https://github.com/Doorman11991/smallcode)（Doorman11991 さん）。失敗した時にテストの出力を返してやり直す形を参考にしました。
- **思考を有効にし、出力の上限を広げる。** [liquid-agent](https://github.com/morriszdweck/liquid-agent)（morriszdweck さん）。ソースを読ませてもらい、LFM3 の設定を見直すきっかけになりました。
- **推論を速くする。** Yaniv Leviathan さんほか [Fast Inference from Transformers via Speculative Decoding](https://arxiv.org/abs/2211.17192)（2022）、Jian Chen さんほか [DFlash](https://arxiv.org/abs/2602.06036)（2026）、Xin Cheng さんほか [DSpark](https://arxiv.org/abs/2607.05147)（2026）。Liquid AI の補助モデルを通じて、その成果を使わせてもらっています。
- **「気づくこと」と「止まること」を分けて測る。** Renjie Gu さんほか [Bridging the Detection-to-Abstention Gap in Reasoning Models under Insufficient Information](https://arxiv.org/abs/2605.28070)（2026）。より大きなモデルで、この 2 つが別物だと報告した研究です。README の「情報をわざと欠かす」試験は、これを受けて設計しました。
- **うまくいかなかった答えを、捨てずに使う。** Levent Alpöge さんと Ralph Furman さんの [More than two thirds of the zeta zeros are simple and on the critical line](https://arxiv.org/abs/2608.13637)（2026）の付録と、Anthropic が公開した経過の記録（読んだのは一部です）。落ちた答えを検査器の確かめに使い回す、という考えを育てるきっかけになりました。

### 読んで、これから試したいもの

ここでの効果は、まだ確かめていません。

- Wannita Takerngsaksiri さんほか [How Far Is a Local Self-Adaptive Agent from Frontier Models on Scientific Code?](https://arxiv.org/abs/2612.06859)（2026）。最後の答えでなく、一番点の高い答えを採る方法。
- Kushal Chakrabarti さん [Why Does CLAUDE.md Keep Growing? Catastrophic Remembering in Agentic Coding](https://arxiv.org/abs/2608.11095)（2026）。ルールを、足した理由と一緒に管理する考え方。
- [Cale_Experimentation](https://github.com/ParkingSoman/Cale_Experimentation)（ParkingSoman さん）。うまくいかなかったことまで書かれた実験の記録に、多くを学びました。

### もっと古くからある知恵

- **ポカヨケ。** 新郷重夫さんとトヨタ生産方式の現場で育った、「注意する」より「間違えられない形にする」という考え方。小さなモデルの仕事の設計に、そのまま響いています。
- **接ぎ木。** 名前も、考え方の芯も、名の残っていない多くの農の人たちから借りています。

## 名前を挙げられない書き手の方々へ

このリポジトリのコードの多くは、AI が書きました。
その AI は、数えきれない人が書いて公開してきたコードや文章、質問への答え、直しの記録から学んでいます。ここにある一行一行も、きっと誰かの仕事の続きです。

どの行がどなたの仕事につながっているのか、私たちにはたどれません。たどれないことを、無かったことにはしたくないので、ここに書いておきます。
名前を知らないままの先人の方々に、心から感謝します。

ご自身のコードだと思うところがあれば、issue で教えてください。確かめて、お名前と元のライセンスを記すか、取り除きます。

## AI と一緒に作ったこと

コード、試験の課題、判定、文書の多くは、Claude（Anthropic）と Codex（OpenAI）との共同作業で作りました。
アプリ版の見た目と文章の表示は、作者が前に作ったチャット画面「EMBER」から引き継いでいます。
複数の AI の意見が一致しても、独立した証拠とは数えない、という決まりで進めています。
