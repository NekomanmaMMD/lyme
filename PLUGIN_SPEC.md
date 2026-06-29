# リリックモーション プラグイン 仕様書

## ファイル形式

`.js` ファイル。`registerAnimation({...})` を1ファイルに複数書けます。

---

## ライン単位アニメーション（行全体を1ブロックで動かす）

```js
registerAnimation({
  key:      'myAnim',        // 内部キー（英数字・ハイフン・アンダースコア、一意）
  name:     '表示名',         // ギャラリーに表示
  category: 'カスタム',       // ギャラリーのカテゴリ
  desc:     '説明文',         // ギャラリーの説明
  defaults: {
    inDur:  0.4,             // 必須
    outDur: 0.3,             // 必須
    myParam: 100,            // 任意のパラメータ
  },
  params: [                  // UIスライダー定義（省略可）
    { key:'myParam', label:'パラメータ名', min:0, max:200, step:5, suffix:'px' }
  ],

  compute(p, inT, outT, local, dur) {
    // p      : animParams (defaults + ユーザー設定)
    // inT    : 入場進行度 0→1（イージング済み）
    // outT   : 退場進行度 0→1（退場前は 0）
    // local  : ライン開始からの秒数
    // dur    : ラインの長さ（秒）
    return {
      opacity: 1,   // 0.0〜1.0
      tx: 0,        // X移動（px）
      ty: 0,        // Y移動（px）
      scale: 1,     // 拡大率
      rotate: 0,    // 回転（度）
    };
  },
});
```

---

## 文字単位アニメーション（1文字ずつ独立して動かす）

```js
registerAnimation({
  key:      'myCharAnim',
  name:     '表示名',
  category: 'カスタム',
  desc:     '説明文',
  charBased: true,           // ← これで文字単位モードになる
  defaults: {
    charStagger: 0.05,       // 文字ごとの時間ズレ（秒）
    charInDur:   0.4,        // 1文字の入場時間（秒）
    outDur:      0.3,        // 退場全体時間（秒）
    myParam:     1.5,
  },
  params: [
    { key:'charStagger', label:'文字の間隔', min:0.01, max:0.3, step:0.01, suffix:'s' },
    { key:'charInDur',   label:'入場時間',   min:0.1,  max:2.0, step:0.05, suffix:'s' },
    { key:'outDur',      label:'退場時間',   min:0.05, max:3.0, step:0.05, suffix:'s' },
    { key:'myParam',     label:'パラメータ', min:0.5,  max:5.0, step:0.1 },
  ],

  computeChar(p, w, outT, charIndex, totalChars, local) {
    // p          : animParams
    // w          : この文字の入場進行度 0→1
    // outT       : 退場進行度 0→1（全文字共通）
    // charIndex  : 文字番号（0始まり）
    // totalChars : 総文字数
    // local      : ライン開始からの秒数
    return { opacity: 1, tx: 0, ty: 0, scale: 1, rotate: 0 };
  },
});
```

---

## イージングについて

`compute` に渡される `inT` / `outT` はすでにイージング適用済みです。
ユーザーがパネルで「イージング」を変えるとその結果が渡ります。

自前でイージングをかける場合は `p._inTRaw` / `p._outTRaw`（リニア値）を使ってください。

---

## カテゴリ一覧

| 値 | ギャラリーの見出し |
|---|---|
| `'フェード系'`   | フェード系 |
| `'スライド系'`   | スライド系 |
| `'ポップ系'`     | ポップ系 |
| `'エフェクト'`   | エフェクト |
| `'Adobe風'`      | Adobe風（文字単位） |
| `'カスタム'`     | カスタム（プラグイン） |

---

## suffix（単位）一覧

`'s'`（秒）、`'px'`（ピクセル）、`'deg'`（度）、`'x'`（倍率）、
`'%'`（パーセント）、省略可（単位なし）

---

## ファイルに複数定義する場合

```js
registerAnimation({ key:'animA', ... });
registerAnimation({ key:'animB', ... });
registerAnimation({ key:'animC', charBased:true, ... });
```

1ファイルにいくつでも書けます。

---

## 注意事項

- `key` は既存のものと重複しないようにしてください
  - 既存キー: `fade`, `slide`, `scale`, `typewriter`, `rotateIn`, `bounce`, `shake`,
    `kickPop`, `glitchSlide`, `riseFade`, `jitterChar`, `charPulse`, `charRotate`,
    `charColor`, `charZigzag`, `charScatter`, `charCircle`, `fall`, `wave`, `glitch`, `zoomBlur`
- 文字単位アニメーション（`charBased: true`）は退場アニメーションとして選択できません
- `compute` / `computeChar` でエラーが出ると該当行のプレビューが止まります
  （他の行には影響しません）
