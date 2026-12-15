// Job Partner Kit — Unified Web-First Read-Only Inbox Scanner (Ego Browser)
// Injected ARGS: { space?: string, platforms?: string[] }
// Prints a single `JP_RESULT <json>` line and exits cleanly.
const cfg = typeof ARGS === 'object' && ARGS ? ARGS : {};
const spaceName = cfg.space || `JPInbox_${Date.now()}`;
const want = new Set((cfg.platforms && cfg.platforms.length ? cfg.platforms : ['maimai', 'liepin', 'boss', 'linkedin']).map(s => s.toLowerCase()));
const task = await taskSpace(spaceName);
const out = { platforms: {}, ts: new Date().toISOString() };

try {
  const p = task.page('p1');

  // 1. Maimai Web (centered virtualized list)
  if (want.has('maimai')) {
    try {
      await p.goto('https://maimai.cn/chat', { timeout: 30000, waitUntil: 'domcontentloaded' }).catch(() => {});
      await p.waitForSelector('.ReactVirtualized__List', { timeout: 10000 }).catch(() => {});
      await p.waitForTimeout(2500);
      out.platforms.maimai = await p.evaluate(() => {
        const url = location.href;
        const body = (document.body?.innerText || '').slice(0, 300);
        if (/\/login|passport|verify|captcha/i.test(url) || !document.querySelector('.ReactVirtualized__List')) {
          return { ok: false, blocked: true, url, snippet: body.slice(0, 120) };
        }
        const rows = [...document.querySelectorAll('.ReactVirtualized__Grid__innerScrollContainer > div')]
          .map(r => (r.innerText || '').replace(/\s+/g, ' ').trim())
          .filter(Boolean);
        const invites = [];
        const conversations = [];
        for (const t of rows) {
          if (/脉脉官方服务|求职小助手|人脉小助手|待处理请求|活动运营官|企业号/.test(t)) continue;
          if (/\[系统推荐\]|急招机会待回复/.test(t)) {
            if (/^\d+\s+/.test(t)) invites.push(t.slice(0, 160));
          } else {
            conversations.push(t.slice(0, 160));
          }
        }
        return { ok: true, blocked: false, total: rows.length, unreadInvites: invites.slice(0, 15), conversations: conversations.slice(0, 15) };
      });
    } catch (e) {
      out.platforms.maimai = { ok: false, error: String(e.message || e).slice(0, 160) };
    }
  }

  // 2. Liepin Web (floating IM drawer via .im-ui-basic-entry)
  if (want.has('liepin')) {
    try {
      await p.goto('https://c.liepin.com/', { timeout: 30000, waitUntil: 'domcontentloaded' }).catch(() => {});
      await p.waitForSelector('.im-ui-basic-entry', { timeout: 10000 }).catch(() => {});
      await p.waitForTimeout(2000);
      const cur = await p.url();
      if (/login|passport|verify|captcha/i.test(cur)) {
        out.platforms.liepin = { ok: false, blocked: true, url: cur };
      } else {
        await p.evaluate(() => {
          if (!document.querySelector('.im-ui-contact-list-item')) {
            document.querySelector('.im-ui-basic-entry')?.click();
          }
        });
        await p.waitForTimeout(2500);
        out.platforms.liepin = await p.evaluate(() => {
          const items = [...document.querySelectorAll('.im-ui-contact-list-item')].slice(0, 20).map(it => {
            const badge = it.querySelector('.ant-im-badge-count')?.getAttribute('title') || '';
            const name = it.querySelector('.im-ui-contact-title-name')?.innerText?.trim() || '';
            const sub = it.querySelector('.im-ui-contact-title-sub')?.innerText?.trim() || '';
            const time = it.querySelector('.contact-time')?.innerText?.trim() || '';
            const msg = it.querySelector('.im-ui-last-message');
            const readSt = msg?.querySelector('.im-ui-message-read-status')?.innerText?.trim() || '';
            const preview = (msg?.innerText || '').replace(/\s+/g, ' ').trim();
            const unread = Boolean(badge && badge !== '0');
            const isReject = /很遗憾|不完全吻合|匹配度不高|未能进入面试|暂不合适/.test(preview);
            return { name, sub, time, unread, badge, readSt, isReject, preview: preview.slice(0, 160) };
          });
          const actionable = items.filter(x => x.unread && !x.isReject);
          const rejections = items.filter(x => x.unread && x.isReject);
          return { ok: true, blocked: false, total: items.length, actionable, rejections, recent: items.slice(0, 8) };
        });
      }
    } catch (e) {
      out.platforms.liepin = { ok: false, error: String(e.message || e).slice(0, 160) };
    }
  }

  // 3. BOSS Web
  if (want.has('boss')) {
    try {
      await p.goto('https://www.zhipin.com/web/geek/chat', { timeout: 30000, waitUntil: 'domcontentloaded' }).catch(() => {});
      await p.waitForSelector('.friend-content, li.friend-item, .geek-item', { timeout: 10000 }).catch(() => {});
      await p.waitForTimeout(2500);
      out.platforms.boss = await p.evaluate(() => {
        const url = location.href;
        const body = (document.body?.innerText || '').replace(/\s+/g, ' ').trim();
        if (/扫码登录|请先登录|滑块验证|安全验证/.test(body.slice(0, 300))) {
          return { ok: false, blocked: true, reason: 'auth_or_captcha', url, snippet: body.slice(0, 120) };
        }
        const items = [...document.querySelectorAll('li.friend-item, .friend-content, .geek-item')].slice(0, 30);
        if (items.length === 0) {
          return { ok: false, blocked: false, reason: 'loading_or_empty', url, snippet: body.slice(0, 120) };
        }
        const rows = items.map(el => {
          const badge = el.querySelector('.notice-badge, .unread-num, .badge-count')?.innerText?.trim() || '';
          const txt = (el.innerText || '').replace(/\s+/g, ' ').trim();
          const isReject = /不完全吻合|不太匹配|暂不合适|很遗憾/.test(txt);
          return { unread: Boolean(badge && badge !== '0'), badge, isReject, txt: txt.slice(0, 160) };
        });
        return {
          ok: true,
          blocked: false,
          total: rows.length,
          unread: rows.filter(r => r.unread && !r.isReject),
          rejections: rows.filter(r => r.isReject).slice(0, 5),
          top8: rows.slice(0, 8)
        };
      });
    } catch (e) {
      out.platforms.boss = { ok: false, error: String(e.message || e).slice(0, 160) };
    }
  }

  // 4. LinkedIn Messaging
  if (want.has('linkedin')) {
    try {
      await p.goto('https://www.linkedin.com/messaging/', { timeout: 30000, waitUntil: 'domcontentloaded' }).catch(() => {});
      await p.waitForSelector('li.msg-conversation-listitem', { timeout: 10000 }).catch(() => {});
      await p.waitForTimeout(2000);
      out.platforms.linkedin = await p.evaluate(() => {
        const url = location.href;
        if (/login|checkpoint|authwall/i.test(url)) return { ok: false, blocked: true, url };
        const items = [...document.querySelectorAll('li.msg-conversation-listitem')].slice(0, 10).map(el => ({
          unread: Boolean(el.querySelector('.notification-badge, .msg-conversation-card__unread-count')),
          txt: (el.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 160)
        }));
        return { ok: true, blocked: false, total: items.length, unread: items.filter(x => x.unread), top5: items.slice(0, 5) };
      });
    } catch (e) {
      out.platforms.linkedin = { ok: false, error: String(e.message || e).slice(0, 160) };
    }
  }

  console.log('JP_RESULT', JSON.stringify(out));
} catch (e) {
  console.log('JP_RESULT', JSON.stringify({ error: String(e.message || e) }));
} finally {
  await Promise.race([task.finish({ keep: [] }), new Promise(r => setTimeout(r, 6000))]).catch(() => {});
}
process.exit(0);
