/**
 * リリックモーション プラグイン テンプレート（文字単位アニメーション）
 * ============================================================
 * 1文字ずつ独立して動かすタイプのアニメーションです。
 * ジッター登場・パルス登場・文字分解などと同じ種類です。
 *
 * ※ 文字単位アニメーションは退場アニメーションとして選択できません
 *    （入場時のみ有効）
 * ============================================================
 */

registerAnimation({

  key: 'myCharBounce',
  name: 'キャラバウンス（カスタム）',
  category: 'カスタム1',
  desc: '1文字ずつバウンドしながら順番に登場するカスタムアニメーション',

  /** charBased: true にすると文字単位モードになります */
  charBased: true,

  defaults: {
    charStagger: 0.05,  // 文字ごとの時間ズレ（秒）
    charInDur:   0.4,   // 1文字の入場時間（秒）
    outDur:      0.3,   // 退場全体時間（秒）
    peakScale:   1.8,   // バウンドのピーク倍率
  },

  params: [
    { key: 'charStagger', label: '文字の間隔', min: 0.01, max: 0.3,  step: 0.01, suffix: 's' },
    { key: 'charInDur',   label: '入場時間',   min: 0.1,  max: 1.5,  step: 0.05, suffix: 's' },
    { key: 'outDur',      label: '退場時間',   min: 0.05, max: 3.0,  step: 0.05, suffix: 's' },
    { key: 'peakScale',   label: 'バウンド倍率', min: 1.0, max: 4.0, step: 0.1  },
  ],

  /**
   * 文字単位のアニメーション計算関数
   * @param {object} p          - animParams
   * @param {number} w          - この文字の進行度 0.0→1.0（charTimingWindow相当）
   *                              0=まだ登場していない, 1=完全に登場した
   * @param {number} outT       - 退場の進行度 0.0→1.0
   * @param {number} charIndex  - 文字のインデックス（0始まり）
   * @param {number} totalChars - 総文字数
   * @param {number} local      - ライン開始からの経過時間（秒）
   * @returns {{ opacity, tx, ty, scale, rotate }}
   */
  computeChar(p, w, outT, charIndex, totalChars, local) {
    const peak = p.peakScale || 1.8;

    // w: 0→1 でこの文字が登場する。0.5のとき最大スケール、1で通常サイズに落ち着く
    let scale   = 1;
    let opacity = 1;
    let ty      = 0;

    if(outT > 0){
      // 退場: フェードアウト
      opacity = 1 - outT;
    } else {
      // 入場: w=0→0.5 で peak まで拡大、w=0.5→1 で 1.0 に縮小
      opacity = Math.min(1, w * 3);
      if(w < 0.5){
        scale = 1 + (peak - 1) * (w / 0.5);
      } else {
        scale = peak - (peak - 1) * ((w - 0.5) / 0.5);
      }
      // わずかに上から降りてくる動き
      ty = (1 - Math.min(1, w * 2)) * -20;
    }

    return { opacity, tx: 0, ty, scale, rotate: 0 };
  },

});

/*
  ── w（進行度）について ────────────────────────────────────────
  w は charTimingWindow() が計算する値で、
  この文字が「いつ登場するか」を charStagger で時間をずらした結果です。

  例: charStagger=0.05, charInDur=0.4 のとき
    0文字目: local=0.0〜0.4 で w: 0→1
    1文字目: local=0.05〜0.45 で w: 0→1
    2文字目: local=0.10〜0.50 で w: 0→1
    ...

  ── 退場の扱い ────────────────────────────────────────────────
  outT は全文字で共通の値です（文字ごとにずらしたい場合は local を使って
  自分で計算してください）。
*/
