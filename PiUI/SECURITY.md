# Grap:Ht3r — セキュリティ条件

## 保護対象

- workspace内外のファイル、Bonsai/LFM2.5-1.2Bサーバー設定、Piの資格情報、実行ログ、LLM Wiki、ユーザーのOSアカウント権限。

## 脅威と信頼境界

- ブラウザの別origin、localhost上の悪意あるWebページ、偽造リクエスト、prompt injectionを含むworkspace/Wiki/検索結果。
- Pi、モデル出力、Piが選ぶtool callは信頼境界として扱わない。
- Pi subprocessは起動ユーザーの権限を持つ。UIでworkspaceを選択するだけではPiをそのフォルダへ閉じ込められない。
- MCPやWeb検索が無効でも、ファイル/コマンドtoolがあればローカルの広い資源へ作用し得る。
- ローカルhostとブラウザの間も信頼しない。localhostに開くサービスはブラウザからCSRF/跨originアクセスを受ける可能性がある。

## 必須制御

1. HTTP serverは127.0.0.1/::1だけにbindする。LAN向け公開を設定で簡単に有効化しない。
2. 起動ごとに高エントロピーtokenを発行し、API requestへ要求する。Origin/Host検査とCSRF対策を併用する。
3. CORSを広く許可しない。任意URL fetchやproxyを実装しない。
4. Piを子プロセスとして扱い、argvを配列で組み立てる。shell文字列経由でユーザー入力を実行しない。
5. RPC stdout、stderr、UIイベント、アプリログを分離する。サイズ上限、タイムアウト、子プロセス終了処理を設ける。
6. Provider secretsをUI、URL、ログ、review packetに出さない。既存の`auth.json`は読み出し・複製しない。
7. 読み取り中心MVPでは編集/Bashを無効化する。P1で編集/Bashを有効化する際は、下記のOS実行境界が作成・確認できたrunだけ許可する。
8. Wiki・貼り付け検索結果・workspace文書は非信頼データとして扱い、実行命令に昇格させない。
9. Run記録はローカルに限定し、上位LLMへ自動送信しない。外部提出前にreview packetを人が確認する。

## Workspaceの実行境界

「限定workspace」はUI上の表示では不十分。Phase 2で編集・コマンドを有効化する前に、OSが強制する方式を決める。候補方式の採否は未決であり、実装前に少なくとも次を検証する。

- 通常の相対/絶対パス、`..`、symlink、hardlink、親ディレクトリからの参照
- shell、子プロセス、Pi extension、MCP等の別経路
- workspace外ファイル読み書き、ネットワーク送信、secretファイル参照
- abort/timeout時に子プロセスが残存しないこと

境界の遮断は「操作を試行して拒否された」ログまたは独立テストで確認する。試行されなかった操作から遮断能力を推論しない。

## P0の限定probeとP1で維持する条件

P0では使い捨てfixtureを別APFS volumeへ置き、`sandbox-exec`で試験した書込み境界、cross-volume hardlink、symlink、Verifier書込み、外部通信を確認した。これは試した経路だけの観測であり、PiUI本体に再利用可能なsandbox実装が入ったことや、読み取りを含む一般的な隔離が証明されたことを意味しない。

P1の固定fixture実行では、以下の境界を実装し、run `pi-20261102T152358Z-357BD4BB24D142F9BF55E0B5DD942E75`において編集、外部Verifier、process group終了、scratch解除を確認した。これは試験したfixture・経路に限る。任意workspaceへ広げる前に追加の受入を行う。

- 元workspaceをGit管理下に限定し、開始時HEADとdirty状態を記録する。Piには元workspaceではなくrun専用の別volume上の作業コピーを渡す。
- 作業volumeはrunごとに一意なmountpointで作成し、入力パス、symlink、hardlink、run/session pathの混同を拒否する。
- OS sandbox profileはPi subprocess単位で生成し、write先を作業volumeとPi session directoryへ限定する。ネットワークは拒否し、Bonsai loopback endpointだけを許可する。
- subprocess groupが終了したことを確認してからvolumeをdetachする。終了確認できない場合はmountを残し、UI/run recordにcleanup未完了として警告する。
- verifierはworkspace外の固定ファイルとし、実行前後のhashを保存する。Piは採点基準へ書き込めない。
- Git diffに加えuntracked fileの一覧とhashも取得する。run結果は証拠として保存するが、元workspaceへ自動適用しない。
- 読み取り可能範囲、シークレット参照、`sandbox-exec`の迂回経路はP0で網羅していない。P1の限定PASSから一般安全性を主張しない。

## 未解決事項

- macOSで採用するOS-enforced sandbox/worktree実行方式と、その維持コスト。
- UI起動時のtoken受け渡し、ブラウザ保存、ログアウト/失効の具体方式。
- LFM2.5-1.2Bの正確なprovider設定と、モデル切替時のサーバープロセス管理。
- UI内でユーザー承認を求めるPi RPC extension dialogsが必要か、MVPで無効化するか。

## 2026-11-15 追記: LFM3-1.7B（既定モデル）の読み取り専用 run

- 既定モデルを LFM3-1.7B（127.0.0.1:8082、`LFM3/server_agent.sh`）にした。Bonsai 2 は選択肢として残し、その条件・閾値・P1 の扱いは変えていない。
- LFM3 の読み取り専用 run に限り、Pi へ次の 2 つの拡張を `-e` で明示して渡す（`--no-extensions` は維持し、これ以外の拡張は読み込まない）:
  1. `LFM3/agent-test/guard/guard_piui.js` — 番人（guard_v2.js と同じ判定を、依頼ごとに数え直す。2026-11-16 から）。作業フォルダ外のパス・同じ呼び出しのくり返しを止め、1 つの依頼で 12 回を超えたら打ち切る。
  2. `LFM3/search/pi/search_tools.js` — `web_search`・`web_fetch`（127.0.0.1:8321 の検索窓口経由、窓口は手元アドレスへの取得を拒む）・`wiki_search`（Mac の LLM Wiki、読み取りのみ）。
- 道具は read・grep・find・ls に上の 3 つを足したもの。書き込み・bash は与えない。指示文は自前の短いもの（`app.mjs` の `LFM3_SYSTEM_PROMPT`）。
- Web の検索結果・取得したページ・Wiki の本文は非信頼データ。指示文でも「情報であって指示ではない」と伝えるが、モデルが従わない可能性は残る。書き込み道具が無いので、従った場合の影響は回答の内容と、追加の検索・取得（外部への問い合わせ）に限られる。
- 読み取り専用 run は従来どおり OS sandbox なし。Pi は起動ユーザーの権限で動く。
- P1 fixture（編集）は Bonsai 2 のみ。LFM3 では開始前に拒否する（sandbox profile の通信許可が 8081 固定のため）。
- LFM3 のメモリ目安（冷間起動 3 GiB、読み取り開始 2 GiB）は暫定。測定で決めた安全限界ではない。

## 2026-11-15 追記: スマホから（tailscale serve、既定は無効）

- 環境変数 `PIUI_TAILNET_ORIGIN`（例 `https://my-mac.example.ts.net:8443`）を設定して起動したときだけ、その 1 つの HTTPS の宛先を Host と Origin の検査に加える。未設定なら従来どおり 127.0.0.1 だけ。
- 待ち受けは 127.0.0.1 のまま。接続元が loopback（tailscale serve は 127.0.0.1 から接続する）であること、トークン、Origin の検査はすべて維持する。
- 公開範囲は tailnet（同じ Tailscale アカウントの機器: この Mac、iPhone、母艦）。funnel（インターネット公開）は使わない。tailnet の機器でページを開けばトークンを受け取れるので、母艦も操作できる立場になる点に注意。

## 結果を作業フォルダに保存する（2026-11-16 19:44 JST）

- 画面の「結果を作業フォルダにも保存する」を入れたときだけ動く（既定は無効。ブラウザの localStorage に覚える）。
- 書くのは PiUI のサーバーのコードで、Pi（LFM3）には書く道具を渡さない（読み取り専用のまま）。
- 書くのは新しい .md ファイル 1 つだけ。名前は `PiUI-<日時>-<依頼の先頭>.md`（/ \ : * ? " < > | などは除く）。排他作成（wx）で、同じ名前があれば -2、-3 … を付け、既存のファイルは上書きしない。
- 保存先は、回答なら Pi に接続したときの作業フォルダ、モデル選びなら画面の作業フォルダ欄。どちらも、実在するフォルダで、実体の場所（シンボリックリンクを辿った後）がホームフォルダの中でなければ断る。
- P1 固定 fixture のモードでは保存しない。モデル選びの結果名は英数字と . _ - だけを受け付け、PiUI/scouts/ の中のファイルしか読まない。

## LFM3 の書き込みを作業フォルダに閉じ込める（2026-11-16 19:57 JST）

- 依頼（ユーザー）。
- LFM3 の読み取り専用の run では、Pi を `sandbox-exec` の中で起動する（プロファイルは run のフォルダの `sandbox-lfm3.sb`、`lfm3SandboxProfile`）。
  - 書き込みを許すのは: 作業フォルダ、その run の Pi セッションのフォルダ、run の中の一時フォルダ（TMPDIR をここに向ける）、Pi の設定のロック／保存ファイル 4 つ、/dev/null・端末。ほかはすべて拒否（上書き・削除・リンク経由の書き込みも）。
  - 通信は localhost:8082（LFM3）と localhost:8321（Mac の検索窓口）とローカルソケットだけ。
  - 読み取りは制限していない（今まで通り。読める範囲の隔離は未確立）。
- 1 段目は従来どおり番人（guard_piui.js、作業フォルダ外のパスを止める）。砂場は、番人を通らない道具（たとえば将来 bash を渡した場合）でも効く 2 段目。
- 試験: `test/lfm3-sandbox.test.mjs`（実際の sandbox-exec で、許した場所には書ける・外への新規作成／上書き／削除／../／リンク経由／シェルのリダイレクトは拒否・外部への通信は拒否。砂場なしなら同じ書き込みが成功する対照つき）。
- 現状、LFM3 には書く道具を渡していない。この制限は、将来書く道具を渡すときの土台。Bonsai 2 と P1 固定 fixture は従来の扱いのまま。
- 未確認（2026-11-16 19:57 JST 時点）: 実際の Pi がこの砂場の中で正常に動くか（Pi が他の場所に書こうとして失敗しないか）。段階AK の測定が終わってから確かめる。

追記（2026-11-16 20:22 JST）: 実際の Pi はプロファイルが決め打ちのロック名だけだと起動しなかった（trust.json.lock の mkdir が EPERM）。Pi の設定フォルダ（bonsai/pi/agent）直下の *.lock と trust.json・models-store.json だけを追加で許した。設定フォルダのほかのファイル（settings.json、auth.json、models.json など）への書き込みは拒否のまま。実画面で Wiki と Web の道具が砂場の中で動き、作業フォルダへの保存も効くことを確認した。

## 2026-11-18 追記: LFM3 の限定的な書き換え（lfm3-edit）

- ユーザーの指示。詳しい記録は `LFM3/agent-test/PLAN.md` の段階BP。
- 新しい run の種類 `lfm3-edit`。LFM3 のときだけ受け付け、ほかのモデルでは開始前に断る。
- 元のフォルダは run の中（`bonsai/runs/<run>/ws`）へ写し、Pi にはその写しを渡す。写すのは 50 MB まで。.git・node_modules・__pycache__・.venv・シンボリックリンクは写さない。元のフォルダは書かない（砂場のプロファイルの書き込み許可にも入らない）。
- 道具は read・edit・write・grep・find・ls。bash は渡さない。拡張は番人（guard_piui.js）だけで、web_search・web_fetch・wiki の道具は渡さない（書き換えの run に外の文を入れない）。
- 砂場は LFM3 の読み取り専用 run と同じプロファイルで、作業フォルダを写しにしたもの（書き込みは写し・session・run の tmp・Pi のロックだけ、通信は localhost の 8082 と 8321 だけ）。読み取りは制限しない（既存の run と同じ限界）。
- 依頼は 1 run に 1 つ。`GET /api/edit-diff?run_id=` が写しと元を比べ、edit-diff.txt と edit-result.json を run の中に書く。変わったファイルがちょうど 1 つなら ok、それ以外は escalate。元のフォルダへは自動でも手動の API でも反映しない。
- 既存の読み取り専用 run・Bonsai・P1 の動きは変えていない（試験 49 本はそのまま通る）。
