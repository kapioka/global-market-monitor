# Global Market Monitor

Global Market Monitor は、株式、債券、為替、コモディティなどの市場データをまとめ、毎週の市場状態をHTMLレポートで確認するためのPythonアプリです。

「今の市場で何を確認すべきか」を整理し、感覚だけで判断を急がないための材料を見やすくします。将来の値動きを予測したり、売買を指示したりするアプリではありません。

![市場警戒年代記の画面](docs/visuals/risk_engine_v2_episode_chronicle_implemented_desktop.png)

**まだインストールするか決めていない人へ：** [スマホでの表示例](docs/visuals/risk_engine_v2_episode_chronicle_implemented_mobile.png)（旧画面の参考画像）を見られます。Windowsで実際に試すなら、ライブラリ導入後に [サンプル実行](#2-起動する) を選ぶと、相場データの取得なしで週次レポートを確認できます。

## できること

- 株式、セクター、債券、信用、為替、コモディティの市場データをまとめて取得する
- 市場全体の状態、危険ライン、データ品質を同じレポートで確認する
- 日本円から投資する場合の為替影響や、外貨資産の円建てリスクを見る
- データ不足や取得失敗を、正常な状態や「警戒なし」と混同しないよう表示する
- 補足ダッシュボードで履歴、判定理由、市場監視、監査情報を詳しく確認する
- 過去の警戒局面を「市場警戒年代記」として、チャートと根拠から読み返す

## v0.12.3の主な変更点

- 過去判断の検証、危険ラインの特徴量計算、閾値再校正を高速化しました。追加のネイティブ依存関係はありません。
- Windows実機で同じ48系列の市場データを使用したレポート計算は中央値23.59秒から3.01秒（約7.84倍）に短縮しました（通信時間は含みません）。
- 判定、しきい値、データ品質、UI、履歴の扱いは維持しています。詳細と制約は[性能監査](docs/performance_audit_20270102.md)を参照してください。

## v0.12.2の主な変更点

- 定期実行の途中で例外が起きても、ログを残して次の設定時刻に再実行します。
- サンプルは通常のレポート・履歴とは別のフォルダに出力します。
- Windowsランチャーの単発実行 `--run-once` は、失敗時に終了コードを返します。

## v0.12.1の主な変更点

- スマホでは年代記の出来事を縦に並べ、観測日とグラフで選んだ日を区別します。
- 欠測は0と表示せず、元の系列・出典の識別子は詳細に残します。

## v0.12.0の主な変更点

- 最初の画面に市場の状態・判断の根拠・次に確認する条件をまとめました。従来の表示と履歴も引き続き開けます。
- 補足に、実際に使った銘柄・出典・日付・単位・調整方式と、代替・欠測の区別を表示します。
- 日次のファンド条件とMuse互換の週次採点は、任意のローカル入力を使う参考表示です。データ取得や取引台帳を自動連携する機能ではありません。
- Windowsの起動メニューが、必要なライブラリを読み込めるPythonを確認してから起動するようになりました。

正式判定・しきい値・買い候補方針・Risk Engine V2のshadow設定には変更ありません。
日次・週次の任意入力と、Gitなしでの実行方法は[ローカル実行ガイド](docs/local_development_and_muse_diagnostics.md)を参照してください。

## はじめ方

### 必要なもの

- Windows
- Python 3.11.5以上（3.11系は最新パッチ版を推奨）
- 実データを取得する場合はインターネット接続

### 1. ライブラリを入れる

```powershell
python -m pip install -r project/requirements.txt
```

同じ環境をできるだけ再現したい場合は、固定版も利用できます。

```powershell
python -m pip install -r project/requirements-lock.txt
```

### 2. 起動する

Windowsでは、リポジトリ直下のバッチファイルを使うのが簡単です。

```powershell
.\run_main.bat
```

表示されたメニューで操作を選びます。

- `[1]` 市場データを取得し、レポートを生成して開く
- `[2]` 保存済みの履歴を開く
- `[3]` 終了する

Pythonから直接実行することもできます。

```powershell
python project/main.py
```

定期実行は `python project/main.py --schedule` で開始します。時刻はPCのローカル時刻です。起動直後に一度実行し、設定時刻まで待機します。1回の処理が例外で失敗してもログに残し、次の時刻まで待機します。PCの停止・スリープ中には実行されません。GitHub Actionsは検証・配布パッケージ作成用で、市場データを定期更新しません。

メニューを出さず1回だけ実行する場合は `.\run_main.bat --run-once` を使います。定期実行の設定にかかわらず1回で終了し、処理が失敗した場合は終了コードを呼び出し元に返します。

画面と処理の流れだけを確認する場合は、サンプルデータを使えます。

```powershell
python project/main.py --sample-only
```

`--sample-only`は1回限りのプレビューです。起動したフォルダ内の `.tmp/sample_preview/` に実行ごとに分けて保存し、普段の最新レポート・履歴・キャッシュを更新しません。保存先は実行時に表示します。`--schedule` との併用はできません。実データによる市場判断ではないため、結果を投資判断に使わないでください。

## 実行後に作られるもの

通常実行が完了すると、主に次のHTMLが`project/reports/`へ生成されます。

| ファイル | 内容 |
|---|---|
| `report.html` | 最新の市場状態と、最初に確認する要点 |
| `supplement_dashboard.html` | 判定理由、データ制約、市場監視、監査の詳細 |
| `dashboard.html` | 過去の実行履歴 |
| `risk_engine_v2_episode_chronicle.html` | 過去の警戒局面を読む市場警戒年代記 |

生成済みレポートは利用者のPC内だけに保存され、公開リポジトリには含まれません。

## レポートの見方

### 最新レポート

`report.html`は、現在の市場状態を短時間で確認する入口です。市場全体の評価、データ品質、危険ライン、追加確認が必要な理由を最初に見ます。

### 補足ダッシュボード

`supplement_dashboard.html`は、最新レポートの結論を詳しく確認する画面です。日本居住者向けの為替・国内市場文脈、Hindenburg Omen、市場データ、候補証拠などを確認できます。

### 市場警戒年代記

市場警戒年代記は、過去に検出した警戒局面や市場急落を、ひとつずつ時系列で確認する読み取り専用画面です。

各エピソードには、次の情報をまとめています。

- 警戒前後の価格チャート
- 当時の警戒判断に関連した指標
- 警戒開始、危険化、結果確認、回復などの時系列
- 評価期間が終わった後の判定
- 使用したデータ、鮮度、取得元、制約

年代記は過去の診断を読み返すための機能です。現在の`final_action`や買い候補度を変更しません。必要な根拠が不足、不整合、期限切れの場合は新しいエピソードへの更新を停止し、その理由を表示します。保存済みの有効なエピソードは公開日数で非表示にせず、いつでも読み返せます。

## ローカルデータとSQLite保存

市場データ、レポート、履歴は利用者のPC内に保存されます。SQLiteはアプリ内部の保存部品として使うため、SQLやデータベース操作を行う必要はありません。

現在のSQLite移行は照合段階です。

- 検証済みCSVからSQLiteへ初回移行する
- CSVとSQLiteの系列、日付、値、欠損を完全照合する
- 同じ入力の再実行ではデータを増やさない
- 既存の無関係なDBや競合した保存先を上書きしない
- 既存CSVは削除せず、通常の読み取りにも引き続き使用する

SQLiteを唯一の保存先にする変更、古いデータの自動削除、保存期間の短縮はまだ有効にしていません。

## データ品質と判断の境界

このアプリは、データ品質が低い日に強い判断を出さないことを重視しています。

- サンプルデータだけの実行は診断用として扱う
- 重要系列の欠損やsample fallbackがある日は判断を安全側へ制限する
- Hindenburg Omenは表示専用で、単独で売買判断に使わない
- `buy_window`と`buy_candidate`は確認候補であり、購入指示ではない
- `buy_readiness_score`は成功確率や期待リターンではない
- Risk Engine V2は`shadow`、`diagnostic_only_not_promoted`のまま運用する

正式判断は既存の`final_action`とデータ品質ポリシーに従います。診断機能や過去検証がproduction判断を上書きすることはありません。

## Hindenburg Omenの手動データ

自動取得できない場合は、空のCSV作成、外部CSVの整形、1日分の手入力を利用できます。

```powershell
python -m project.hindenburg_manual create-template --output project/manual_sources/hindenburg_breadth.csv
python -m project.hindenburg_manual normalize-csv --input path/to/source.csv --output project/manual_sources/hindenburg_breadth.csv
```

詳しい手順は[データ取得ガイド](docs/hindenburg_omen_data_acquisition.md)と[手動入力ガイド](docs/hindenburg_omen_manual_input.md)を参照してください。

## 開発・公開前の確認

開発用ツールを入れる場合は次を使います。

```powershell
python -m pip install -r project/requirements-dev.txt
```

主な確認コマンドは次のとおりです。

```powershell
python -m pytest
python -m ruff check .
python -m black --check .
python -m mypy .
.\scripts\security_audit.ps1 -ExpectedTag "" -Strict
python scripts/create_release_package.py --dry-run
```

公開前の完全な手順は[GitHub公開チェックリスト](docs/github_publish_readiness_checklist.md)にまとめています。

## 公開版に含めないもの

ソース配布には、次のローカルデータを含めません。

- 取得済みの市場キャッシュ
- SQLiteデータベース
- 生成済みHTML・Markdownレポート
- 実行ログと一時ファイル
- 手動入力した市場データ
- 個人用メモ、認証情報、秘密情報

公開用アーカイブは追跡済みソースだけから作成し、除外対象が混入していないことをmanifestで検証します。

## 詳しい説明

- [詳細なセットアップと機能説明](project/README.md)
- [検証結果の読み方と限界](docs/validation_limits.md)
- [Risk Engine V2の現在状態](docs/risk_engine_v2_current_state.md)
- [変更履歴](CHANGELOG.md)

## 利用条件

本ソフトウェアは、個人による私的かつ非商用の実行に限って利用できます。商用利用、ソースコードの改変、再配布、第三者へのサービス提供は許可していません。本ソフトウェアはオープンソースではありません。

詳しい条件、無保証、責任制限は[LICENSE](LICENSE)を確認してください。GitHubの公開機能に伴う閲覧・forkの扱いと、第三者ライブラリのライセンスはそれぞれの条件に従います。

## 注意

このソフトウェアと生成レポートは、投資助言、売買指示、利益保証を目的としたものではありません。最終的な投資判断は、利用者自身の責任で行ってください。
