# LyME – Lyric Motion Editor v1.0

**ブラウザで動く歌詞アニメーション作成ツール**

透過PNG連番・MP4動画として書き出せる、ニコニコ動画・YouTube向け歌詞テロップ制作ツールです。

---

## 📺 デモ動画

> ニコニコ動画：[sm46490357](https://www.nicovideo.jp/watch/sm46490357)

---

## ✨ 主な機能

- **100種類以上のアニメーション**（フェード・スライド・ジッター・バラバラ集合・文字円形 etc.）
- **縦書き対応**（上中下揃え・Canvas書き出し対応）
- **透過PNG連番書き出し**（ZIP形式・AviUtl向け）
- **MP4動画書き出し**（ニコニコ推奨設定内蔵・背景動画と自動合成）
- **プラグイン対応**（.jsファイルでアニメーションを追加）
- **プロジェクト保存/読み込み**（プラグインも含めてJSON保存）
- **LRCファイル対応**（読み込み・作成）
- **タップ入力**（再生しながらタイミング入力）
- **音声解析**（ビート検出・無音区間からの自動タイミング生成）

---

## 📦 ダウンロード

[**Releases**](../../releases) から `LyME_v1.0.zip` をダウンロードしてください。

### 同梱ファイル

| ファイル | 説明 |
|---|---|
| `start.exe` | 起動ファイル（エンコード機能使用時 |
| `ffmpeg.exe` | 動画エンコード時に使用 |
| `lyric-motion-editor.html` | メインエディタ |
| `lrc-maker.html` | LRCファイル作成ツール |
| `plugin-sample-1.js` | サンプルプラグイン1 |
| `plugin-sample-2.js` | サンプルプラグイン2 |
| `LyME_Manual.pdf` | 動作仕様・セキュリティガイド |
| `LICENSE.txt` | GPLv3ライセンス |


> ⚠️ Pythonがインストールされていない場合は [python.org](https://www.python.org/downloads/) からインストールしてください。

---

## 🚀 使い方

### PNG書き出しまで（ランチャー不要）

1. `lyric-motion-editor.html` をダブルクリックしてブラウザで開く
2. 歌詞・タイミング・アニメーションを設定
3. 「透過連番PNGで書き出す」からZIPをダウンロード
4. AviUtlにドラッグ＆ドロップ

### MP4動画書き出し

1. `start.exe` をダブルクリックして起動
2. 「ブラウザで開く」をクリック
3. 背景動画を読み込んで歌詞を設定
4. 「動画書き出し」からMP4を生成

---

## 🔌 プラグイン

`.js` ファイルでオリジナルアニメーションを追加できます。

```js
registerAnimation({
  key:      'myEffect',
  name:     'マイエフェクト',
  category: 'カスタム',
  charBased: false,
  defaults: { inDur: 0.5, outDur: 0.3 },
  compute(p, inT, outT, local, dur) {
    return { opacity: inT, tx: 0, ty: 0, scale: 1, rotate: 0 };
  }
});
```

プラグインはプロジェクトファイル（JSON）に保存されるため、別PCでも自動で復元されます。

> ⚠️ 信頼できるソースのプラグインのみ使用してください。

---

## 🔒 セキュリティ

| 対策 | 内容 |
|---|---|
| CORS制限 | APIアクセスを127.0.0.1のみに限定 |
| CSRF対策 | Origin/Refererヘッダーで外部からのAPI呼び出しを拒否 |
| パストラバーサル対策 | `../` を含むパスを拒否・保存拡張子を制限 |
| コマンドインジェクション対策 | ffmpegをリスト形式で呼び出し（shell=False） |
| プラグイン警告 | 読み込み前に確認ダイアログを表示 |

### start.exe について

`start.exe` は `launcher.py`（このリポジトリに公開）を PyInstaller でビルドしたものです。
ウイルス対策ソフトに誤検知される場合がありますが、ソースコードはすべてこのリポジトリで確認できます。

Windowsの警告が表示された場合は「詳細情報」→「実行」で起動できます。

---

## 🔨 自分でビルドする

Python 3.x がインストールされている場合、`launcher.py` のソースコードから `start.exe` を生成できます。

```
pip install pyinstaller
pyinstaller --onefile --noconsole --name "start" launcher.py
```

ffmpeg.exe は [gyan.dev](https://www.gyan.dev/ffmpeg/builds/) からダウンロードして同じフォルダに配置してください。

---

## 📄 ライセンス

[GPLv3](LICENSE.txt)

本ツールは [ffmpeg](https://ffmpeg.org/)（GPLv2+）を使用しています。

---
---

## ⚠️ 免責事項

本ソフトウェアは現状のまま提供されます。使用によって生じたいかなる損害についても、作者は責任を負いません。

- 動作環境や設定によっては正常に動作しない場合があります
- ウイルス対策ソフトによって `start.exe` が誤検知される場合があります
- 本ツールで作成したコンテンツの著作権・使用権はご自身で管理してください
- 外部サービス（lrclib.net 等）の利用はそれぞれの利用規約に従ってください

> This software is provided "as is" without warranty of any kind.  
> The author is not responsible for any damages arising from the use of this software.

---

## 🙏 謝辞

- [ffmpeg](https://ffmpeg.org/) – 動画エンコード
- [JSZip](https://stuk.github.io/jszip/) – ZIP生成
- [lrclib.net](https://lrclib.net/) – 歌詞データベース
