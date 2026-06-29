// ================================================
// カスタムプラグイン サンプル2: タイポ・フィルム系
// ================================================

// ── 1. タイプライター打鍵（文字単位） ──────────
registerAnimation({
  key:      'typeClick',
  name:     'タイプ打鍵',
  category: 'サンプル2',
  desc:     '1文字ずつタイプライターのように打ち込まれます',
  charBased: true,
  defaults: { inDur: 0.05, outDur: 0.3, charStagger: 0.1 },

  computeChar(p, inT, outT, charIndex, totalChars, local){
    const stagger   = p.charStagger ?? 0.1;
    const charInDur = p.inDur       ?? 0.05;

    const charStart = charIndex * stagger;
    const charLocal = local - charStart;
    if(charLocal < 0) return { opacity: 0, tx: 0, ty: 0, scale: 1, rotate: 0 };

    const t = Math.min(1, charLocal / charInDur);
    // 打鍵直後に少し下に沈んでから戻る
    const bounce = charLocal < 0.08
      ? Math.sin(charLocal / 0.08 * Math.PI) * 6
      : 0;
    const opacity = t >= 1 ? (1 - Math.min(1, outT * 2)) : t * 8;
    return { opacity: Math.min(1, opacity), tx: 0, ty: bounce, scale: 1, rotate: 0 };
  }
});

// ── 2. フィルムノイズ登場 ──────────────────────
registerAnimation({
  key:      'filmGrain',
  name:     'フィルムノイズ',
  category: 'サンプル2',
  desc:     'フィルムのようにガタついて登場します',
  charBased: false,
  defaults: { inDur: 0.6, outDur: 0.4 },

  compute(p, inT, outT, local, dur){
    const inDur = p.inDur ?? 0.6;
    // ガタつき：乱数的な位置ずれ（localで変化）
    const shake = inT < 1
      ? (Math.sin(local * 47) * 6 + Math.sin(local * 31) * 4) * (1 - inT)
      : 0;
    // フィルム縦揺れ
    const jitterY = inT < 1
      ? Math.sin(local * 73) * 8 * (1 - inT)
      : 0;
    const opacity = Math.min(1, inT * 2.5) * (1 - outT);
    return { opacity, tx: shake, ty: jitterY, scale: 1, rotate: 0 };
  }
});

// ── 3. ネオン点滅登場 ──────────────────────────
registerAnimation({
  key:      'neonFlicker',
  name:     'ネオン点滅',
  category: 'サンプル2',
  desc:     'ネオンサインのように点滅しながら光ります',
  charBased: false,
  defaults: { inDur: 0.8, outDur: 0.5 },

  compute(p, inT, outT, local, dur){
    // 点滅パターン：inT の前半で断続的に光る
    let opacity = 0;
    if(inT < 0.15)      opacity = inT < 0.07 ? 1 : 0;          // 最初のフラッシュ
    else if(inT < 0.35) opacity = inT < 0.25 ? 1 : 0;          // 2回目
    else if(inT < 0.55) opacity = inT < 0.48 ? 1 : 0;          // 3回目（長め）
    else                opacity = 1;                             // 安定点灯

    opacity *= (1 - outT);

    // 安定後も微細なフリッカー
    if(inT >= 0.55){
      const flicker = 0.95 + Math.sin(local * 180) * 0.05;
      opacity *= flicker;
    }

    return { opacity, tx: 0, ty: 0, scale: 1, rotate: 0 };
  }
});

// ── 4. スタンプ押印 ───────────────────────────
registerAnimation({
  key:      'stamp',
  name:     'スタンプ押印',
  category: 'サンプル2',
  desc:     'ドンっとスタンプを押すように登場します',
  charBased: false,
  defaults: { inDur: 0.25, outDur: 0.3 },

  compute(p, inT, outT, local, dur){
    const inDur = p.inDur ?? 0.25;
    // 大きく→縮む→ちょっと戻る（バウンス）
    let scale = 1;
    if(inT < 0.5){
      // 押しつける：大→小
      scale = 1 + (1 - inT * 2) * 1.5;
    } else {
      // はね返り
      const b = (inT - 0.5) * 2;
      scale = 1 + Math.sin(b * Math.PI) * 0.08;
    }
    const opacity = Math.min(1, inT * 8) * (1 - outT);
    return { opacity, tx: 0, ty: 0, scale, rotate: 0 };
  }
});
