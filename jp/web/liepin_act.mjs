// Job Partner v3 — Liepin Web Action Driver (read / accept-resume-only / reply with DOM + screenshot verification)
// Injected ARGS: { mode: "read"|"reply", contact: string, acceptResume?: boolean, msg?: string, dedupeToken?: string, force?: boolean, evidencePath?: string }
// Safety: NEVER auto-clicks 交换微信号 / 微信 consent buttons.
const cfg = typeof ARGS === 'object' && ARGS ? ARGS : {};
const task = await taskSpace(`JPLiepin_${Date.now()}`);

async function readDrawer(p) {
  return await p.evaluate(() => {
    const modal = document.querySelector('.im-ui-modal, .ant-im-modal, [class*="im-ui-chat"], [class*="im-container"]');
    const text = modal ? modal.innerText.trim() : '';
    const inp = [...document.querySelectorAll('textarea, [contenteditable="true"]')].find(el => {
      const r = el.getBoundingClientRect();
      return r.width > 180 && r.height > 24 && r.left > 400;
    });
    const sendBtn = [...document.querySelectorAll('button, span, div')].find(el => {
      const r = el.getBoundingClientRect();
      return r.left > 600 && r.width >= 30 && r.width <= 110 && r.height >= 20 && r.height <= 45 && (el.innerText || '').trim() === '发送' && el.children.length === 0;
    });
    // Only match a resume-card '同意' button (strictly excluding WeChat cards)
    let resumeAgree = null;
    const agreeBtns = [...document.querySelectorAll('button, span, div')].filter(el => {
      const r = el.getBoundingClientRect();
      return r.left > 450 && r.width >= 30 && r.width <= 110 && r.height >= 20 && r.height <= 45 && (el.innerText || '').trim() === '同意' && el.children.length === 0;
    });
    for (const btn of agreeBtns) {
      const cardText = (btn.closest('div')?.parentElement?.innerText || '');
      if (/简历/.test(cardText) && !/微信|手机/.test(cardText)) {
        const r = btn.getBoundingClientRect();
        resumeAgree = { x: Math.round(r.left + r.width / 2), y: Math.round(r.top + r.height / 2) };
        break;
      }
    }
    const ir = inp ? inp.getBoundingClientRect() : null;
    const sr = sendBtn ? sendBtn.getBoundingClientRect() : null;
    return {
      text: text.slice(0, 2200),
      resumeAgree,
      inputPos: ir ? { x: Math.round(ir.left + 60), y: Math.round(ir.top + 20) } : null,
      inputText: inp ? (inp.value || inp.innerText || '').trim() : '',
      sendPos: sr ? { x: Math.round(sr.left + sr.width / 2), y: Math.round(sr.top + sr.height / 2) } : null
    };
  });
}

try {
  const p = task.page('p1');
  await p.goto('https://c.liepin.com/', { timeout: 30000, waitUntil: 'domcontentloaded' }).catch(() => {});
  await p.waitForSelector('.im-ui-basic-entry', { timeout: 10000 }).catch(() => {});
  await p.waitForTimeout(2000);
  await p.evaluate(() => {
    if (!document.querySelector('.im-ui-contact-list-item')) {
      document.querySelector('.im-ui-basic-entry')?.click();
    }
  });
  await p.waitForTimeout(2500);

  const hit = await p.evaluate((target) => {
    const it = [...document.querySelectorAll('.im-ui-contact-list-item')].find(el => (el.innerText || '').includes(target));
    if (!it) return null;
    const r = it.getBoundingClientRect();
    return { x: Math.round(r.left + r.width / 2), y: Math.round(r.top + r.height / 2), preview: (it.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 120) };
  }, cfg.contact);

  if (!hit) {
    console.log('JP_RESULT', JSON.stringify({ ok: false, error: 'contact_not_found', contact: cfg.contact }));
  } else {
    await p.mouse.click(hit.x, hit.y);
    await p.waitForTimeout(1800);
    let state = await readDrawer(p);

    if (cfg.mode === 'read') {
      if (cfg.evidencePath) await p.screenshot({ path: cfg.evidencePath });
      console.log('JP_RESULT', JSON.stringify({ ok: true, mode: 'read', contact: cfg.contact, preview: hit.preview, hasResumeAgree: Boolean(state.resumeAgree), text: state.text, evidence: cfg.evidencePath || '' }));
    } else {
      let acceptedResume = false;
      if (cfg.acceptResume && state.resumeAgree) {
        await p.mouse.click(state.resumeAgree.x, state.resumeAgree.y);
        await p.waitForTimeout(2000);
        state = await readDrawer(p);
        acceptedResume = !state.resumeAgree;
      }

      const probe = cfg.dedupeToken || (cfg.msg ? cfg.msg.slice(0, 14) : '');
      const alreadySent = !cfg.force && Boolean(probe && state.text.includes(probe));
      let sent = false;
      if (cfg.msg && !alreadySent && state.inputPos) {
        await p.mouse.click(state.inputPos.x, state.inputPos.y);
        await p.waitForTimeout(350);
        await p.keyboard.insertText(cfg.msg);
        await p.waitForTimeout(450);
        await p.keyboard.press('Enter');
        await p.waitForTimeout(1800);
        state = await readDrawer(p);
        sent = state.text.includes(cfg.msg.slice(0, 14)) && state.inputText.length === 0;
        if (!sent && state.sendPos) {
          await p.mouse.click(state.sendPos.x, state.sendPos.y);
          await p.waitForTimeout(1800);
          state = await readDrawer(p);
          sent = state.text.includes(cfg.msg.slice(0, 14)) && state.inputText.length === 0;
        }
      }

      if (cfg.evidencePath) await p.screenshot({ path: cfg.evidencePath });
      console.log('JP_RESULT', JSON.stringify({
        ok: true,
        mode: 'reply',
        contact: cfg.contact,
        acceptedResume,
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
