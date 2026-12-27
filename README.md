# 学会カレンダー（無料構成）

医学系学会の開催日、開催地、演題締切を一覧にするPWA。初期データは2026年12月26日に公式サイトで確認した12学会・19開催回。未確認情報は推測しません。

## まず動かす
- `dist/index.html` を開くだけでも初期データを閲覧できます。通信なしのファイル表示ではPWAインストール不可。
- PCで `python -m http.server 8000 --directory dist` を実行し、ブラウザで http://localhost:8000 を開く。
- GitHub Pages に公開すれば、iPhone Safari の共有からホーム画面に追加できます。

## 無料公開と定期更新（GitHubアカウントが必要）
1. GitHubで Public リポジトリを新規作成し、このフォルダの中身全体（隠しフォルダ .github も含む）を main ブランチに置く。
2. Settings → Pages → Build and deployment → Source を **GitHub Actions** に設定。
3. Actions → Update conference data and publish → Run workflow を実行。成功すると公開URLが表示される。
4. 毎日日本時間06:17頃に巡回が開始される（GitHub側で遅延することあり）。推奨：最終巡回日・取得失敗を定期確認。公開リポジトリの標準ランナーは無料枠で運用可能ですが規約・上限の変更に注意。
5. URLを友人に共有。友人はログイン不要。お気に入りは端末毎に保存。

## 学会追加
「学会を追加」で学会名と公式HTTPS URLを入力 → 端末に保存 → 「追加設定を書き出す」でJSONを保存。
管理者がリポジトリのルートに書き出したファイルを置き、`python scripts/import_societies.py societies-additions.json` を実行して societies.json をコミット。次の巡回から探索対象になります。設定を直接編集しても構いません。
**試用版に共通設定を書き込む管理者認証はありません。** 任意の訪問者に共通リストを勝手に変更させない方針です。

## 巡回・安全性
`python -m pip install -r requirements.txt`
`python -m unittest discover -s tests -v`
`python scripts/update.py`

- 学会の固定URLから開催案内を探し、既存大会サイトと演題募集ページを巡回。既知の大会で、明記された演題募集期間が一意に解釈できる場合は新規締切を自動登録。
- 開催回・会期・会場が明記され、矛盾がない新規開催回は「自動検出・要確認」として一覧に追加します。日程変更、延長、候補ページ、解析失敗は review.json に記録。管理者が公式ページを確認の上、dist/data.json の該当レコードを更新してください。データを更新した後は `python scripts/sync_data.py` を実行します。
- 既存の日付を不確実な結果で上書きしない。新しい大会のリンクが公表されていない場合、年度の候補が自動発見できない場合があります。
- HTMLを解析します。画像・PDFのみの記載やJavaScript依存のページには対応していません。robots.txt を尊重し、HTTPSの公開ホストのみ、サイズやリダイレクト数と巡回先数を制限しています。
- 現環境では外部サイトへのPythonからのライブ接続が制限されているため、パーサーはテスト用例で検証。GitHubで初回実行後に取得結果を確認する必要があります。
- 公式情報が最終的な正解です。出願・参加は公式サイトを必ず確認してください。
- ChatGPT Sitesの試用版は静的表示用です。GitHubの自動巡回とはまだ接続されていません。患者情報は登録しないでください。

## ファイル
- dist/ : Webアプリ（HTML/CSS/JavaScript・PWA・公開データ）
- societies.json : 監視対象一覧
- scripts/update.py : Python巡回処理
- scripts/import_societies.py : 追加された学会の取り込み
- scripts/sync_data.py : 手動修正後の表示データ同期
- tests/ : 日付解析のテスト
- .github/workflows/update.yml : GitHub Actions
