# Grap:Ht3r — 構成案

## 概要

```text
Browser UI (127.0.0.1 only)
        │ local HTTP + streamed event response
        ▼
Node.js host (session registry, access checks, run recorder)
        │ child process, Pi JSONL RPC
        ▼
Pi Coding Agent 1.4.0
        │ OpenAI-compatible local provider
        ▼
Bonsai 2 MLX server (existing endpoint: 127.0.0.1:8081)
```

Liquid AI LFM2.5-1.2Bは後続フェーズで独立したprovider/serverとして登録する。MVPではロードしない。

## コンポーネント

### Browser UI

- セッション選択、workspace表示、プロンプト入力、本文ストリーム、ツールイベント、エラー、停止、完了状態を表示する。
- ヘッダーと各runの開始・終了サマリーに、Piが報告したprovider、モデル表示名、モデルIDを明示する。
- 実行モデルが変わったら会話途中でも表示を更新する。取得情報が一致しない/取得できないときは警告と「未確認」を出す。
- UIはローカルAPIを呼び出すだけとし、モデルAPIキーやPiの設定ファイルをブラウザへ渡さない。

### Node.js host

- Pi RPC subprocessの起動・停止、stdin/stdoutのJSONL処理、stderr分離、プロセス終了監視を担当する。
- PiイベントをUIへストリームする。1回のHTTP応答受付では完了にせず、Piの`agent_settled`まで状態を追う。
- セッションとrun記録を管理し、完了・中断・失敗・予期しない終了を区別する。
- localhost限定バインド、origin検証、CSRF対策、予測困難なローカルトークンを実装する。
- stdoutはPi RPCプロトコル専用とし、デバッグログはstderr/アプリログに分ける。

### P1 Run Supervisor（固定fixture向けに実装、限定runで確認）

P1ではSupervisorをGrap:Ht3rの実行上の信頼境界として置く。UIはtaskと表示操作を渡し、Pi subprocessを直接制御しない。

- run ID、Pi process group、timeout、abort、`agent_settled`、終了理由を一元管理する。
- Git管理された入力状態から別APFS volume上に使い捨てworkspaceを作り、sandbox profileでPiのwrite先とネットワークを制御する。Git差分記録とOS隔離は別々に検証する。
- Pi内Test、固定Verifier、独立Verifierを別の工程・結果として保存し、Verifier結果だけでモデルの自己申告を成功判定にしない。
- tracked diff、untracked/deleted file一覧とhash、model identity、tool trace、終了状態、資源計測を同じrun recordへ結びつける。
- Piと子プロセスの終了確認後だけvolumeをdetachする。終了未確認時はcleanup pendingを保存し、mountを残す。
- 元workspaceへ自動適用・commitしない。UIはrun結果とdiffを表示し、適用判断は人へ返す。

現行の`app.mjs`/`p1-workspace.mjs`/`pi-rpc-supervisor.mjs`には固定fixture向けの実装がある。1回のUI runで編集、Pi内テスト、独立Verifier、プロセス停止確認、scratch解除を確認したが、low-memory stopによりrun statusはaborted。任意workspaceへの対応、読み取り範囲、一般的なsandbox安全性、長時間の安定性は未認定。

### Pi RPC subprocess

- 現行Pi公式ドキュメントに基づき `pi --mode rpc` を使用する。起動引数は明示し、workspace、provider、model、tools、session-dirをrun記録へ写す。
- まず`get_state`等のRPC状態情報とPi session messageのprovider/modelを取得する。Piが返す識別子を記録し、モデルの自己申告を識別根拠にしない。
- prompt受付後はイベント購読を継続し、`agent_settled`を最終状態とする。abort要求後も中断/終了イベントと子プロセス状態を確認する。
- JSONLはLF区切りで処理し、stdoutを常時読み取り、stderrを別に排出する。

### Active model display

- Interactive Piにはmodel status extensionを既定で読み込ませ、`session_start`/`model_select`からPiが選んだproviderとモデル表示名をfooterへ表示する。完全なmodel IDは起動バナーとrun記録に残す。
- 起動バナーはこれに先立ち、予定model display name/provider/model IDを表示する。セッション中にモデルを切替えた場合はstatus barを更新する。
- One-shot Ask Bonsaiは画面UIを持たないため、モデルサーバー起動前にstderrへ同じ予定モデル情報を表示し、実行後には観測済みモデルを記録サマリーに出す。
- 「実際に呼び出したモデル」の根拠はPi sessionのprovider/model metadata。回答本文のモデル自己申告や設定値だけでは実呼び出しを証明しない。

### Model servers

- Bonsai 2: 現行設定は `bonsai-mlx`、`http://127.0.0.1:8081/v1`、表示名 `Bonsai 2 27B MLX`、モデルIDはPi設定内のローカルパス。
- LFM2.5-1.2B: endpoint、model ID、Pi互換API、ロード時間、メモリは未確認。将来追加時にrun毎の実値で記録する。
- MVPは既存サーバーを使い、サーバー起動・終了の自動化は後続判断にする。同時ロードを前提にしない。

## Run記録

既存の正本である`bonsai/runs/<run_id>/`へ統合する。連続RPC runに必要な項目は既存記録形式を拡張し、PiUI専用の二重run台帳は作らない。UI固有の軽量なセッション一覧が必要な場合もrun IDと既存記録への参照だけを保持する。最低限、次を保存する。

- task、作成/開始/終了時刻、状態（settled / aborted / failed / interrupted）
- Pi version、provider、モデル表示名、モデルID、接続先、Pi起動引数
- workspace、権限設定、利用可能tools、MCP設定の有無
- 完了した会話、ツールイベント、エラー、使用量（Pi/サーバーが報告した値）
- Git状態と差分、テストコマンド・終了コード・生ログ
- 元記録と派生レビューのハッシュ/由来

モデル識別は実行設定・Pi RPC状態・Pi session messageを照合する。食い違いを単一の「確定モデル名」に丸めず、各観測値と不一致を残す。モデルが回答文で名乗った名前は補助情報に限定する。

プロジェクト全体の判断・作業節目は`PiUI/WORKLOG.md`に追記する。runごとのtool trace、transcript、差分は`bonsai/runs/<run_id>/`を正本とし、WORKLOGにはモデル名、run ID、要点、結果、詳細リンクだけを書く。

### Available memory sampling

- 共通samplerをモデルサーバー起動前に開始し、Pi処理後のサーバー終了まで1秒間隔でサンプルする。
- 各時点の推定値はmacOS `vm_stat`のfree、inactive、speculative page数の合計×page size。purgeableは重複可能性があるため式から外し、raw値だけを保存する。
- 初回有効sample、minimum、初回からの低下量、時刻、sample数を`run.json`へ記録し、raw seriesは`memory-samples.jsonl`に保存する。`memory_pressure -Q`の値は別フィールドに記録し、vm_stat推定値と混同しない。
- 計測はシステム全体の変化であり、プロセス帰属値ではない。他アプリ、キャッシュ回収、圧縮メモリ等の影響を含み得る。sampling failureは欠測とする。

## ストリーミング方式

ブラウザへ一方向イベントを配信し、ユーザー操作はHTTPコマンドでNode hostへ送る方式を初期案とする。SSEを使う場合はEventSourceの認証ヘッダー制約に注意し、Fetchのstream readerか、短寿命の一回限りtokenを使う。MVPで双方向WebSocketが必要かはRPC extension UI要求の扱いを踏まえて確定する。

## 根拠と保留

- Pi 1.4.0のローカル公式ドキュメントは、RPC subprocessをカスタムUI用途に説明し、Node/Bun内の統合ではSDKを推奨している。本案はプロセス分離・障害隔離を優先するためRPCを暫定採用。
- `agent_end`は自動回復・再試行・キュー処理の前に発生し得るため、完了は`agent_settled`で判定する。
- UI上のworkspace選択はOSの権限境界ではない。編集機能公開前にSecurity.mdの未解決項目を決める。
- temperature表示はMVP要件に含めない。CPU/GPUの温度値を得る方法が今回の非特権確認では確立しなかった。
