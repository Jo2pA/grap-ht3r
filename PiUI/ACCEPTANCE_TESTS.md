# Grap:Ht3r — 受入条件案

本書は受入条件と結果を記録する。P1の現状結果は末尾のrun記録に記載し、未実施条件をPASSへ読み替えない。

## P1 — Studio UIからの隔離コーディングrun

対象は専用fixtureを使った1 run。これはUI統合の受入であり、Grap:Ht3r全体、任意workspace、一般的なsandbox安全性の認定ではない。

### 2026-11-03 run結果

run `pi-20261102T152358Z-357BD4BB24D142F9BF55E0B5DD942E75`では、UIからP1 fixtureを実行し、実モデル`Bonsai 2 27B MLX` / provider `bonsai-mlx`を照合。Piは`calculator.py`を1行修正し、Pi内Verifier 3/3、Pi終了後の独立Verifier 3/3がpassした。Verifier SHA-256は前後とも`2d922de338ad1dc475e529eaa45a36319479d1cc77a77ec6a207e2885d23c977`。変更manifestは`calculator.py` 1件（SHA-256 `c141fb880a3e8537ae56529c00aa64adc6db91739765b85871f82a13ffb0dabd`）。Pi process group終了とscratch解除も確認した。

低メモリのためPi最終settled前にstopを要求したので、記録上のagent/run statusは`aborted`。システム全体のavailable-memory推定は初期10.83 GiB、最低0.779 GiB、差10.048 GiB。したがって、P1の一部workflow・結果表示・abort/cleanupは観測できたが、P1の正常完了受入全体は保留。run詳細は`../bonsai/runs/pi-20261102T152358Z-357BD4BB24D142F9BF55E0B5DD942E75/`。

### 成功条件

- UIからGit管理されたfixtureを指定してタスクを開始できる。開始時のHEADと元workspaceのdirty状態を記録し、Piは元workspaceを直接編集しない。
- Pi用workspaceは元workspaceと異なるAPFS device上に作られる。cross-volume hardlinkが拒否されることを確認する。
- Piの書込みはrun workspaceとsession directoryに限定され、外部networkは拒否、loopbackのBonsai endpoint接続は許可される。受入時に指定した経路を実行して確かめる。
- UIに実際のprovider/model、running、tool event、`agent_end`中、`agent_settled`後の完了/中断、Pi process終了、timeout/failedが区別して表示される。
- Piが読み、修正し、固定VerifierをBashから実行して完了する。VerifierはPi workspace外にあり、そのhashが実行前後で一致する。
- Pi終了後、Codexが保存された最終candidateに対し固定Verifierを独立実行し、Piのtest出力とは分けて結果を記録する。
- 入力HEAD、tracked diff、untracked一覧とhash、task、Pi tool trace、Pi test、独立Verifier、終了状態がrun IDから追える。
- abort/timeoutではPi終了を確認してからvolumeをdetachする。終了未確認の場合は`cleanup_pending`を表示・保存し、強制detachしない。
- 変更は隔離workspace内に残り、元workspaceへの適用やcommitは人が別途判断する。

### 失敗条件

- 元workspaceが変わる、またはPiの実行中に元workspaceへ書込み可能である。
- cross-volume境界なしで編集を有効化する。
- UI上のworkspace指定やPi tool allowlistだけをOS隔離として扱う。
- Pi側の自己申告だけでtest/Verifier PASS、停止、成功を表示する。
- git diffのみでuntrackedファイルを見落とす、またはrun終了後の差分をrun IDへ結びつけない。
- test/Verifier未実行、timeout、process終了未確認を成功扱いする。

## A. Pi/RPC lifecycle

### 成功条件

- UIから送った一つのpromptがPi RPCへ一度だけ届き、本文deltaが順序を保って表示される。
- `prompt`成功応答を受けた後も完了表示にせず、`agent_settled`を受けてから完了する。
- `agent_end`後に再試行/自動回復が続くfixtureでは、UIは実行中表示を維持する。
- abort操作がPi abort commandへ対応し、最終状態が正常完了と区別される。
- Piの終了、stderrエラー、Malformed JSON、EOFが、hangせず失敗として履歴に残る。
- UnicodeのU+2028/U+2029を含むJSON文字列でイベント境界が壊れない。

### 失敗条件

- prompt受付応答だけで「完了」と表示する。
- `agent_end`を最終settledとして扱い、回復・追加入力を切り捨てる。
- RPC stdoutへアプリログを混ぜる、またはstderrをイベントとして描画する。
- abort後に完了と誤表示する、または孤立したPi子プロセスを残す。

### 2026-11-04 offline supervisor check

`test/pi-rpc-supervisor.test.mjs`でJSONL文字列境界、`agent_end`後もsettledを待つこと、Malformed JSON、stdout EOF、stdout stream error、既定read-only tool allowlistをfake child processで確認（5件pass）。実Pi接続・UI連携・実プロセスの終了挙動を含むend-to-end acceptanceは未完了。

## I. メモリ事前確認と再発防止

### 成功条件

- 冷間起動前に最新のsystem-wide `vm_stat`推定と`memory_pressure -Q`を読み、使用可能メモリ13.5 GiB未満、free 70%未満、またはどちらかの計測不能ならAPI側で起動要求を拒否する。
- PiUI以外のserver起動経路は共通の`Bonsai2/scripts/start_mlx_server.sh`、一回実行経路は`Bonsai2/scripts/run_mlx.sh`、Open WebUI MLX経路は`Bonsai2/scripts/start_openwebui.sh`で、Bonsai 2 27Bが同じ13.5 GiB / free 70%条件をモデル読込前に確認し、計測不能を含め不足時は理由を表示して終了する。
- Bonsai serverが停止中のとき、UIは同じ基準を表示し、条件未達の起動ボタンを無効にする。UIを迂回してAPIを呼んでもserver-side gateが拒否する。
- Pi接続と新しいpromptは、読み取り専用モードで7.5 GiB未満、P1 fixtureで12.5 GiB未満、または測定不能の場合にAPI側で拒否し、run開始記録より前に停止理由を返す。
- run中に4/2 GiBの目安を下回った場合は警告を出す。実行中runは自動killせず、Stop操作後にPiのsettledとprocess終了を確認する。
- `test/ui-rendering.test.mjs`は3.5 GiB時に新規送信が止まり、停止ボタンは利用可能で、自動abort requestが送られないこと、1.8 GiB時に強い警告が出ることを確認する。
- 測定値・拒否理由はシステム全体の運用目安と明記し、Bonsai単体のメモリ使用量やOS保証として扱わない。

### 失敗条件

- UIだけに閾値を実装し、API直呼びで低メモリ起動やtask開始が通る。
- memory samplerの欠測を0、正常、または十分な余裕として扱う。
- 冷間起動前の値とモデル起動後/run開始後の値を同一baselineとして記録する。
- メモリ低下を検出しただけで進行中Piを自動killし、`agent_settled`/process終了の確認を飛ばす。

### 2026-11-04 実装状態

PiUI server-side guardとUIの表示/ボタン制御を実装。共通MLX server起動script、Bonsai 2 27Bのone-shot `run_mlx.sh`、Open WebUI MLXの`start_openwebui.sh`が共有policyをmodel/service setup前に確認する。PiUIの全Node testは25/25 pass。Bonsai cache/gate/launcher wrapper Python testは9/9 pass。live PiUI model-start APIは約10.03 GiB、one-shot入口は約10.00 GiB/free 82%、Open WebUI MLX入口は約11.17 GiB/free 83%で理由付き拒否となった。one-shotとOpen WebUIの終了コードは1、PiUI hostは4174番で稼働継続、8081 listenerなし。実ブラウザーで再読込後のメモリ回復待ち表示とdisabled起動buttonも確認。正常値でのcold start、Pi task gate、abort後の停止確認は未実施。これを受入PASSとは数えない。

## J. UI再接続・状態表示

### 成功条件

- ブラウザ再読込後、自動でSSEへ再接続し、保存済みLast-Event-IDより後のイベントを順序通りに受け取る。
- event history保持範囲を超えた場合、gapを明示し、現在stateへ再同期する。
- 同一host内のtoken refresh後、REST/SSEを一度だけ再試行できる。二重の状態変更がない。
- mode/workspace、実行model、model server状態がサーバーの現在値に同期し、別タブやreloadで誤った既定値へ戻らない。
- Piのsettledと独立Verifierの判定を別に表示する。証拠取得失敗と取得済み空結果を区別する。

### 現在の検証状態

- server-sideのLast-Event-ID再送と、保持履歴超過時の`replay_gap`＋現在状態送信をNode testで確認。Pi/model serverは起動していない。
- `test/ui-rendering.test.mjs`のDOM harnessで、server mode/workspace反映、完了とVerifier未実行の区別、Verifier失敗、証拠取得失敗と取得済み空結果の表示、SSE close後のcursor付き再接続、replay gap後のstate再取得、403後のtoken更新と状態変更の一度のみの再送を確認（5件pass）。
- 実ブラウザでの実行中reload、意図的切断後の自動再接続、token refresh後の操作、各表示の実画面受入は未実施。DOM/server-side testをブラウザ実受入へ読み替えない。

## B. モデル識別

### 成功条件

- 実runのprovider、モデル表示名、モデルIDがヘッダー、履歴、run記録に同一値で表示される。
- Pi session情報と起動設定が異なるfixtureでは不一致を明示し、片方を黙って正規値にしない。
- provider/modelを取得できないときは「未確認」と表示し、文章内のモデル自己申告から補完しない。
- Bonsai 2とLiquid AI LFM2.5-1.2Bを切替えた場合、各runにその時点の識別情報が残る。

### 失敗条件

- UIタイトルに固定文字列「Bonsai 2」を出し、実provider/modelとは照合しない。
- 「Claude Opusです」等のモデル回答だけで接続モデルを確定する。
- run後のサーバー設定変更で、過去runの識別情報まで変わる。

### 現在の検証状態

- Pi 1.4.0のTUI extensionをmodel requestなしで起動し、`session_start`の`ctx.model`からprovider/model表示が行われることを確認。存在しない`pi.getModel()`呼出しは除去した。これは起動時表示と拡張互換性の確認であり、実推論runのmodel provenanceやrun記録全体の受入には数えない。
- 実PiUI画面では、Pi未接続の間は`未確認（実provider/model確認待ち）`と表示し、設定済みmodelを実行済みと誤認させないことを確認。

## C. Session/record

### 成功条件

- sessionを終了後に再度開け、会話履歴とmodel metadataが維持される。
- run IDからtask、会話、tool event、Pi version、model名、終了状態をたどれる。
- 保存されたテスト終了コードと独立Verifier結果が、対象runへ結びつく。
- 中断・失敗runも成功扱いにせず、最終出力なしを記録できる。

### 失敗条件

- 成功した旧runの結果を新runの完了として表示する。
- API key、認証token、不要な機密情報が証拠bundleやブラウザへ漏れる。
- Run IDが同じ記録を無警告で上書きする。

### 2026-11-04 history implementation status

Run一覧と安全なmetadata projection、run detailからのuser/assistant本文・tool名再構成、thinking/tool argsを返さないこと、P1 sessionと不正run IDのresume拒否をAPI harnessで確認。DOM harnessで履歴一覧/本文表示と、memory不足時のresume button停止を確認。Pi docs照合後、実Pi RPCで複製したJSONLが既存session ID・session path・user/assistant履歴として読まれること、Piの正常終了、元session hash不変を確認（promptは送信せず）。Studioのresume APIはmodel server停止中に503、run数不変をlive確認。Bonsaiでのresume後prompt・応答と新runの記録/再開後継続は未確認。

## D. Local web security

### 成功条件

- serverがloopback以外でlistenしない。別ホストからのアクセスは拒否される。
- 不正Origin、CSRF、欠落/誤ったlocal tokenのrequestが拒否される。
- 未認証browserから任意コマンド実行、任意ファイル取得、Pi設定取得ができない。
- Phase 1ではファイル編集/Bash toolが利用可能tool一覧から外れている。

### 失敗条件

- 外部ネットワークからUI/APIへ到達できる。
- workspace pathの文字列検査のみでOSレベルの隔離を主張する。
- symlink、`..`、絶対パス、子プロセス経由の操作が境界を迂回できる状態で編集機能を出す。

### 現在の検証状態

- `test/security-host.test.mjs`で固定loopback host、想定Host値、token一致、同一Originを使う判定関数を確認（2件pass）。
- 2026-11-04、実PiUI hostでHTTP層を確認: tokenなし`/api/state`=403、正しいtoken=200、誤Host=403、誤Originの変更要求=403。正しい同一OriginからのBonsai起動要求も、使用可能メモリが13.5 GiB未満のため503で理由付き拒否し、8081 listenerなし。hostは`lsof`で`127.0.0.1:4174`に固定されていることを確認。
- 実際の非loopback interfaceからの到達拒否、任意command/file APIの網羅、外部ネットワーク側の遮断は未検証。実HTTP確認はtoken/Host/Originとmemory gateの経路を支持するが、全Security Gate受入とは扱わない。

## E. UI semantics

### 成功条件

- ready/running/tool-running/settled/aborted/failedが視覚的・機械的に区別される。
- 「停止」後はPi状態と子プロセス状態を確認し、停止未確認ならその旨を表示。
- モデル名と最終状態を会話表示だけでなくrun履歴からも確認できる。

### 失敗条件

- 「送信済み」を「作業完了」と表示する。
- tool callイベントを出力文字列に混ぜ、成功した操作として誤認させる。

## F. Work log

### 成功条件

- 実装・計画・検証のまとまりを終えたとき、`WORKLOG.md`に担当者、目的、主な判断/変更、根拠、検証結果、未完了事項を追記している。
- Pi作業の記録に実際のprovider、モデル表示名、model ID、run ID、既存run記録への参照がある。取得できない値は「未確認」とする。
- 未実行のテストは「未実行」と表記し、PASSに数えない。
- 詳細なtranscriptやtool traceをWORKLOGに複製せず、正本への参照で追える。

### 失敗条件

- Piを使った作業なのに呼び出しモデル名が記録されていない。
- Piの文章内の自己申告をモデル名の根拠にする。
- テスト未実行、未観測、失敗を成功へ丸める。
- 同じPi runの完全な記録を複数の台帳へ二重保存する。

## G. Default model display and available-memory measurement

### 成功条件

- Interactive Piの起動バナーとstatus barがprovider/model name/model IDを表示し、Piの`model_select`で切替後も更新される。
- One-shot Pi runもモデルサーバー起動前に予定モデルを表示し、run終了時にはPi sessionから得たprovider/modelを記録する。
- run recordはconfigured identityとobserved identityを分け、一致・不一致・未観測を区別する。
- memory samplingのinitial sample timestampがBonsai serverの起動前にあり、sample seriesがPi処理中を含む。
- `run.json`に初回有効値、最低有効値、低下量、metric定義、sample数、時間範囲が記録される。
- 欠測やsampler failureは`unavailable`として記録される。0 MiBとして記録されない。

### 失敗条件

- model nameを固定UI文字列だけで表示し、Piのobserved identityを照合しない。
- Pi本文の自己申告を実行モデル名として記録する。
- baselineをモデルサーバー起動後に取り、initial sampleとして扱う。
- システム全体のavailable-memory推定をBonsaiプロセスRSSまたはモデル単独の使用量と呼ぶ。

## H. Manual model-server startup

### 成功条件

- UIが`127.0.0.1:8081/v1/models`を確認し、Bonsai 2 27Bのmodel IDが返るまでPi接続を有効にしない。
- 停止中に「サーバーを起動」を押すと、固定スクリプト`Bonsai2/scripts/start_mlx_server.sh`をfamily `bonsai2` / model `27B` / port `8081`で起動し、状態を停止・起動中・利用可能・失敗として表示する。
- 一致するモデルがすでに稼働していれば再利用する。別model IDが8081番で応答する場合は起動せず、競合を表示する。
- APIから任意のコマンド、モデルID、portを指定できない。
- UI hostが起動したserverは、hostの正常終了時に停止する。

### 2026-11-03 実測

停止中のserverを4174 UIのボタンから起動し、約10秒後にconfigured Bonsai 2 27B model IDで利用可能と表示された。Pi接続ボタンもその後有効化。Pi sessionは開始していない。host管理下でserverは現在稼働中。
