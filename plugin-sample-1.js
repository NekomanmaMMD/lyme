// ================================================
// カスタムプラグイン サンプル1: 波・光沢系
// ================================================
// category を省略 → 自動で「カスタム」タブに入る

// ── 1. 波打ち登場 ──────────────────────────────
registerAnimation({
  key:      'waveIn',
  name:     '波打ち登場',
  category: 'サンプル1',
  desc:     '文字が波のようにうねりながら登場します',
  charBased: true,
  defaults: { inDur: 0.6, outDur: 0.3, charStagger: 0.07, waveAmp: 40 },

  computeChar(p, inT, outT, charIndex, totalChars, local){
    const stagger    = p.charStagger ?? 0.07;
    const charInDur  = p.inDur      ?? 0.6;
    const waveAmp    = p.waveAmp    ?? 40;
    const outDur     = p.outDur     ?? 0.3;

    const charStart = charIndex * stagger;
    const charLocal = local - charStart;
    if(charLocal < 0) return { opacity: 0, tx: 0, ty: waveAmp, scale: 0.5, rotate: 0 };

    const t = Math.min(1, charLocal / charInDur);
    // ease out cubic
    const e = 1 - Math.pow(1 - t, 3);
    // 波の位相：右の文字ほど遅れて上から落ちてくる
    const ty = waveAmp * (1 - e);
    // 横方向に軽く揺れる
    const tx = Math.sin(charLocal * Math.PI * 2) * 8 * (1 - e);

    const opacity = Math.min(1, t * 2) * (1 - Math.min(1, outT * 2));
    return { opacity, tx, ty, scale: 0.7 + 0.3 * e, rotate: 0 };
  }
});

// ── 2. 光沢スライドイン ─────────────────────────
registerAnimation({
  key:      'glossSlide',
  name:     '光沢スライドイン',
  category: 'サンプル1',
  desc:     '下からスライドしながら光沢が走る演出',
  charBased: false,
  defaults: { inDur: 0.5, outDur: 0.4, slideY: 80 },

  compute(p, inT, outT, local, dur){
    const slideY = p.slideY ?? 80;
    // ease out expo
    const e = inT === 0 ? 0 : 1 - Math.pow(2, -10 * inT);
    const ty = slideY * (1 - e);
    const opacity = Math.min(1, inT * 3) * (1 - outT);
    // 光沢：inTが0.3〜0.6のときscaleがほんの少し大きくなる
    const gloss = inT > 0.3 && inT < 0.6
      ? 1 + Math.sin((inT - 0.3) / 0.3 * Math.PI) * 0.06
      : 1;
    return { opacity, tx: 0, ty, scale: gloss, rotate: 0 };
  }
});

// ── 3. ランダム飛び散り集合 ─────────────────────
registerAnimation({
  key:      'scatter',
  name:     'バラバラ集合',
  category: 'サンプル1',
  desc:     '文字がランダムな方向から飛んできて集まります',
  charBased: true,
  defaults: { inDur: 0.7, outDur: 0.4, charStagger: 0.05, spread: 200 },

  computeChar(p, inT, outT, charIndex, totalChars, local){
    const stagger  = p.charStagger ?? 0.05;
    const charInDur= p.inDur       ?? 0.7;
    const spread   = p.spread      ?? 200;
    const outDur   = p.outDur      ?? 0.4;

    const charStart = charIndex * stagger;
    const charLocal = local - charStart;
    if(charLocal < 0) return { opacity: 0, tx: 0, ty: 0, scale: 0, rotate: 0 };

    const t = Math.min(1, charLocal / charInDur);
    const e = 1 - Math.pow(1 - t, 2); // ease out quad

    // 文字ごとにシード値で方向をランダムに決める（再現性あり）
    const seed   = (charIndex * 2654435761) >>> 0;
    const angle  = (seed % 360) * Math.PI / 180;
    const startX = Math.cos(angle) * spread;
    const startY = Math.sin(angle) * spread;

    const tx = startX * (1 - e);
    const ty = startY * (1 - e);
    const rotate = ((seed % 60) - 30) * (1 - e);
    const opacity = Math.min(1, t * 2) * (1 - Math.min(1, outT * 2.5));
    return { opacity, tx, ty, scale: 0.3 + 0.7 * e, rotate };
  }
});
