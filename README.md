# Zyte MCP Server

Zyte APIを使用してWebページから商品情報やHTMLを抽出するMCPサーバー。

## セットアップ

```bash
pip install -r requirements.txt
cp .env.example .env
# .envにZYTE_API_KEYを設定
```

## 使い方

```bash
python main.py
```

## ツール

| ツール | 説明 |
|--------|------|
| `extract_product` | 商品ページから構造化データ（名前、価格、SKU等）を抽出 |
| `extract_html` | 静的HTMLを取得 |
| `extract_html_with_browser` | JavaScript実行後のHTMLを取得 |
