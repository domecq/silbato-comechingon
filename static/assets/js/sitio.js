/* Reproductores, enlaces copiables, cita y carrusel. Sin dependencias. */
{
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const leerJSON = (id) => { try { return JSON.parse($('#' + id).textContent); } catch { return {}; } };
  const ondas = leerJSON('ondas');
  const T = leerJSON('textos-js');

  const urlBase = () => location.href.split('#')[0];
  const mmss = (s) => { s = Math.floor(s || 0); return Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0'); };

  function aviso(txt) {
    const d = document.createElement('div');
    d.className = 'aviso-copia'; d.setAttribute('role', 'status'); d.textContent = txt;
    document.body.append(d); setTimeout(() => d.remove(), 1800);
  }
  async function copiar(txt, ok) {
    try { await navigator.clipboard.writeText(txt); aviso(ok); }
    catch { aviso(txt); } /* sin portapapeles: se muestra el texto */
  }

  /* ---------- reproductores ---------- */
  /* resuelve un color CSS (incluye light-dark) a un valor que entiende canvas */
  const sonda = document.createElement('i'); sonda.hidden = true; document.body.append(sonda);
  const css = (v) => { sonda.style.color = `var(${v})`; return getComputedStyle(sonda).color; };
  const reproductores = $$('.muestra').map((li) => {
    const n = li.dataset.n, audio = $('audio', li), btn = $('.play', li), cv = $('.onda', li), tEl = $('[data-t]', li);
    const datos = ondas[n] || [];
    const dur = () => audio.duration || +cv.getAttribute('aria-valuemax') || 1;

    function dibujar() {
      const w = cv.clientWidth, h = cv.clientHeight, dpr = devicePixelRatio || 1;
      if (!w) return;
      if (cv.width !== Math.round(w * dpr)) { cv.width = Math.round(w * dpr); cv.height = Math.round(h * dpr); }
      const c = cv.getContext('2d'); c.setTransform(dpr, 0, 0, dpr, 0, 0); c.clearRect(0, 0, w, h);
      const barras = Math.max(24, Math.floor(w / 3)), paso = w / barras;
      const prog = (audio.currentTime || 0) / dur();
      const base = css('--onda'), activo = css('--arcilla');
      for (let i = 0; i < barras; i++) {
        const v = datos.length ? datos[Math.floor(i / barras * datos.length)] : 0.3;
        const bh = Math.max(2, v * (h - 4));
        c.fillStyle = (i + 0.5) / barras <= prog ? activo : base;
        c.fillRect(i * paso, (h - bh) / 2, Math.max(1, paso - 1), bh);
      }
      cv.setAttribute('aria-valuenow', (audio.currentTime || 0).toFixed(1));
    }
    function estado(sonando) {
      btn.setAttribute('aria-pressed', sonando);
      btn.setAttribute('aria-label', sonando ? btn.dataset.lPause : btn.dataset.lPlay);
    }
    let raf = 0;
    const bucle = () => { dibujar(); tEl.textContent = mmss(audio.currentTime); if (!audio.paused) raf = requestAnimationFrame(bucle); };

    btn.addEventListener('click', async () => {
      if (audio.paused) {
        reproductores.forEach((r) => r !== api && r.pausar());
        try { await audio.play(); } catch { /* el navegador rechazó la reproducción */ }
      } else audio.pause();
    });
    audio.addEventListener('play', () => { estado(true); cancelAnimationFrame(raf); bucle(); });
    audio.addEventListener('pause', () => { estado(false); dibujar(); });
    audio.addEventListener('ended', () => { estado(false); audio.currentTime = 0; dibujar(); tEl.textContent = '0:00'; });

    function buscar(frac) {
      frac = Math.min(1, Math.max(0, frac));
      const ir = () => { audio.currentTime = frac * dur(); dibujar(); tEl.textContent = mmss(audio.currentTime); };
      if (audio.readyState >= 1) ir(); else { audio.preload = 'metadata'; audio.addEventListener('loadedmetadata', ir, { once: true }); audio.load(); }
    }
    cv.addEventListener('pointerdown', (e) => {
      const r = cv.getBoundingClientRect(); buscar((e.clientX - r.left) / r.width);
    });
    cv.addEventListener('keydown', (e) => {
      const d = { ArrowRight: 2, ArrowLeft: -2, Home: -1e9, End: 1e9 }[e.key];
      if (d === undefined) { if (e.key === ' ' || e.key === 'Enter') { e.preventDefault(); btn.click(); } return; }
      e.preventDefault(); buscar(((audio.currentTime || 0) + d) / dur());
    });

    const api = { dibujar, pausar: () => audio.pause() };
    return api;
  });
  const redibujar = () => reproductores.forEach((r) => r.dibujar());
  const ro = new ResizeObserver(redibujar);
  $$('.onda').forEach((c) => ro.observe(c));
  matchMedia('(prefers-color-scheme: dark)').addEventListener('change', redibujar);
  new MutationObserver(redibujar).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });

  /* ---------- enlaces y cita ---------- */
  $$('[data-copiar]').forEach((b) => b.addEventListener('click', () => {
    history.replaceState(null, '', b.dataset.copiar);
    copiar(urlBase() + b.dataset.copiar, b.dataset.ok);
  }));

  const hoy = new Date();
  const fecha = (T.formato_fecha || '{d}/{m}/{a}')
    .replace('{d}', hoy.getDate()).replace('{m}', (T.meses || [])[hoy.getMonth()] || hoy.getMonth() + 1).replace('{a}', hoy.getFullYear());
  $$('[data-hoy]').forEach((e) => { e.textContent = fecha; });
  $$('[data-url]').forEach((e) => { e.textContent = urlBase(); });
  const bCita = $('[data-copiar-cita]');
  if (bCita) bCita.addEventListener('click', () => copiar($('#cita').textContent.trim(), bCita.dataset.ok));

  /* el cambio de idioma conserva la sección */
  const llevarHash = () => $$('[data-idioma]').forEach((a) => { a.href = a.getAttribute('href').split('#')[0] + location.hash; });
  llevarHash(); addEventListener('hashchange', llevarHash);

  /* ---------- carrusel ---------- */
  const car = $('.carrusel');
  const mover = (dir) => {
    const figs = $$('figure', car), x = car.scrollLeft;
    const i = figs.findIndex((f) => f.offsetLeft - car.offsetLeft >= x - 4);
    const dest = figs[Math.min(figs.length - 1, Math.max(0, (i < 0 ? figs.length - 1 : i) + dir))];
    car.scrollTo({ left: dest.offsetLeft - figs[0].offsetLeft, behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
  };
  $$('.flechas button').forEach((b) => b.addEventListener('click', () => mover(+b.dataset.dir)));
  car.addEventListener('keydown', (e) => { if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') { e.preventDefault(); mover(e.key === 'ArrowRight' ? 1 : -1); } });

  /* ---------- sección activa en la barra ---------- */
  const enlaces = $$('.barra nav a[href^="#"]');
  const io = new IntersectionObserver((entradas) => entradas.forEach((en) => {
    if (en.isIntersecting) enlaces.forEach((a) => a.classList.toggle('activo', a.getAttribute('href') === '#' + en.target.id));
  }), { rootMargin: '-40% 0px -55% 0px' });
  $$('main > section[id]').forEach((s) => io.observe(s));
}
