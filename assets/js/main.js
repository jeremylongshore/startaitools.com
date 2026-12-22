/* Dispatch — main.js
   No dependencies. Defers cleanly. Pagefind loaded on-demand.
*/
(function () {
  'use strict';

  var prefersReduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  /* ---------- Theme toggle ---------- */
  var themeBtn = document.getElementById('theme-toggle');
  if (themeBtn) {
    var iconDark = themeBtn.querySelector('.theme-icon-dark');
    var iconLight = themeBtn.querySelector('.theme-icon-light');
    function applyIcon() {
      var t = document.documentElement.getAttribute('data-theme') || 'dark';
      if (iconDark) iconDark.style.display = t === 'dark' ? '' : 'none';
      if (iconLight) iconLight.style.display = t === 'light' ? '' : 'none';
    }
    applyIcon();
    themeBtn.addEventListener('click', function () {
      var current = document.documentElement.getAttribute('data-theme') || 'dark';
      var next = current === 'dark' ? 'light' : 'dark';
      // Use View Transitions API where available
      if (typeof document.startViewTransition === 'function' && !prefersReduced) {
        document.startViewTransition(function () {
          document.documentElement.setAttribute('data-theme', next);
          applyIcon();
        });
      } else {
        document.documentElement.setAttribute('data-theme', next);
        applyIcon();
      }
      try { localStorage.setItem('theme', next); } catch (e) {}
    });
  }

  /* ---------- Mobile menu ---------- */
  var menuBtn = document.getElementById('mobile-menu-btn');
  var navLinks = document.getElementById('nav-links');
  if (menuBtn && navLinks) {
    menuBtn.addEventListener('click', function () {
      var open = navLinks.classList.toggle('is-open');
      menuBtn.setAttribute('aria-expanded', String(open));
    });
  }

  /* ---------- Scroll reveal ---------- */
  if ('IntersectionObserver' in window && !prefersReduced) {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        if (e.isIntersecting) {
          e.target.classList.add('is-visible');
          io.unobserve(e.target);
        }
      });
    }, { rootMargin: '0px 0px -8% 0px', threshold: 0.05 });
    document.querySelectorAll('[data-reveal]').forEach(function (el) { io.observe(el); });
  } else {
    document.querySelectorAll('[data-reveal]').forEach(function (el) { el.classList.add('is-visible'); });
  }

  /* ---------- Reading progress ---------- */
  var progress = document.getElementById('reading-progress');
  if (progress) {
    var ticking = false;
    function update() {
      var doc = document.documentElement;
      var scrollTop = window.scrollY || doc.scrollTop;
      var height = doc.scrollHeight - doc.clientHeight;
      var pct = height > 0 ? (scrollTop / height) * 100 : 0;
      progress.style.width = pct + '%';
      ticking = false;
    }
    window.addEventListener('scroll', function () {
      if (!ticking) { window.requestAnimationFrame(update); ticking = true; }
    }, { passive: true });
    update();
  }

  /* ---------- Stats counter ---------- */
  function animateCount(el) {
    if (prefersReduced) {
      el.textContent = el.dataset.count;
      return;
    }
    var target = parseInt(el.dataset.count, 10);
    if (isNaN(target)) { el.textContent = el.dataset.count; return; }
    var duration = 1200;
    var start = performance.now();
    function step(now) {
      var elapsed = now - start;
      var t = Math.min(1, elapsed / duration);
      // ease-out cubic
      var eased = 1 - Math.pow(1 - t, 3);
      el.textContent = Math.round(target * eased).toLocaleString();
      if (t < 1) requestAnimationFrame(step);
      else el.textContent = target.toLocaleString();
    }
    requestAnimationFrame(step);
  }
  if ('IntersectionObserver' in window) {
    var counters = document.querySelectorAll('[data-count]');
    if (counters.length) {
      var co = new IntersectionObserver(function (entries) {
        entries.forEach(function (e) {
          if (e.isIntersecting) { animateCount(e.target); co.unobserve(e.target); }
        });
      }, { threshold: 0.5 });
      counters.forEach(function (el) { co.observe(el); });
    }
  } else {
    document.querySelectorAll('[data-count]').forEach(function (el) { el.textContent = el.dataset.count; });
  }

  /* ---------- Search (Pagefind) ---------- */
  var searchModal = document.getElementById('search-modal');
  var searchOpen = document.getElementById('search-open');
  var pagefindMount = document.getElementById('pagefind-search');
  var pagefindLoaded = false;

  function loadPagefind() {
    if (pagefindLoaded || !pagefindMount) return Promise.resolve();
    pagefindLoaded = true;
    return import('/pagefind/pagefind-ui.js')
      .then(function () {
        // PagefindUI is global after import
        if (window.PagefindUI) {
          new window.PagefindUI({
            element: '#pagefind-search',
            showSubResults: true,
            showImages: false,
            resetStyles: false,
            translations: { placeholder: 'Search 240+ posts…' }
          });
        } else {
          renderFallback();
        }
      })
      .catch(function () { renderFallback(); });
  }

  function renderFallback() {
    if (!pagefindMount) return;
    pagefindMount.innerHTML =
      '<div style="padding:1.5rem;color:var(--fg-muted);font-family:var(--font-sans);font-size:0.95rem">' +
      '<p style="margin:0 0 0.75rem"><strong>Search index not yet built.</strong></p>' +
      '<p style="margin:0">Run <code>npx pagefind --site public</code> after <code>hugo</code> to enable on-page search. ' +
      'In the meantime, <a href="/posts/" style="color:var(--accent-warm)">browse all posts</a>.</p>' +
      '</div>';
  }

  function openSearch() {
    if (!searchModal) return;
    searchModal.classList.add('is-open');
    document.body.style.overflow = 'hidden';
    loadPagefind().then(function () {
      var input = searchModal.querySelector('input[type="text"], input[type="search"]');
      if (input) setTimeout(function () { input.focus(); }, 50);
    });
  }
  function closeSearch() {
    if (!searchModal) return;
    searchModal.classList.remove('is-open');
    document.body.style.overflow = '';
  }

  if (searchOpen) searchOpen.addEventListener('click', openSearch);
  if (searchModal) {
    searchModal.addEventListener('click', function (e) { if (e.target === searchModal) closeSearch(); });
  }
  document.addEventListener('keydown', function (e) {
    var isMac = navigator.platform.toUpperCase().indexOf('MAC') >= 0;
    if ((isMac ? e.metaKey : e.ctrlKey) && e.key.toLowerCase() === 'k') {
      e.preventDefault();
      if (searchModal && searchModal.classList.contains('is-open')) closeSearch();
      else openSearch();
    } else if (e.key === 'Escape' && searchModal && searchModal.classList.contains('is-open')) {
      closeSearch();
    } else if (e.key === '/' && document.activeElement === document.body) {
      e.preventDefault();
      openSearch();
    }
  });

  /* ---------- Subscribe form (shared forms-api via the VPS Caddy proxy) ---------- */
  // POST {email, source, website} → /api/forms/signup
  // The VPS Caddy block proxies that to https://tonsofskills.com/api/forms/signup
  // → forms-api on the VPS → Slack webhook.
  // Same pattern as tonsofskills.com BaseLayout. Honeypot field is `website`.
  function flashButton(btn, msg, ok, restoreMs) {
    var orig = btn.dataset.origText || btn.textContent;
    if (!btn.dataset.origText) btn.dataset.origText = orig;
    btn.textContent = msg;
    btn.disabled = !!ok;
    if (!ok) setTimeout(function () {
      btn.textContent = orig;
      btn.disabled = false;
    }, restoreMs || 3000);
  }
  /* Server-acknowledged outcomes for Umami (see measure.js for meanings).
     Fired only on a 2xx from forms-api; never on a click or a failure. */
  function trackAccepted(name, source, origin) {
    try {
      if (window.umami && typeof window.umami.track === 'function') {
        window.umami.track(name, origin ? { form: source, origin: origin } : { form: source });
      }
    } catch (e) {}
  }
  document.querySelectorAll('[data-signup-form]').forEach(function (form) {
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      var btn = form.querySelector('button[type="submit"]');
      var emailInput = form.querySelector('input[type="email"]');
      var honey = form.querySelector('input[name="website"]');
      var email = (emailInput && emailInput.value || '').trim();
      if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
        flashButton(btn, 'Invalid email', false);
        return;
      }
      flashButton(btn, 'Subscribing…', true, 0);
      fetch('/api/forms/signup', {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify({
          email: email,
          source: form.dataset.signupForm || 'startaitools-unknown',
          website: honey ? honey.value : ''
        })
      }).then(function (r) {
        if (r.ok) {
          trackAccepted('subscribe_accepted', form.dataset.signupForm || 'startaitools-unknown');
          flashButton(btn, "You're in!", true, 0);
          if (emailInput) emailInput.value = '';
        } else if (r.status === 429) {
          flashButton(btn, 'Slow down', false);
        } else {
          return r.json().then(function (j) {
            flashButton(btn, (j && j.error) || 'Something went wrong', false);
          }).catch(function () {
            flashButton(btn, 'Something went wrong', false);
          });
        }
      }).catch(function () {
        flashButton(btn, 'Network error', false);
      });
    });
  });

  /* ---------- Contact forms (shared forms-api /contact via the VPS Caddy proxy) ---------- */
  // POST {name, email, message, source, website} → /api/forms/contact
  // → forms-api on the VPS → Slack leads-contact channel (+ dead-letter spool).
  // Two surfaces: the end-of-post inline CTA (email only) and the /contact/ page form.
  var EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
  function setStatus(el, msg, kind) {
    if (!el) return;
    el.textContent = msg;
    el.className = el.className.replace(/\b(ok|err)\b/g, '').trim() + (kind ? ' ' + kind : '');
  }
  // Use the published slug, never arbitrary campaign text, for article attribution.
  function articleOrigin(slug, search) {
    if (!slug || !/^[a-z0-9][a-z0-9_-]{0,99}$/.test(slug)) return null;
    var params = new URLSearchParams(search);
    var source = params.get('utm_source');
    var context = { v: 1, source_site: 'startaitools.com', artifact_type: 'post', artifact_slug: slug };
    if (params.get('utm_campaign') === slug &&
        ['linkedin', 'x', 'medium', 'substack', 'devto', 'hashnode'].includes(source)) {
      context.utm_source = source;
      // The forms contract bounds campaign at 80. The full published slug is
      // authoritative. Keep it intact on links so the receiver can verify it.
      context.utm_campaign = slug.slice(0, 80);
      var placement = params.get('utm_content');
      var allowed = source === 'linkedin' ? ['li_personal', 'li_company'] :
        source === 'x' ? ['x', 'x_article'] : [source];
      if (allowed.includes(placement)) context.utm_content = placement;
      var medium = params.get('utm_medium');
      if (['social', 'syndication'].includes(medium)) context.utm_medium = medium;
    }
    return context;
  }

  var cta = document.querySelector('[data-origin-post]');
  var context = cta && articleOrigin(cta.dataset.originPost, window.location.search);
  if (context) {
    var params = new URLSearchParams({ src: 'sat', art: 'post', slug: context.artifact_slug });
    ['utm_source', 'utm_medium', 'utm_content'].forEach(function (key) {
      if (context[key]) params.set(key, context[key]);
    });
    if (context.utm_campaign) params.set('utm_campaign', context.artifact_slug);
    cta.querySelectorAll('a[href]').forEach(function (link) {
      var target = new URL(link.href);
      if (target.hostname === 'intentsolutions.io' ||
          (target.origin === location.origin && target.pathname === '/contact/')) {
        params.forEach(function (value, key) { target.searchParams.set(key, value); });
        link.href = target.href;
      }
    });
  } else if (location.pathname === '/contact/') {
    var query = new URLSearchParams(location.search);
    var published = document.querySelector('meta[name="published-posts"]');
    if (query.get('src') === 'sat' && query.get('art') === 'post' &&
        published && published.content.split(' ').includes(query.get('slug'))) {
      context = articleOrigin(query.get('slug'), location.search);
    }
  }

  function postContact(payload, btn, statusEl, busyLabel, okLabel) {
    if (btn.disabled) return Promise.resolve(false);
    if (context) payload.context = context;
    flashButton(btn, busyLabel, true, 0);
    setStatus(statusEl, '', '');
    return fetch('/api/forms/contact', {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify(payload)
    }).then(function (r) {
      if (r.ok) {
        if (!payload.website) {
          var origin = context && (context.utm_source || 'unattributed') + ':' + context.artifact_slug;
          if (origin && context.utm_content) origin += ':' + context.utm_content;
          trackAccepted('contact_accepted', payload.source, origin);
        }
        flashButton(btn, okLabel, true, 0);
        setStatus(statusEl, "Got it. I'll reply, usually the same day.", 'ok');
        return true;
      } else if (r.status === 429) {
        flashButton(btn, 'Slow down', false);
        setStatus(statusEl, 'Too many submissions. Try again in a bit, or email jeremy@intentsolutions.io.', 'err');
      } else {
        flashButton(btn, 'Try again', false);
        setStatus(statusEl, 'Something went wrong. Email jeremy@intentsolutions.io and I will get it.', 'err');
      }
      return false;
    }).catch(function () {
      flashButton(btn, 'Try again', false);
      setStatus(statusEl, 'Network error. Email jeremy@intentsolutions.io and I will get it.', 'err');
      return false;
    });
  }

  // Inline end-of-post CTA (email only)
  document.querySelectorAll('[data-contact-inline]').forEach(function (form) {
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      var btn = form.querySelector('button[type="submit"]');
      var emailInput = form.querySelector('input[type="email"]');
      var honey = form.querySelector('input[name="website"]');
      var statusEl = form.parentNode.querySelector('[data-contact-status]');
      var email = (emailInput && emailInput.value || '').trim();
      if (!EMAIL_RE.test(email)) { flashButton(btn, 'Invalid email', false); return; }
      postContact({
        name: '', email: email,
        message: 'Inline CTA lead from ' + (location.pathname || '/'),
        source: 'startaitools-post-cta',
        website: honey ? honey.value : ''
      }, btn, statusEl, 'Sending…', 'Sent').then(function (ok) {
        if (ok && emailInput) emailInput.value = '';
      });
    });
  });

  // Full /contact/ page form (name, email, company, message)
  document.querySelectorAll('[data-contact-form]').forEach(function (form) {
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      var btn = form.querySelector('button[type="submit"]');
      var statusEl = form.querySelector('[data-form-status]');
      var honey = form.querySelector('input[name="website"]');
      var get = function (n) { var el = form.querySelector('[name="' + n + '"]'); return (el && el.value || '').trim(); };
      var name = get('name'), email = get('email'), company = get('company'), message = get('message');
      if (name.length < 2) { setStatus(statusEl, 'Please add your name.', 'err'); return; }
      if (!EMAIL_RE.test(email)) { setStatus(statusEl, 'Please add a valid email.', 'err'); return; }
      if (message.length < 10) { setStatus(statusEl, 'Tell me a bit more about what you are building.', 'err'); return; }
      postContact({
        name: name, email: email, company: company, message: message,
        source: 'startaitools-contact',
        website: honey ? honey.value : ''
      }, btn, statusEl, 'Sending…', 'Sent').then(function (ok) {
        if (ok) { form.reset(); }
      });
    });
  });

  /* ---------- Mark current TOC heading on scroll ---------- */
  var tocLinks = document.querySelectorAll('.toc a[href^="#"]');
  if (tocLinks.length && 'IntersectionObserver' in window) {
    var headingMap = {};
    tocLinks.forEach(function (a) {
      var id = decodeURIComponent(a.getAttribute('href').slice(1));
      var heading = document.getElementById(id);
      if (heading) headingMap[id] = a;
    });
    var hIo = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        var id = e.target.id;
        var link = headingMap[id];
        if (link) {
          if (e.isIntersecting) link.classList.add('is-current');
          else link.classList.remove('is-current');
        }
      });
    }, { rootMargin: '-15% 0px -70% 0px' });
    Object.keys(headingMap).forEach(function (id) {
      var el = document.getElementById(id);
      if (el) hIo.observe(el);
    });
  }
})();
