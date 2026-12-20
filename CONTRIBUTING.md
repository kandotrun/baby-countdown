# Contributing

IssueやPull Requestを歓迎します。変更は小さく、目的を明確にしてください。

## 開発

公開契約テストには Python 3.9 以上と Git に加え、YAML の解析に PyYAML を使います。
PyYAML がない場合は Ruby の標準ライブラリ（YAML・JSON）を使います。
PyYAML を仮想環境に導入するには、リポジトリのルートで次を実行してください。

```bash
python3 -m venv ../baby-countdown-venv
source ../baby-countdown-venv/bin/activate
python3 -m pip install -r scripts/tests/requirements.txt
```

契約テストは次のコマンドで実行します。

```bash
python3 scripts/tests/test_widget_only_contract.py
python3 scripts/tests/test_public_release_contract.py
```

iOSの変更では、XcodeGenでプロジェクトを生成してテストします。

```bash
cd ios
xcodegen generate
xcodebuild test \
  -project BabyCountdown.xcodeproj \
  -scheme BabyCountdown \
  -destination 'platform=iOS Simulator,name=iPhone 17 Pro' \
  CODE_SIGNING_ALLOWED=NO
```

## Pull Requestの条件

- 予定日計算はJST・280日・40週の契約を維持する
- Live Activityを再導入せず、WidgetKit常設表示を維持する
- 実account ID、資格情報、個人の未公開予定日をコミットしない
- `web/wrangler.jsonc`ではなく`web/wrangler.example.jsonc`だけを更新する
- UI変更ではVoiceOver、Dynamic Type、コントラストを考慮する
- 実行したテストをPR本文に記載する

所有者本人がこのリポジトリ内で`main`宛てに作成・更新したPRに限り、GitHubのmacOS環境でiOSアプリをビルドし、シミュレーターでテストします。権限はリポジトリの読み取りだけです。シークレットは使いません。

外部のPRや、PRを伴わない作業ブランチへのpushでは、iOSのビルドとテストを実行しません。メンテナー管理のランナーは引き続き`main`へのpushだけを対象にします。
