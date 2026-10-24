(() => {
  /* page-check.js: a page health check run inside the page by shot.mjs:
     node tools/shot.mjs --url <url> --size 390x844 --eval "$(cat tools/page-check.js)"
     Catches what users notice and code review misses. Read every "problems" entry. */
  const vw = innerWidth, vh = innerHeight, phone = vw < 600;
  const problems = [];
  const label = (el) => {
    const t = (el.innerText || el.alt || el.getAttribute('aria-label') || '').trim().replace(/\s+/g, ' ').slice(0, 50);
    return `${el.tagName.toLowerCase()}${el.id ? '#' + el.id : ''}${t ? ' "' + t + '"' : ''}`;
  };
  const visible = (el) => {
    const s = getComputedStyle(el);
    if (s.display === 'none' || s.visibility === 'hidden' || +s.opacity === 0) return false;
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0;
  };

  // 1. Sideways scrolling (the classic phone bug)
  const docW = document.documentElement.scrollWidth;
  if (docW > vw + 1) {
    const wide = [...document.body.querySelectorAll('*')]
      .filter((el) => visible(el) && el.getBoundingClientRect().right > vw + 1)
      .slice(0, 5).map(label);
    problems.push({ what: `page scrolls sideways (${docW}px wide on a ${vw}px screen)`, culprits: wide });
  }

  // 2. Broken images
  const broken = [...document.images].filter((i) => i.complete && i.naturalWidth === 0 && visible(i));
  if (broken.length) problems.push({ what: `${broken.length} broken image(s)`, items: broken.slice(0, 5).map((i) => i.currentSrc || i.src) });

  // 3. Images without alt text (accessibility and SEO)
  const noAlt = [...document.images].filter((i) => visible(i) && !i.hasAttribute('alt'));
  if (noAlt.length) problems.push({ what: `${noAlt.length} image(s) missing alt text`, items: noAlt.slice(0, 5).map((i) => i.currentSrc || i.src) });

  // 4. Text cut off inside its box
  const clipped = [...document.body.querySelectorAll('h1,h2,h3,h4,p,a,button,li,span,label')]
    .filter((el) => {
      if (!visible(el) || !el.innerText?.trim()) return false;
      const s = getComputedStyle(el);
      const hides = /(hidden|clip)/.test(s.overflow + s.overflowX + s.overflowY) || s.textOverflow === 'ellipsis';
      return hides && (el.scrollWidth > el.clientWidth + 2 || el.scrollHeight > el.clientHeight + 2);
    }).slice(0, 8).map(label);
  if (clipped.length) problems.push({ what: 'text cut off', items: clipped });

  // 5. Tap targets too small on phones
  if (phone) {
    const small = [...document.querySelectorAll('a,button,input,select,textarea,[role=button]')]
      .filter((el) => { if (!visible(el)) return false; const r = el.getBoundingClientRect(); return r.width < 40 || r.height < 40; })
      .filter((el) => !(el.tagName === 'A' && el.closest('p,li'))) // inline links inside text are fine
      .slice(0, 8).map(label);
    if (small.length) problems.push({ what: 'tap targets smaller than 40px on a phone', items: small });
  }

  // 6. Buttons or links with no name (screen readers say "button")
  const unnamed = [...document.querySelectorAll('a,button,[role=button]')]
    .filter((el) => visible(el) && !(el.innerText || '').trim() && !el.getAttribute('aria-label') && !el.querySelector('img[alt]:not([alt=""]),svg title'))
    .slice(0, 5).map((el) => el.outerHTML.slice(0, 80));
  if (unnamed.length) problems.push({ what: 'buttons/links with no readable name', items: unnamed });

  // 7. Interactive elements covered by something else (can't be tapped)
  const covered = [...document.querySelectorAll('a,button,input,[role=button]')]
    .filter((el) => {
      if (!visible(el)) return false;
      const r = el.getBoundingClientRect();
      if (r.top < 0 || r.top > vh || r.left < 0 || r.left > vw) return false;
      const top = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
      return top && top !== el && !el.contains(top) && !top.contains(el);
    }).slice(0, 5).map(label);
  if (covered.length) problems.push({ what: 'clickable things covered by another element (in this viewport)', items: covered });

  // 8. Basics
  const basics = [];
  if (!document.title.trim()) basics.push('no page title');
  if (!document.querySelector('meta[name=viewport]')) basics.push('no viewport meta (phones will zoom out)');
  if (!document.querySelector('meta[name=description]')) basics.push('no meta description (Google snippet)');
  if (!document.querySelector('h1')) basics.push('no h1 heading');
  if (basics.length) problems.push({ what: 'page basics missing', items: basics });

  // 9. Forms that go nowhere
  const deadForms = [...document.forms].filter((f) => !f.getAttribute('action') && !f.onsubmit && !f.hasAttribute('data-netlify'))
    .map((f) => label(f));
  if (deadForms.length) problems.push({ what: 'form(s) with no action/handler found; submit one for real to prove it arrives', items: deadForms });

  // 10. Videos: playable, sized as shown, not several fighting for sound
  const vids = [...document.querySelectorAll('video')].filter(visible);
  const vidIssues = vids.map((v) => {
    const r = v.getBoundingClientRect(), out = [];
    if (v.error) out.push('fails to load');
    if (v.readyState === 0 && !v.poster) out.push('no data and no poster (shows blank)');
    if (v.videoWidth && v.videoHeight && r.height) {
      const shown = r.width / r.height, real = v.videoWidth / v.videoHeight, fit = getComputedStyle(v).objectFit;
      if (Math.abs(shown - real) / real > 0.15 && !/cover|fill/.test(fit)) out.push(`shown at ${shown.toFixed(2)} but the video is ${real.toFixed(2)} (black bars)`);
    }
    if (v.autoplay && !v.muted) out.push('autoplays with sound (browsers block this)');
    return out.length ? `${(v.currentSrc || v.src || 'video').split('/').pop()}: ${out.join(', ')}` : null;
  }).filter(Boolean);
  if (vids.filter((v) => !v.paused && !v.muted).length > 1) vidIssues.push('more than one video playing with sound');
  if (vidIssues.length) problems.push({ what: 'video problems', items: vidIssues });

  // 11. Page weight (what a phone on mobile data has to download)
  const res = performance.getEntriesByType('resource');
  const nav = performance.getEntriesByType('navigation')[0];
  const bytes = res.reduce((s, e) => s + (e.transferSize || e.encodedBodySize || 0), nav ? nav.transferSize || 0 : 0);
  const heavy = res.filter((e) => (e.transferSize || e.encodedBodySize || 0) > 400 * 1024)
    .map((e) => `${e.name.split('/').pop().split('?')[0]} ${Math.round((e.transferSize || e.encodedBodySize) / 1024)} KB`).slice(0, 5);
  const mb = bytes / 1048576;
  if (mb > 2.5 || heavy.length) problems.push({ what: `page downloads about ${mb.toFixed(1)} MB${mb > 2.5 ? ' (heavy for phones; aim under 2.5 MB)' : ''}`, items: heavy });

  // 12. Controls inventory: every one of these should be clicked once in a --steps run before calling it done
  const controls = [...document.querySelectorAll('a[href],button,[role=button],summary,input[type=submit],select')]
    .filter(visible).slice(0, 25).map(label);

  return { url: location.href, viewport: `${vw}x${vh}`, weightMB: +mb.toFixed(2),
           problems: problems.length ? problems : 'none found (still look at the screenshot yourself)',
           controlsToClickOnce: controls };
})()
