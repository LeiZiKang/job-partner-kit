// Job Partner v3 — Maimai Web Action Driver (read / accept / reply with DOM + screenshot verification)
// Injected ARGS: { mode: "read"|"reply", contact: string, accept?: boolean, msg?: string, dedupeToken?: string, force?: boolean, evidencePath?: string }
const cfg = typeof ARGS === 'object' && ARGS ? ARGS : {};
const task = await taskSpace(`JPMaimai_${Date.now()}`);

async function findContact(p, name) {
  await p.mouse.move(500, 500);
  for (let i = 0; i < 4; i++) await p.mouse.wheel(0, -500);
  await p.waitForTimeout(400);
  for (let attempt = 0; attempt < 7; attempt++) {
    const hit = await p.evaluate((target) => {
      const vh = window.innerHeight;
      const els = [...document.querySelectorAll('div, li')].filter(el => {
        const r = el.getBoundingClientRect();
        return r.width >= 160 && r.width <= 350 && r.height >= 44 && r.height <= 105 && r.top >= 80 && r.bottom <= vh - 10 && r.left >= 280 && r.left < 720;
      });
      for (const el of els) {
        const txt = (el.innerText || '').trim().replace(/\s+/g, ' ');
        if (txt.includes(target) && txt.length < 200) {
          const r = el.getBoundingClientRect();
          return { x: Math.round(r.left + r.width / 2), y: Math.round(r.top + r.height / 2), right: Math.round(r.right), preview: txt.slice(0, 120) };
        }
      }
      return null;
    }, name);
    if (hit) return hit;
    await p.mouse.move(500, 600);
    await p.mouse.wheel(0, 420);
    await p.waitForTimeout(600);
  }
  return null;
}

async function readRightPane(p, hitRight) {
  return await p.evaluate((hr) => {
    const rightEls = [...document.querySelectorAll('div, section, main')].filter(el => {
      const r = el.getBoundingClientRect();
      return r.left >= hr - 20 && r.width >= 350 && r.height >= 200;
    });
    rightEls.sort((a, b) => (b.getBoundingClientRect().width * b.getBoundingClientRect().height) - (a.getBoundingClientRect().width * a.getBoundingClientRect().height));
    const raw = rightEls[0] ? rightEls[0].innerText : '';
    const clean = raw.split('[微笑]')[0].trim();
    const agreeEl = [...document.querySelectorAll('button'), ...document.querySelectorAll('a, span, div')].find(el => {
      const r = el.getBoundingClientRect();
      return r.left >= hr && r.top > 60 && r.width >= 24 && r.width <= 140 && r.height >= 18 && r.height <= 56 && (el.innerText || '').trim() === '同意' && el.children.length <= 3;
    });
    const inp = [...document.querySelectorAll('textarea, [contenteditable="true"]')].find(el => {
      const r = el.getBoundingClientRect();
      return r.left >= hr - 20 && r.width > 200 && r.height > 24;
    });
    const send = [...document.querySelectorAll('button, a, span, div')].find(el => {
      const r = el.getBoundingClientRect();
      return r.left >= hr && r.width >= 22 && r.width < 130 && r.height >= 18 && r.height <= 55 && (el.innerText || '').trim() === '发送' && el.children.length <= 2;
    });
    const ar = agreeEl ? agreeEl.getBoundingClientRect() : null;
    const ir = inp ? inp.getBoundingClientRect() : null;
    const sr = send ? send.getBoundingClientRect() : null;
    return {
      text: clean.slice(0, 2200),
      hasAgreeBtn: Boolean(ar),
      agreePos: ar ? { x: Math.round(ar.left + ar.width / 2), y: Math.round(ar.top + ar.height / 2) } : null,
      hasResumeSent: raw.includes('已发送简历') || raw.includes('你们现在可以对话了'),
      inputPos: ir ? { x: Math.round(ir.left + 80), y: Math.round(ir.top + 35) } : null,
      inputText: inp ? (inp.innerText || inp.value || '').trim() : '',
      sendPos: sr ? { x: Math.round(sr.left + sr.width / 2), y: Math.round(sr.top + sr.height / 2) } : null
    };
  }, hitRight);
}

try {
  const p = task.page('p1');
  await p.goto('https://maimai.cn/chat', { timeout: 30000, waitUntil: 'domcontentloaded' }).catch(() => {});
  await p.waitForSelector('.ReactVirtualized__List', { timeout: 10000 }).catch(() => {});
  await p.waitForTimeout(2500);

  const hit = await findContact(p, cfg.contact);
  if (!hit) {
    console.log('JP_RESULT', JSON.stringify({ ok: false, error: 'contact_not_found', contact: cfg.contact }));
  } else {
    await p.mouse.click(hit.x, hit.y);
    await p.waitForTimeout(2200);
    let state = await readRightPane(p, hit.right);

    if (cfg.mode === 'read') {
      if (cfg.evidencePath) await p.screenshot({ path: cfg.evidencePath });
      console.log('JP_RESULT', JSON.stringify({ ok: true, mode: 'read', contact: cfg.contact, preview: hit.preview, hasAgreeBtn: state.hasAgreeBtn, hasResumeSent: state.hasResumeSent, text: state.text, evidence: cfg.evidencePath || '' }));
    } else {
      let accepted = false;
      if (cfg.accept && state.hasAgreeBtn && state.agreePos) {
        await p.mouse.click(state.agreePos.x, state.agreePos.y);
        await p.waitForTimeout(2200);
        state = await readRightPane(p, hit.right);
        accepted = state.hasResumeSent;
      }

      const token = cfg.dedupeToken || (cfg.msg ? cfg.msg.slice(0, 14) : '');
      const alreadySent = !cfg.force && Boolean(token && state.text.includes(token));
      let sent = false;
      if (cfg.msg && !alreadySent && state.inputPos && state.sendPos) {
        await p.mouse.click(state.inputPos.x, state.inputPos.y);
        await p.waitForTimeout(350);
        await p.keyboard.insertText(cfg.msg);
        await p.waitForTimeout(450);
        await p.mouse.click(state.sendPos.x, state.sendPos.y);
        await p.waitForTimeout(2000);
        state = await readRightPane(p, hit.right);
        const probe = cfg.msg.slice(0, 14);
        sent = (state.text.includes(probe) || state.text.includes(token)) && state.inputText.length === 0;
      }

      if (cfg.evidencePath) await p.screenshot({ path: cfg.evidencePath });
      console.log('JP_RESULT', JSON.stringify({
        ok: true,
        mode: 'reply',
        contact: cfg.contact,
        accepted,
        hasResumeSent: state.hasResumeSent,
        alreadySent,
        sent,
        inputCleared: state.inputText.length === 0,
        evidence: cfg.evidencePath || ''
      }));
    }
  }
} catch (e) {
  console.log('JP_RESULT', JSON.stringify({ ok: false, error: String(e.message || e) }));
} finally {
  await Promise.race([task.finish({ keep: [] }), new Promise(r => setTimeout(r, 6000))]).catch(() => {});
}
process.exit(0);
