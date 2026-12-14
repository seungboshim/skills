# Claude Code Skills

[한국어](README.md) | [English](README.en.md) | [日本語](README.ja.md) | [简体中文](README.zh-CN.md)

[@seungboshim](https://github.com/seungboshim) による Claude Code スキルのコレクションです。

<p align="center">
  <strong>korean-tone は独立したリポジトリに移動しました →
  <a href="https://github.com/fromshim/korean-tone">fromshim/korean-tone</a></strong><br>
  <code>/plugin install korean-tone@fromshim</code>
</p>

---

## スキル一覧

### korean-tone → [fromshim/korean-tone](https://github.com/fromshim/korean-tone)

Claude の韓国語を自然にしつつ、`client_id` のようなコード識別子はそのまま保持します。
執筆スキルと `tone-linter` フックを同梱。現在は独立リポジトリで管理していますが、
このマーケットプレイスからも引き続き導入できます。

### shimmy-tone

開発ブログ (velog) の執筆ボイス — 日常的な比喩、釣りタイトルとどんでん返し、ミームと絵文字で
難しい概念を楽しく教える。korean-tone の上に重なる個人向けスキルで、翻訳調の禁止は維持しつつ
「絵文字は控えめに」のガードだけを意図的に外す。

### feature-flow

画面・機能を最初から最後まで通すサイクルガイド — scope → plan → execute → review → commit → document。

- 9 ステップ、各遷移ごとにユーザーチェックポイント
- 実行中の Karpathy 4 原則 self-monitoring (Think / Simple / Surgical / Goal-driven)
- 任意の文書化ステップ — `_inbox/{research,spec,patch,scratch}` → `research-notes/` / `feature-specs/` への昇格フロー
- プロジェクト非依存 — 既存のコンベンションに合わせます

### feature-flow-superpowers

feature-flow の superpowers 統合版。各 step で対応する superpowers スキルを明示的に呼び出します。

- [superpowers](https://github.com/obra/superpowers) プラグインが必要
- `superpowers:test-driven-development` による TDD-first 実行
- `superpowers:verification-before-completion` による evidence-based 完了
- 4 原則 ↔ TDD のスタイル衝突を明示的に解決

### daily

セッションのオリエンテーション + 作業レコメンド — backlog・最近のパッチノート・git の状態を読み、「今どこにいるか」のマップと優先順位付きの「何をやるか」リストを生成。

- 読み取り専用 — オリエントとレコメンドのみ、ファイルは編集しない
- backlog/patch のコンベンションを発見 (プロジェクト非依存)
- feature-flow のサイクル入口としてペア

### worklog

作業後のドキュメント化の儀式 — 簡潔な release-note パッチノート + (動作が変わった場合) feature-spec 更新 + backlog チェックを一度に。

- フルサイクルから分離 — どんな作業の後でも単独で呼び出せる
- プロジェクト非依存 — ドキュメントのコンベンションを発見
- feature-flow のサイクル出口としてペア

### handoff

100k から 50k 刻み (idle 圧縮のしきい値、圧縮ウィンドウ -10・-5%p を含む) で短いハンドオフ文書 (`.claude/handoff.local.md`) を静かに用意し、80% からは `/clear` を勧める。compact や `/clear` 後の新しいセッションへ文書を引き渡す。

- 文書は 40 行・3,000 字以内。圧縮後に注入してもコンテキストがすぐ埋まらない
- 圧縮ウィンドウは env と settings の `autoCompactWindow` から読み、なければ 400k とみなす。自動圧縮がオフならウィンドウの制限なしに 80% 未満で準備する
- 事前準備はユーザーに知らせない。通知は 80% 以上のときだけ
- 80% 以降は 85・90・95% を超えるたびに文書を書き直す — 遅れて整理しても最新の状態が残る
- 1 時間以上離れて 100k 以上のコンテキストで戻ると、プロンプトを一度だけ止めて `/clear` を勧める (キャッシュ失効対策)。同じメッセージを再送すればそのまま続行。`HANDOFF_IDLE_BLOCK=0` で無効
- フックの動きを `~/.claude/handoff-events.jsonl` に記録し、`python3 hooks/handoff.py audit` で指示回数・実際の作成率・注入・ブロックを表で確認できる
- `/handoff` で好きなタイミングに手動更新できる
- Stop・SessionStart・UserPromptSubmit フックが同梱されるため、自動検知は Claude Code プラグインとして導入したときのみ動作する

### tailwind-design-system

Tailwind CSS + Next.js プロジェクト向けのデザインシステム ビルダー・リファクタリングガイド。

- 初期のデザインプロンプティングから style audit、semantic token 定義、共有コンポーネント抽出、マイグレーション、継続的な compliance レビューまで
- 新規プロジェクト (Phase 0: デザインプロンプティング) と既存プロジェクト (Phase 1: style audit) の両方をサポート
- デザイントークン遵守のための ongoing audit モード

### refined-ui

キーカラー 1 つとコンセプト 1 行から、洗練されて見える UI を一貫して作ります。

- 色や雰囲気そのものは決めません。受け取ったテーマをトークン・面・文字・モーションに落とす規則です
- キーカラーから key / key-on / key-ink / key-soft とダーク値を WCAG コントラスト (本文 4.5:1、大きい文字・アイコン 3:1) で計算するスクリプト付き。標準ライブラリのみ
- キー寄りに色づいた墨色の階調、意味色の規律、veil / glass / paper の面、空状態・ローディング・エラーのパターンまで揃えます

### truman

今日の開発の痕跡を三人称の観察ドキュメンタリー風エピソードに仕上げる。

- コミット、reflog、Claude セッションに残った自分の発言、シェル履歴を集めて台本に編集する
- シーズンと話数が積み上がり、終わらなかった作業は次回予告になる。同じ項目が続けて出たら「3 話連続登場」と書く
- 最後の 2 ブロック (制作ノート・次回予告) は観測できた事実だけを書くので、そのまま振り返りに使える
- 収集はすべてローカルファイルで読み取り専用。ネットワークは使わない

### date-sim

チャットで模擬お見合いを最初から最後まで進めながら、会話の癖を訓練する。

- 難易度・場所・相手を決めるだけで 8〜12 ターン進む。毎ターン好感度の変化と一行の講評がつく
- 相手には地雷が 1 つ、隠れたニーズが 1 つある。ニーズは最後まで隠し、レポートで初めて明かす
- 終わったら振り返りレポート。自分の話の比率、質問した回数、分岐点 3 つ、次に練習する課題 1 つ
- 回数が積み上がると前回と比較し、同じ指摘が 3 回以上出たら「慢性化」として表示する
- 無難な返しには点をあげない。相手が全部リードしてくれる設定では訓練にならない

### prompt-mbti

これまでエージェントに投げてきた言葉を全部数えて、指示の癖を診断する。

- 指示の長さ、作業する時間帯、確認を求める頻度、リポジトリの偏りの 4 軸から 16 タイプのいずれかを出す
- 根拠はすべて実測値。設問に答えるのではなく、すでに言った言葉を数える
- 口癖と字母表現 (`ㄱㄱ`、`ㅇㅋ`) のランキングも出る
- しきい値まで 3 ポイント以内なら「境界型」と書く。無理にどちらかへ寄せない
- 指示の原文は出力しない。数値と語の頻度だけ。ネットワークは使わない

### harness-audit

このマシンに入っているスキルとプラグインをすべて数え、壊れているものと辻褄の合わないものを見つけます。

- `~/.claude/skills`、`~/.claude/plugins`、マーケットプレイスのリポジトリ、プロジェクトごとの `.claude` の4範囲を走査します。
- 参照先のないシンボリックリンク、カタログと食い違うインストール、場所だけ取っているバンドルを検出します。
- 数える作業はスクリプトが確定的に行います。エージェントの報告と食い違えばスクリプトが優先します。
- 調査は読むだけです。削除や修復は提案から選んだあとにのみ行います。
- 前回の結果と比較して、今回変わった点だけを出せます。

詳しくは [skills/harness-audit/SKILL.md](skills/harness-audit/SKILL.md) にあります。

### korean-landing

韓国語のテキストが主役のランディングページで、他のデザインスキルが空けている3か所を埋めます。

- 韓国語タイポグラフィ: `word-break: keep-all`、文節単位の改行、フォントスタックと太さ。
- トークンとライト・ダーク契約: 両テーマが同じトークン名を共有し、値だけが変わります。
- 状態の伝達: 画面外で起きたことを `aria-live` で知らせ、フォーカスを担保します。
- 残りは委ねます。画面設計は `impeccable`、点検は `web-design-guidelines`、文章は `humanize-korean`。
- スタックを選びません。規則だけを定め、実装はプロジェクトのやり方に従います。

詳しくは [skills/korean-landing/SKILL.md](skills/korean-landing/SKILL.md) にあります。

### creative-web

インタラクションが主役のページを企画して作ります。個人サイト、ポートフォリオ、イベントのランディングなど、記憶に残る場面が必要なところで使います。

- 効果を並べず、代表となる場面をひとつ選びます。ほかの動きは短く控えめにします。
- 参考サイトを場面単位で読み、ソースで確かめたことと画面だけからの推測を分けます。
- 候補を2〜3個、実際のコンテンツで作り、触って比べて選びます。
- 検証済みのレシピを使います: ポスター風ワードマーク、覆いかぶさる表紙、タイポグラフィの索引、作品の壁、詳細への遷移、操作できる解説。
- 場面のそばに普通の導線も置き、タッチ・キーボード・視差効果を減らす設定でも内容がそのまま伝わります。
- 韓国語のタイポグラフィ・トークン・状態の伝達は `korean-landing` に従い、表現と動きの範囲はこのスキルが受け持ちます。

詳しくは [skills/creative-web/SKILL.md](skills/creative-web/SKILL.md) にあります。

### session-move

リポジトリのフォルダを移動・改名したあとも、古いパスに溜まった Claude・Codex・opencode の会話を新しいパスで続けられるようにします。

- 3つのツールはどれも会話をフォルダのパスで束ねるため、フォルダが変わると `--continue` や `resume` で古い会話が見つかりません。
- `scan` で origin URL と最初のコミットハッシュを照合し、古いパスと新しいパスの組を探します。
- `move --dry-run` で変更内容を先に見せ、確認してから実際に移します。
- Claude の会話はコピーし、Codex・opencode の記録は新しいパスに書き換えます。書き換え前の原本は別にバックアップします。
- 仮の HOME で3つのツールの保存先を再現する回帰テスト（`test-session-move.sh`）が付いています。

詳しくは [skills/session-move/SKILL.md](skills/session-move/SKILL.md) にあります。

---

## インストール

### プラグインとして導入

Claude Code 専用です。スキルを個別に選んで導入し、`/plugin` で切り替えられます。

```bash
/plugin marketplace add seungboshim/skills
/plugin install shimmy-tone@seungboshim-skills
/plugin install feature-flow@seungboshim-skills
/plugin install feature-flow-superpowers@seungboshim-skills
/plugin install daily@seungboshim-skills
/plugin install worklog@seungboshim-skills
/plugin install handoff@seungboshim-skills
/plugin install tailwind-design-system@seungboshim-skills
/plugin install refined-ui@seungboshim-skills
/plugin install truman@seungboshim-skills
/plugin install date-sim@seungboshim-skills
/plugin install prompt-mbti@seungboshim-skills
/plugin install harness-audit@seungboshim-skills
/plugin install korean-landing@seungboshim-skills
/plugin install creative-web@seungboshim-skills
/plugin install session-move@seungboshim-skills
```

### skills.sh から導入

Claude Code のほか Codex、Cursor、Antigravity、Amp、Gemini CLI などにも導入されます。
下のコマンドはこのリポジトリのスキルを一度にまとめて取得します。

```bash
npx skills add seungboshim/skills
```

> korean-tone は [fromshim/korean-tone](https://github.com/fromshim/korean-tone) にあります。

## ライセンス

MIT
