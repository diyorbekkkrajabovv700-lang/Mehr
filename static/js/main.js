/* Mehr — frontend interactions */
(() => {
  "use strict";
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => [...el.querySelectorAll(s)];
  const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* ------------------------------------------------ nav + scroll progress */
  const nav = $("#nav");
  const bar = $("#progressBar");
  const onScroll = () => {
    const y = window.scrollY;
    nav.classList.toggle("scrolled", y > 8);
    const h = document.documentElement.scrollHeight - innerHeight;
    bar.style.transform = `scaleX(${h > 0 ? y / h : 0})`;
  };
  addEventListener("scroll", onScroll, { passive: true });
  onScroll();

  const toggle = $("#navToggle"), links = $("#navLinks");
  toggle?.addEventListener("click", () => {
    toggle.classList.toggle("open");
    links.classList.toggle("open");
  });

  /* ------------------------------------------------ scroll reveal */
  const io = new IntersectionObserver((entries) => {
    entries.forEach((e) => {
      if (e.isIntersecting) {
        e.target.classList.add("in");
        io.unobserve(e.target);
      }
    });
  }, { threshold: 0.12, rootMargin: "0px 0px -40px 0px" });
  const observeReveals = (root = document) => $$(".reveal:not(.in)", root).forEach((el) => io.observe(el));
  observeReveals();

  /* ------------------------------------------------ animated counters */
  const animateCounter = (el) => {
    const target = parseInt(el.dataset.target, 10) || 0;
    if (reduced || target === 0) { el.textContent = target.toLocaleString("uz"); return; }
    const dur = 1400, start = performance.now();
    const step = (t) => {
      const p = Math.min((t - start) / dur, 1);
      const eased = 1 - Math.pow(1 - p, 4);
      el.textContent = Math.round(target * eased).toLocaleString("uz");
      if (p < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  };
  const cio = new IntersectionObserver((entries) => {
    entries.forEach((e) => {
      if (e.isIntersecting) { animateCounter(e.target); cio.unobserve(e.target); }
    });
  }, { threshold: 0.5 });
  $$(".counter").forEach((el) => cio.observe(el));

  /* ------------------------------------------------ toasts */
  const dismiss = (t) => { t.classList.add("out"); t.addEventListener("animationend", () => t.remove(), { once: true }); };
  $$(".toast").forEach((t, i) => {
    t.querySelector(".toast-close")?.addEventListener("click", () => dismiss(t));
    setTimeout(() => t.isConnected && dismiss(t), 5000 + i * 600);
  });
  const toast = (msg, type = "success") => {
    const t = document.createElement("div");
    t.className = `toast toast-${type}`;
    t.textContent = msg;
    $("#toasts").appendChild(t);
    setTimeout(() => dismiss(t), 2600);
  };

  /* ------------------------------------------------ button ripple + magnetic */
  document.addEventListener("pointerdown", (e) => {
    const btn = e.target.closest(".btn");
    if (!btn || reduced) return;
    const r = btn.getBoundingClientRect();
    const size = Math.max(r.width, r.height);
    const s = document.createElement("span");
    s.className = "ripple";
    s.style.cssText = `width:${size}px;height:${size}px;left:${e.clientX - r.left - size / 2}px;top:${e.clientY - r.top - size / 2}px`;
    btn.appendChild(s);
    s.addEventListener("animationend", () => s.remove());
  });

  if (!reduced && matchMedia("(hover: hover)").matches) {
    $$(".magnetic").forEach((el) => {
      el.addEventListener("pointermove", (e) => {
        const r = el.getBoundingClientRect();
        el.style.setProperty("--mx", `${(e.clientX - r.left - r.width / 2) * 0.15}px`);
        el.style.setProperty("--my", `${(e.clientY - r.top - r.height / 2) * 0.25}px`);
      });
      el.addEventListener("pointerleave", () => { el.style.setProperty("--mx", "0px"); el.style.setProperty("--my", "0px"); });
    });

    /* subtle 3D tilt for category tiles */
    $$(".tilt").forEach((el) => {
      el.addEventListener("pointermove", (e) => {
        const r = el.getBoundingClientRect();
        const x = (e.clientX - r.left) / r.width - 0.5;
        const y = (e.clientY - r.top) / r.height - 0.5;
        el.style.transform = `perspective(600px) rotateX(${-y * 6}deg) rotateY(${x * 8}deg) translateY(-2px)`;
      });
      el.addEventListener("pointerleave", () => { el.style.transform = ""; });
    });
  }

  /* ------------------------------------------------ hero: connected dots canvas */
  const canvas = $("#heroCanvas");
  if (canvas && !reduced) {
    const ctx = canvas.getContext("2d");
    let w, h, dots, raf;
    const mouse = { x: -999, y: -999 };
    const color = () => getComputedStyle(document.documentElement).getPropertyValue("--primary").trim() || "#0f766e";
    let c = color();
    const resize = () => {
      const dpr = Math.min(devicePixelRatio || 1, 2);
      w = canvas.clientWidth; h = canvas.clientHeight;
      canvas.width = w * dpr; canvas.height = h * dpr;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      const n = Math.min(70, Math.floor((w * h) / 16000));
      dots = Array.from({ length: n }, () => ({
        x: Math.random() * w, y: Math.random() * h,
        vx: (Math.random() - 0.5) * 0.25, vy: (Math.random() - 0.5) * 0.25,
        r: Math.random() * 1.6 + 0.8,
      }));
    };
    const draw = () => {
      ctx.clearRect(0, 0, w, h);
      for (const d of dots) {
        d.x += d.vx; d.y += d.vy;
        if (d.x < 0 || d.x > w) d.vx *= -1;
        if (d.y < 0 || d.y > h) d.vy *= -1;
        const dx = d.x - mouse.x, dy = d.y - mouse.y, dist = Math.hypot(dx, dy);
        if (dist < 120) { d.x += dx / dist * 0.6; d.y += dy / dist * 0.6; }
      }
      ctx.strokeStyle = c; ctx.fillStyle = c;
      for (let i = 0; i < dots.length; i++) {
        const a = dots[i];
        for (let j = i + 1; j < dots.length; j++) {
          const b = dots[j];
          const d = Math.hypot(a.x - b.x, a.y - b.y);
          if (d < 130) {
            ctx.globalAlpha = (1 - d / 130) * 0.35;
            ctx.lineWidth = 1;
            ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.stroke();
          }
        }
        ctx.globalAlpha = 0.6;
        ctx.beginPath(); ctx.arc(a.x, a.y, a.r, 0, Math.PI * 2); ctx.fill();
      }
      ctx.globalAlpha = 1;
      raf = requestAnimationFrame(draw);
    };
    resize(); draw();
    addEventListener("resize", () => { cancelAnimationFrame(raf); resize(); draw(); });
    canvas.parentElement.parentElement.addEventListener("pointermove", (e) => {
      const r = canvas.getBoundingClientRect();
      mouse.x = e.clientX - r.left; mouse.y = e.clientY - r.top;
    });
    matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => { c = color(); });
    document.addEventListener("visibilitychange", () => {
      if (document.hidden) cancelAnimationFrame(raf); else draw();
    });
  }

  /* ------------------------------------------------ hero: rotating phrase */
  const word = $("#typeWord");
  if (word && !reduced) {
    const phrases = ["Yoningizda odamlar bor.", "Yolg'iz emassiz.", "Mehr — hamma uchun."];
    let idx = 0;
    word.style.transition = "opacity .45s, transform .45s, filter .45s";
    word.style.display = "inline-block";
    setInterval(() => {
      word.style.opacity = "0"; word.style.transform = "translateY(10px)"; word.style.filter = "blur(4px)";
      setTimeout(() => {
        idx = (idx + 1) % phrases.length;
        word.textContent = phrases[idx];
        word.style.opacity = "1"; word.style.transform = "none"; word.style.filter = "none";
      }, 450);
    }, 3800);
  }

  /* ------------------------------------------------ live filtering */
  const form = $("#filterForm");
  if (form) {
    const results = $("#results"), count = $("#resultCount"), empty = $("#emptyState");
    let timer, ctrl;
    const run = async () => {
      const params = new URLSearchParams(new FormData(form));
      for (const [k, v] of [...params]) if (!v) params.delete(k);
      const qs = params.toString();
      history.replaceState(null, "", qs ? `?${qs}` : location.pathname);
      ctrl?.abort(); ctrl = new AbortController();
      results.classList.add("loading");
      try {
        const res = await fetch(`/api/requests?${qs}`, { signal: ctrl.signal });
        const data = await res.json();
        results.innerHTML = data.html;
        count.textContent = `${data.count} ta e'lon topildi`;
        empty.classList.toggle("hidden", data.count > 0);
        observeReveals(results);
      } catch (err) {
        if (err.name !== "AbortError") toast("Ma'lumot yuklanmadi. Internetni tekshiring.", "error");
      } finally {
        results.classList.remove("loading");
      }
    };
    form.addEventListener("input", (e) => {
      clearTimeout(timer);
      timer = setTimeout(run, e.target.type === "search" ? 280 : 0);
    });
    form.addEventListener("submit", (e) => { e.preventDefault(); run(); });
  }

  /* ------------------------------------------------ char counters */
  $$("[data-count]").forEach((el) => {
    const hint = el.parentElement.querySelector(".counter-hint");
    const max = el.getAttribute("maxlength");
    const upd = () => { hint.textContent = `${el.value.length} / ${max}`; };
    el.addEventListener("input", upd); upd();
  });

  /* ------------------------------------------------ password strength */
  const pw = $("#pw"), pwBar = $("#pwBar");
  if (pw && pwBar) {
    pw.addEventListener("input", () => {
      const v = pw.value;
      let s = 0;
      if (v.length >= 6) s++;
      if (v.length >= 10) s++;
      if (/[A-Z]/.test(v) && /[a-z]/.test(v)) s++;
      if (/\d/.test(v)) s++;
      if (/[^A-Za-z0-9]/.test(v)) s++;
      const colors = ["#c2410c", "#c2410c", "#d9913c", "#d9b43c", "#2e9e6a", "#0f766e"];
      pwBar.style.width = `${(s / 5) * 100}%`;
      pwBar.style.background = colors[s];
    });
  }

  /* ------------------------------------------------ copy + confirm */
  document.addEventListener("click", async (e) => {
    const b = e.target.closest("[data-copy]");
    if (!b) return;
    try { await navigator.clipboard.writeText(b.dataset.copy); toast("Nusxa olindi"); }
    catch { toast("Nusxa olib bo'lmadi", "error"); }
  });
  $$("form[data-confirm]").forEach((f) => f.addEventListener("submit", (e) => {
    if (!confirm(f.dataset.confirm)) e.preventDefault();
  }));

  /* ------------------------------------------------ profile tabs */
  const tabs = $$(".tab"), ink = $(".tab-ink");
  const moveInk = (t) => { if (ink) { ink.style.width = `${t.offsetWidth}px`; ink.style.transform = `translateX(${t.offsetLeft - 4}px)`; } };
  tabs.forEach((t) => t.addEventListener("click", () => {
    tabs.forEach((x) => x.classList.toggle("active", x === t));
    $$(".tab-panel").forEach((p) => p.classList.toggle("active", p.id === `tab-${t.dataset.tab}`));
    moveInk(t);
    observeReveals($(`#tab-${t.dataset.tab}`));
  }));
  if (tabs.length) { moveInk($(".tab.active")); addEventListener("resize", () => moveInk($(".tab.active"))); }
})();
