/**
 * リリックモーション サンプルプラグイン
 * 「ネオンフリッカー」「スタンプイン」の2種を追加します
 */

// ─────────────────────────────────────────────
// アニメーション①：ネオンフリッカー
// チカチカと点滅しながら登場・退場するネオンサイン風
// ─────────────────────────────────────────────
registerAnimation({
  key: 'neonFlicker',
  name: 'ネオンフリッカー',
  category: 'カスタム',
  desc: 'ネオンサインのようにちかちかしながら登場・退場',
  defaults: { inDur: 0.6, outDur: 0.4, flickers: 5 },
  params: [
    { key: 'inDur',    label: '入場時間',     min: 0.1, max: 3.0, step: 0.05, suffix: 's' },
    { key: 'outDur',   label: '退場時間',     min: 0.1, max: 3.0, step: 0.05, suffix: 's' },
    { key: 'flickers', label: '点滅回数',     min: 1,   max: 20,  step: 1 },
  ],
  compute(p, inT, outT, local, dur) {
    const flickers = p.flickers || 5;

    let opacity;
    if(outT > 0){
      // 退場: ランダムっぽくちかちかして消える
      const flick = Math.sin(outT * flickers * Math.PI * 2) * 0.5 + 0.5;
      opacity = (1 - outT) * (outT > 0.8 ? flick : 1);
    } else {
      // 入場: inT が上がるにつれ点滅しながら安定する
      const flick = Math.abs(Math.sin(inT * flickers * Math.PI));
      opacity = inT < 0.7 ? inT * flick : inT;
    }

    return { opacity: Math.max(0, Math.min(1, opacity)), tx: 0, ty: 0, scale: 1, rotate: 0 };
  },
});

// ─────────────────────────────────────────────
// アニメーション②：スタンプイン
// 上から「ドン！」と落ちてきてわずかに潰れるスタンプ風
// ─────────────────────────────────────────────
registerAnimation({
  key: 'stampIn',
  name: 'スタンプイン',
  category: 'カスタム',
  desc: '上から「ドン！」と落ちてきてバウンドするスタンプ風登場',
  defaults: { inDur: 0.38, outDur: 0.25, dropDist: 120, squash: 0.25 },
  params: [
    { key: 'inDur',    label: '入場時間',   min: 0.1, max: 2.0, step: 0.05, suffix: 's' },
    { key: 'outDur',   label: '退場時間',   min: 0.1, max: 2.0, step: 0.05, suffix: 's' },
    { key: 'dropDist', label: '落下距離',   min: 20,  max: 400, step: 10,   suffix: 'px' },
    { key: 'squash',   label: '潰れ強さ',   min: 0,   max: 0.8, step: 0.05 },
  ],
  compute(p, inT, outT, local, dur) {
    const dist   = p.dropDist || 120;
    const squash = p.squash   || 0.25;

    if(outT > 0){
      // 退場: 上に飛んでフェード
      return { opacity: 1 - outT, tx: 0, ty: -outT * 40, scale: 1 - outT * 0.3, rotate: 0 };
    }

    // 入場: 落下 → 着地でつぶれる → バウンド1回
    // inT: 0→1
    let ty, scaleX, scaleY;

    if(inT < 0.6){
      // 落下フェーズ（easeIn的に加速）
      const t = inT / 0.6;
      ty = -(1 - t * t) * dist;
      scaleX = 1;
      scaleY = 1;
    } else if(inT < 0.75){
      // 着地・潰れフェーズ
      const t = (inT - 0.6) / 0.15;
      ty = 0;
      scaleX = 1 + squash * t;
      scaleY = 1 - squash * t;
    } else if(inT < 0.88){
      // バウンドフェーズ（少し浮く）
      const t = (inT - 0.75) / 0.13;
      ty = -Math.sin(t * Math.PI) * dist * 0.15;
      scaleX = 1 + squash * (1 - t);
      scaleY = 1 - squash * (1 - t);
    } else {
      // 安定フェーズ
      ty = 0;
      scaleX = 1;
      scaleY = 1;
    }

    // scale は scaleX/scaleY 平均で近似（本エンジンはscale単体のみ）
    const scale = (scaleX + scaleY) / 2;
    const opacity = Math.min(1, inT * 5); // すぐフェードイン

    return { opacity, tx: 0, ty, scale, rotate: 0 };
  },
});
