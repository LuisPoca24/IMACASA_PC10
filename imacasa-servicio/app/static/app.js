/* Interfaz IMACASA · PC10 Montaje. Sin dependencias: habla con la API real del servicio. */
(() => {
  "use strict";
  const $app = document.getElementById("app");
  const COLORS = { OK: "#15803d", REVISION: "#d99a00", DEFECTO: "#dc2626" };
  const LABEL = { OK: "Aprobado", REVISION: "Requiere revisión", DEFECTO: "Rechazado" };
  const CLS = { OK: "ok", REVISION: "rev", DEFECTO: "bad" };

  // ---------- Estado de sesión (solo en esta pestaña) ----------
  const S = {
    get token() { try { return sessionStorage.getItem("pc10_token"); } catch { return this._t; } },
    set token(v) { try { v ? sessionStorage.setItem("pc10_token", v) : sessionStorage.removeItem("pc10_token"); } catch { this._t = v; } },
    perfil: null, estado: null, view: "inicio", last: null, filters: {},
  };

  // ---------- Utilidades ----------
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const pct = (x) => (x == null ? "—" : `${Number(x).toFixed(1)}%`);
  const fmt = (n) => (n == null ? "—" : Number(n).toLocaleString("es-SV"));
  function toast(msg, err = false) {
    const t = document.getElementById("toast");
    t.textContent = msg; t.className = `toast show${err ? " err" : ""}`;
    clearTimeout(t._h); t._h = setTimeout(() => (t.className = "toast"), 3200);
  }
  async function api(path, opts = {}) {
    const headers = Object.assign({}, opts.headers || {});
    if (S.token) headers.Authorization = `Bearer ${S.token}`;
    const res = await fetch(`/ui/api${path}`, { ...opts, headers });
    let body = null;
    try { body = await res.json(); } catch { /* respuesta sin JSON */ }
    if (res.status === 401 && path !== "/login") { S.token = null; render(); throw new Error("Sesión expirada"); }
    if (!res.ok) throw new Error((body && body.detail) || `Error ${res.status}`);
    return body;
  }
  const imgUrl = (id) => `/ui/api/imagen/${encodeURIComponent(id)}?t=${encodeURIComponent(S.token || "")}`;

  const I = {
    helmet: '<svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M2 18h20"/><path d="M4 18v-2a8 8 0 0 1 16 0v2"/><path d="M10 8V5h4v3"/><path d="M8.5 10.5 9 15M15.5 10.5 15 15"/></svg>',
    shield: '<svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3 4 6v6c0 5 3.5 8 8 9 4.5-1 8-4 8-9V6l-8-3z"/><path d="m9 12 2 2 4-4"/></svg>',
    user: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/></svg>',
    lock: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="4" y="11" width="16" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/></svg>',
    eye: '<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/></svg>',
    out: '<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><path d="m16 17 5-5-5-5"/><path d="M21 12H9"/></svg>',
    check: '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><path d="m5 12 5 5 9-10"/></svg>',
    warn: '<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M12 3 2 20h20L12 3z"/><path d="M12 10v4M12 17h.01"/></svg>',
    x: '<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><path d="M6 6l12 12M18 6 6 18"/></svg>',
    scan: '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 8V5a1 1 0 0 1 1-1h3M16 4h3a1 1 0 0 1 1 1v3M20 16v3a1 1 0 0 1-1 1h-3M8 20H5a1 1 0 0 1-1-1v-3"/><path d="M8 12h8"/></svg>',
    spark: '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 3v4M12 17v4M3 12h4M17 12h4M6 6l2.5 2.5M15.5 15.5 18 18M6 18l2.5-2.5M15.5 8.5 18 6"/></svg>',
    home: '<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 11 12 3l9 8"/><path d="M5 10v10h14V10"/></svg>',
    list: '<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01"/></svg>',
    hist: '<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 12a9 9 0 1 0 3-6.7L3 8"/><path d="M3 3v5h5M12 7v5l3 2"/></svg>',
    upload: '<svg width="34" height="34" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M12 16V4M7 9l5-5 5 5"/><path d="M4 16v3a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-3"/></svg>',
    filter: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 4h18l-7 9v6l-4 2v-8L3 4z"/></svg>',
  };
  // Si existe app/static/logo.png (logo oficial de IMACASA) se usa; si no, un rótulo de texto.
  let HAS_LOGO = false;
  const logo = () => (HAS_LOGO ? '<span class="logo"><img src="logo.png" alt="IMACASA"></span>'
    : '<span class="logo"><span class="wordmark">IMACASA</span></span>');
  const stateIcon = (e) => (e === "OK" ? I.check : e === "DEFECTO" ? I.x : I.warn);

  // ---------- Pantalla 1: selección de perfil ----------
  function viewPerfil() {
    $app.innerHTML = `
      <div class="center"><div class="profile-wrap">
        ${logo()}
        <h1>Selecciona tu perfil</h1>
        <p class="muted">Elige cómo deseas acceder al sistema</p>
        <div class="profile-grid">
          <button class="profile-card" data-p="operario">
            <span class="icon-tile">${I.helmet}</span>
            <span><h3>Operario</h3><p>Consulta los resultados de inspección de tu estación</p></span>
            <span class="chev">›</span>
          </button>
          <button class="profile-card" data-p="supervisor">
            <span class="icon-tile">${I.shield}</span>
            <span><h3>Supervisor de calidad</h3><p>Supervisa los procesos e indicadores de calidad</p></span>
            <span class="chev">›</span>
          </button>
        </div>
      </div></div>`;
    $app.querySelectorAll("[data-p]").forEach((b) => b.addEventListener("click", () => { S.perfil = b.dataset.p; viewLogin(); }));
  }

  // ---------- Pantalla 2: inicio de sesión ----------
  function viewLogin() {
    const sup = S.perfil === "supervisor";
    $app.innerHTML = `
      <div class="center"><form class="login-card" autocomplete="on">
        ${logo()}
        <h1>Iniciar sesión</h1>
        <p class="muted">Ingresa tus credenciales para continuar</p>
        <div class="chosen"><span class="icon-tile">${sup ? I.shield : I.helmet}</span>
          <span><span class="eyebrow">Perfil seleccionado</span><br><b>${sup ? "Supervisor de calidad" : "Operario"}</b></span></div>
        <div class="field"><label for="u">Usuario</label>
          <div class="input">${I.user}<input id="u" name="username" autocomplete="username" required placeholder="${sup ? "supervisor_qa" : "operario_pc10"}"></div></div>
        <div class="field"><label for="p">Contraseña</label>
          <div class="input">${I.lock}<input id="p" name="password" type="password" autocomplete="current-password" required>
          <button type="button" class="icon-btn" id="eye" aria-label="Mostrar u ocultar contraseña">${I.eye}</button></div></div>
        <div class="error" id="err"></div>
        <button class="btn btn-primary block" id="go">Ingresar ›</button>
        <button type="button" class="link" id="back">← Volver a seleccionar perfil</button>
        <div class="hint">Acceso por rol: cada usuario solo entra con su perfil. Las contraseñas se guardan cifradas (PBKDF2).</div>
      </form></div>`;
    const $p = $app.querySelector("#p");
    $app.querySelector("#eye").onclick = () => { $p.type = $p.type === "password" ? "text" : "password"; };
    $app.querySelector("#back").onclick = () => { S.perfil = null; viewPerfil(); };
    $app.querySelector("form").onsubmit = async (e) => {
      e.preventDefault();
      const btn = $app.querySelector("#go"); btn.disabled = true;
      try {
        const r = await api("/login", { method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ usuario: $app.querySelector("#u").value, password: $p.value, perfil: S.perfil }) });
        S.token = r.token; S.view = "inicio"; await render();
      } catch (err) { $app.querySelector("#err").textContent = err.message; btn.disabled = false; }
    };
    $app.querySelector("#u").focus();
  }

  async function logout() {
    try { await api("/logout", { method: "POST" }); } catch { /* ya expiró */ }
    S.token = null; S.perfil = null; S.last = null; viewPerfil();
  }

  function topbar(eyebrow, title) {
    const e = S.estado; const u = e.usuario; const m = e.modelo;
    const initials = u.rol === "supervisor" ? "SC" : "OP";
    return `
      <header class="topbar">
        ${u.rol === "operario" ? logo() + '<span class="divider"></span>' : ""}
        <div><div class="eyebrow">${esc(eyebrow)}</div><h1>${esc(title)}</h1></div>
        <span class="spacer"></span>
        <span class="pill ${m.cargado ? "ok" : "bad"}"><span class="dot"></span>${m.cargado ? "Sistema disponible" : "Modelo no disponible"}</span>
        <span class="pill demo" title="El modelo responde solo OK / DEFECTO (alcance a)">Modelo v${esc(m.version)} · modo ${esc(e.modo)}</span>
        <span class="divider"></span>
        <span class="who"><span class="avatar">${initials}</span><span><b>${esc(u.nombre)}</b><small>${esc(u.estacion)} · Montaje</small></span></span>
        ${u.rol === "operario" ? `<button class="btn btn-ghost" id="logout">${I.out} Cerrar sesión</button>` : ""}
      </header>`;
  }

  // ---------- Pantalla 3: panel del operario ----------
  async function viewOperario() {
    const [res, ins] = await Promise.all([api("/resumen"), api("/inspecciones?turno=true&limit=50")]);
    const k = res.kpis; const last = S.last || ins.registros[0] || null;
    const est = last ? (last.estado || (last.review_required ? "REVISION" : last.verdict)) : null;
    const lastId = last && (last.inspection_id || last.id);
    const ts = last ? new Date(last.timestamp || last.ts) : null;
    $app.innerHTML = `
      ${topbar(`Operación · Turno ${S.estado.turno}`, "Panel de operación")}
      <main class="page">
        <div class="grid-op">
          <section class="card">
            <div class="card-h"><div><div class="eyebrow">Último producto inspeccionado</div>
              <h2>${last ? esc(last.filename || last.archivo || "—") : "Sin inspecciones en este turno"}</h2></div>
              <span class="spacer"></span><span class="muted">${ts ? `Hoy · ${ts.toLocaleTimeString("es-SV")}` : ""}</span></div>
            <div class="viewer" id="viewer">
              ${last && (last.tiene_imagen !== false) ? `<img src="${imgUrl(lastId)}" alt="Machete inspeccionado">
                <span class="tag l"><span class="rec"></span>CAPTURA · CÁMARA DEL CELULAR</span>
                <span class="tag r">${esc((lastId || "").slice(0, 8).toUpperCase())}</span>` : ""}
              <div class="drop" id="drop" ${last && last.tiene_imagen !== false ? 'style="display:none"' : ""}>
                ${I.upload}<strong>Arrastra la foto del machete aquí</strong>o usa el botón «Inspeccionar nueva pieza»</div>
            </div>
            <div class="capture-bar">
              <input type="file" id="file" accept="image/jpeg,image/png,image/webp" hidden>
              <button class="btn btn-primary" id="pick">${I.scan} Inspeccionar nueva pieza</button>
              <span class="muted" id="busy"></span>
            </div>
          </section>
          ${resultCard(last, est)}
        </div>
        <div class="kpis">
          ${kpi(I.scan, "", "Inspecciones del turno", fmt(k.total), "")}
          ${kpi(I.x, "t-bad", "Rechazados", fmt(k.rechazados), "DEFECTO con confianza alta")}
          ${kpi(I.warn, "t-rev", "En revisión de QA", fmt(k.revision), "Pendientes de confirmar")}
          ${kpi(I.spark, "t-ok", "Tasa de aprobación", pct(k.tasa_aprobacion), "Aprobados / inspeccionados")}
        </div>
        <section class="card">
          <div class="card-h"><div><div class="eyebrow">Turno ${S.estado.turno}</div><h2>Historial de inspecciones del turno</h2></div>
            <span class="spacer"></span><span class="pill demo">${fmt(ins.total)} registros</span></div>
          ${table(ins.registros, false)}
        </section>
      </main>`;
    $app.querySelector("#logout").onclick = logout;
    const $file = $app.querySelector("#file");
    $app.querySelector("#pick").onclick = () => $file.click();
    $file.onchange = () => $file.files[0] && inspectFile($file.files[0]);
    const viewer = $app.querySelector("#viewer"); const drop = $app.querySelector("#drop");
    ["dragenter", "dragover"].forEach((ev) => viewer.addEventListener(ev, (e) => { e.preventDefault(); drop.style.display = ""; drop.classList.add("over"); }));
    ["dragleave", "drop"].forEach((ev) => viewer.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.remove("over"); }));
    viewer.addEventListener("drop", (e) => e.dataTransfer.files[0] && inspectFile(e.dataTransfer.files[0]));
    bindRows(ins.registros);
  }

  async function inspectFile(file) {
    const busy = $app.querySelector("#busy"); const btn = $app.querySelector("#pick");
    btn.disabled = true; busy.textContent = "Analizando imagen con el modelo…";
    try {
      const fd = new FormData(); fd.append("file", file);
      const r = await api("/inspect", { method: "POST", body: fd });
      S.last = { ...r, tiene_imagen: true, estado: r.review_required ? "REVISION" : r.verdict };
      await viewOperario();
      toast(`${LABEL[S.last.estado]} · confianza ${(r.confidence * 100).toFixed(1)}%`);
    } catch (err) {
      busy.textContent = ""; btn.disabled = false;
      toast(`No se pudo inspeccionar: ${err.message}`, true);
    }
  }

  function resultCard(last, est) {
    if (!last) {
      return `<section class="card result"><div class="head"><span class="icon-tile">${I.scan}</span>
        <div><div class="eyebrow">Resultado de inspección</div><div class="state" style="font-size:22px">Esperando pieza</div></div></div>
        <div class="facts"><p class="muted">Sube o arrastra una foto del mango del machete para inspeccionarla.</p></div>
        <div class="note">Coloca el machete con el mango visible y bien iluminado.</div></section>`;
    }
    const conf = (last.confidence || 0) * 100;
    const pdef = last.p_defect != null ? last.p_defect : (last.verdict === "OK" ? 1 - last.confidence : last.confidence);
    return `
      <section class="card result ${CLS[est]}">
        <div class="head"><span class="icon-tile ${{ OK: "t-ok", DEFECTO: "t-bad", REVISION: "t-rev" }[est]}">${stateIcon(est)}</span>
          <div><div class="eyebrow">Resultado de inspección</div><div class="state">${LABEL[est]}</div></div></div>
        <div class="facts">
          <div><div class="eyebrow">Veredicto del modelo</div><div class="v">${esc(last.verdict)}${est === "REVISION" ? " · enviado a QA por confianza intermedia" : ""}</div></div>
          <div><div class="eyebrow">Confianza del modelo</div><div class="v">${conf.toFixed(1)}%</div>
            <div class="bar"><span style="width:${Math.max(2, conf)}%"></span></div></div>
          <div><div class="eyebrow">Probabilidad de defecto</div><div class="v">${(pdef * 100).toFixed(1)}%</div></div>
          <div><div class="eyebrow">Tipo de defecto</div><div class="v muted" style="font-weight:500">Lo confirma QA · el modelo (modo a) solo decide Pass/Fail</div></div>
          <div style="display:flex;gap:24px"><div><div class="eyebrow">Tiempo</div><div class="v">${last.inference_ms} ms</div></div>
            <div><div class="eyebrow">Modelo</div><div class="v">v${esc(last.model_version)}</div></div></div>
        </div>
        <div class="note">${esc(last.message || "")} Resultado de un modelo de demostración entrenado con pocas imágenes: no sustituye la inspección de QA.</div>
      </section>`;
  }

  function kpi(icon, tone, label, value, sub) {
    return `<div class="card kpi"><span class="icon-tile ${tone}">${icon}</span>
      <div><div class="eyebrow">${label}</div><div class="val">${value}</div>${sub ? `<small>${sub}</small>` : ""}</div></div>`;
  }

  function statusChip(r) {
    const e = r.estado; return `<span class="st ${CLS[e]}">${e === "OK" ? "✓" : e === "DEFECTO" ? "✕" : "⚠"} ${LABEL[e]}</span>`;
  }
  function qaChip(r) {
    if (!r.qa_decision) return r.estado === "REVISION" ? '<span class="muted">Pendiente</span>' : '<span class="muted">—</span>';
    return r.qa_decision === "OK" ? '<span class="st ok">✓ OK (QA)</span>'
      : `<span class="st bad">✕ ${esc(r.qa_defecto || "Defecto")}</span>`;
  }
  function table(rows, full) {
    if (!rows.length) return '<div class="empty">Todavía no hay inspecciones registradas.</div>';
    return `<div style="overflow:auto"><table><thead><tr>
      <th>Inspección</th><th>Archivo</th>${full ? "<th>Estación</th>" : ""}<th>Fecha y hora</th><th>Resultado</th>
      <th>Confianza</th>${full ? "<th>Confirmación QA</th><th>Usuario</th>" : ""}<th></th></tr></thead><tbody>
      ${rows.map((r) => `<tr class="clickable" data-id="${esc(r.id)}">
        <td class="code">${esc(r.id.slice(0, 8).toUpperCase())}</td><td>${esc(r.archivo || "—")}</td>
        ${full ? `<td><span class="station">${esc(r.estacion)}</span>Montaje</td>` : ""}
        <td>${esc(r.fecha_local)} · ${esc(r.hora_local)}</td><td>${statusChip(r)}</td>
        <td>${(r.confidence * 100).toFixed(1)}%</td>
        ${full ? `<td>${qaChip(r)}</td><td>${esc(r.usuario || r.origen || "—")}</td>` : ""}<td class="muted">›</td></tr>`).join("")}
      </tbody></table></div>`;
  }
  function bindRows(rows) {
    $app.querySelectorAll("tr[data-id]").forEach((tr) => tr.addEventListener("click", () => detail(rows.find((r) => r.id === tr.dataset.id))));
  }

  // ---------- Detalle + revisión humana ----------
  function detail(r) {
    const sup = S.estado.usuario.rol === "supervisor";
    const bg = document.createElement("div"); bg.className = "drawer-bg";
    let decision = r.qa_decision || null;
    bg.innerHTML = `<aside class="drawer" role="dialog" aria-label="Detalle de inspección">
      <div class="card-h"><div><div class="eyebrow">Detalle de inspección</div><h2>${esc(r.archivo || r.id)}</h2></div>
        <span class="spacer"></span><button class="btn btn-ghost" id="close">Cerrar</button></div>
      ${r.tiene_imagen ? `<img src="${imgUrl(r.id)}" alt="Imagen inspeccionada">` : '<div class="empty">Inspección hecha por la API (sin imagen guardada)</div>'}
      <div class="kv">
        <div><div class="eyebrow">Resultado</div><div class="v">${statusChip(r)}</div></div>
        <div><div class="eyebrow">Confianza</div><div class="v">${(r.confidence * 100).toFixed(1)}%</div></div>
        <div><div class="eyebrow">Probabilidad de defecto</div><div class="v">${(r.p_defect * 100).toFixed(1)}%</div></div>
        ${sup ? `<div><div class="eyebrow">Umbral aplicado</div><div class="v">${r.threshold}</div></div>` : ""}
        <div><div class="eyebrow">Modelo / dataset</div><div class="v">v${esc(r.model_version)} · ${esc(r.dataset_version || "—")}</div></div>
        <div><div class="eyebrow">Tiempo de inferencia</div><div class="v">${r.inference_ms} ms</div></div>
        <div><div class="eyebrow">Fecha y hora</div><div class="v">${esc(r.fecha_local)} ${esc(r.hora_local)}</div></div>
        <div><div class="eyebrow">ID de inspección</div><div class="v code">${esc(r.id)}</div></div>
      </div>
      ${sup ? `<form class="review"><div><div class="eyebrow">Revisión humana · QA</div>
          <b>${r.qa_decision ? `Revisado por ${esc(r.qa_revisor)}` : "Confirma el estado real de la pieza"}</b></div>
          <div class="seg"><button type="button" data-d="OK" class="ok">✓ Pieza OK</button><button type="button" data-d="DEFECTO" class="bad">✕ Pieza con defecto</button></div>
          <label class="eyebrow" for="def">Tipo de defecto (PC10)</label>
          <select id="def"><option value="">— Seleccione —</option>${S.estado.defectos_catalogo.map((d) => `<option ${r.qa_defecto === d ? "selected" : ""}>${esc(d)}</option>`).join("")}</select>
          <textarea id="nota" rows="2" placeholder="Nota (opcional)">${esc(r.qa_nota || "")}</textarea>
          <button class="btn btn-primary">Guardar revisión</button>
          <small class="muted">La confirmación de QA es la etiqueta verificada que alimenta el reentrenamiento.</small></form>`
        : `<div class="review"><div class="eyebrow">Revisión humana · QA</div><div>${qaChip(r)}</div></div>`}
    </aside>`;
    document.body.appendChild(bg);
    const close = () => bg.remove();
    bg.addEventListener("click", (e) => e.target === bg && close());
    bg.querySelector("#close").onclick = close;
    if (!sup) return;
    const segs = bg.querySelectorAll(".seg button");
    const paint = () => segs.forEach((b) => b.classList.toggle("on", b.dataset.d === decision));
    segs.forEach((b) => (b.onclick = () => { decision = b.dataset.d; paint(); }));
    paint();
    bg.querySelector("form").onsubmit = async (e) => {
      e.preventDefault();
      if (!decision) return toast("Elija si la pieza está OK o tiene defecto", true);
      try {
        await api(`/revisiones/${encodeURIComponent(r.id)}`, { method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ decision, defecto: bg.querySelector("#def").value || null, nota: bg.querySelector("#nota").value || null }) });
        close(); toast("Revisión guardada"); render();
      } catch (err) { toast(err.message, true); }
    };
  }

  // ---------- Pantalla 4: panel del supervisor ----------
  function sidebar(pend) {
    const m = S.estado.modelo;
    const item = (v, icon, label, badge) => `<button data-v="${v}" class="${S.view === v ? "on" : ""}">${icon}${label}${badge ? `<span class="badge">${badge}</span>` : ""}</button>`;
    return `<aside class="side">${logo()}
      <div class="assigned"><span class="station">PC10</span><div><div class="eyebrow">Estación asignada</div><b>Montaje</b></div></div>
      <div class="eyebrow">Menú principal</div>
      <nav class="nav">${item("inicio", I.home, "Inicio")}${item("revision", I.list, "Revisión QA", pend || "")}${item("historial", I.hist, "Historial")}${item("metricas", I.spark, "Métricas del modelo")}</nav>
      <div class="foot"><div class="sys">Estado del sistema<b class="${m.cargado ? "" : "off"}">${m.cargado ? "Disponible" : "Modelo no cargado"}</b></div>
        <button class="btn btn-ghost" id="logout">${I.out} Cerrar sesión</button></div></aside>`;
  }

  async function viewSupervisor() {
    const res = await api("/resumen");
    let body = "";
    if (S.view === "inicio") body = supInicio(res);
    else if (S.view === "metricas") body = supMetricas(await api("/metricas"));
    else {
      const f = S.filters; const q = new URLSearchParams();
      if (S.view === "revision") q.set("resultado", "REVISION");
      else { if (f.desde) q.set("desde", f.desde); if (f.hasta) q.set("hasta", f.hasta); if (f.resultado) q.set("resultado", f.resultado); }
      const ins = await api(`/inspecciones?${q}&limit=500`);
      body = S.view === "revision" ? supRevision(ins) : supHistorial(ins);
      S._rows = ins.registros;
    }
    const titles = { inicio: "Panel de supervisión", revision: "Revisión de QA", historial: "Historial", metricas: "Métricas del modelo" };
    $app.innerHTML = `<div class="shell">${sidebar(res.revision.pendientes)}<div>
      ${topbar("Control de calidad · Vista general", titles[S.view])}<main class="page">${body}</main></div></div>`;
    $app.querySelector("#logout").onclick = logout;
    $app.querySelectorAll(".nav [data-v]").forEach((b) => (b.onclick = () => { S.view = b.dataset.v; render(); }));
    if (S.view === "revision" || S.view === "historial") bindRows(S._rows);
    if (S.view === "metricas") $app.querySelectorAll("[data-tab]").forEach((b) => (b.onclick = () => { S.metricTab = b.dataset.tab; render(); }));
    if (S.view === "historial") bindFilters();
    bindTips();
  }

  function supInicio(res) {
    const k = res.kpis; const r = res.revision;
    const donutData = [["OK", k.aprobados], ["REVISION", k.revision], ["DEFECTO", k.rechazados]];
    return `
      <div class="kpis" style="margin-top:0">
        ${kpi(I.scan, "", "Total inspeccionado", fmt(k.total), `Tiempo medio ${k.tiempo_medio_ms ?? "—"} ms`)}
        ${kpi(I.check, "t-ok", "Productos aprobados", fmt(k.aprobados), "Veredicto OK del modelo")}
        ${kpi(I.x, "t-bad", "Rechazados", fmt(k.rechazados), `${fmt(k.revision)} más en revisión`)}
        ${kpi(I.spark, "t-rev", "Tasa de aprobación", pct(k.tasa_aprobacion), `Confianza media ${k.confianza_media != null ? (k.confianza_media * 100).toFixed(1) + "%" : "—"}`)}
      </div>
      <div class="grid-2">
        <section class="card"><div class="card-h"><div><div class="eyebrow">Resultados registrados</div><h2>Aprobados vs. observados</h2></div></div>
          <div class="card-b"><div class="donut-wrap">${donut(donutData, k)}
          <div class="legend">${donutData.map(([e, n]) => `<div class="row"><span class="sw" style="background:${COLORS[e]}"></span>
            <span>${LABEL[e]}<small>${fmt(n)} piezas</small></span><b>${k.total ? pct((100 * n) / k.total) : "—"}</b></div>`).join("")}</div></div></div></section>
        <section class="card"><div class="card-h"><div><div class="eyebrow">Análisis de defectos · confirmados por QA</div><h2>Defectos más frecuentes</h2></div>
          <span class="spacer"></span><span class="muted">${fmt(r.revisadas)} revisadas</span></div>
          <div class="card-b">${defectBars(res.defectos_confirmados)}</div></section>
      </div>
      <div class="grid-2">
        <section class="card"><div class="card-h"><div><div class="eyebrow">Evolución</div><h2>Inspecciones por día</h2></div></div>
          <div class="card-b">${columns(res.por_dia)}</div></section>
        <section class="card"><div class="card-h"><div><div class="eyebrow">Humano en el bucle</div><h2>Revisión de QA y desempeño del modelo</h2></div></div>
          <div class="card-b" style="display:grid;grid-template-columns:1fr 1fr;gap:18px">
            <div><div class="eyebrow">Pendientes de revisión</div><div style="font-size:28px;font-weight:700;color:var(--rev-ink)">${fmt(r.pendientes)}</div></div>
            <div><div class="eyebrow">Piezas revisadas por QA</div><div style="font-size:28px;font-weight:700">${fmt(r.revisadas)}</div></div>
            <div><div class="eyebrow">Acuerdo modelo vs. QA</div><div style="font-size:28px;font-weight:700">${pct(r.acuerdo_modelo_qa)}</div></div>
            <div><div class="eyebrow">Falsos PASS detectados</div><div style="font-size:28px;font-weight:700;color:var(--bad)">${fmt(r.falsos_pass_detectados)}</div></div>
            <p class="muted" style="grid-column:1/-1;margin:0;font-size:13px">Cada pieza que QA confirma queda como etiqueta verificada para el siguiente reentrenamiento. Un aumento de falsos PASS o una caída del acuerdo indican que el modelo se degradó.</p>
          </div></section>
      </div>
      <section class="card"><div class="card-h"><div><div class="eyebrow">Estado por estación</div><h2>Línea de producción</h2></div>
        <span class="spacer"></span><span class="pill demo"><span class="dot"></span>PC08 y PC12: datos de demostración (sin integración)</span></div>
        <div class="stations">${res.estaciones.map((s) => `<div class="${s.codigo === "PC10" ? "me" : ""}">
          <span class="station">${s.codigo}</span><div><b>${esc(s.nombre)}</b><br><small class="muted">${esc(s.estado)}${s.demo ? " · DEMO" : ` · ${fmt(s.total)} reales`}</small></div>
          <div class="rate">${pct(s.tasa_aprobacion)}<small>aprobación</small></div></div>`).join("")}</div></section>`;
  }

  function supRevision(ins) {
    return `<section class="card"><div class="card-h"><div><div class="eyebrow">Cola de revisión</div><h2>Piezas marcadas DEFECTO por confianza intermedia</h2>
      <p class="muted" style="margin:6px 0 0">El modelo no estuvo seguro y no aprobó la pieza. Ábrela, revísala físicamente y confirma su estado.</p></div>
      <span class="spacer"></span><span class="pill rev">${fmt(ins.total)} registros</span></div>${table(ins.registros, true)}</section>`;
  }

  function supHistorial(ins) {
    const f = S.filters;
    return `<div class="eyebrow">Consulta histórica</div><h1 style="font-size:30px;margin:6px 0 4px">Historial de inspecciones</h1>
      <p class="muted" style="margin:0 0 18px">Consulta y filtra los registros reales de la estación PC10.</p>
      <section class="card" style="margin-bottom:18px"><form class="filters" id="flt">
        <span style="display:flex;gap:10px;align-items:center;color:var(--brand)">${I.filter}<b style="color:var(--ink)">Filtros</b></span>
        <label>Estación<select disabled><option>PC10 · Montaje</option></select></label>
        <label>Desde<input type="date" name="desde" value="${esc(f.desde || "")}"></label>
        <label>Hasta<input type="date" name="hasta" value="${esc(f.hasta || "")}"></label>
        <label>Resultado<select name="resultado"><option value="">Todos</option>
          ${["OK", "DEFECTO", "REVISION"].map((e) => `<option value="${e}" ${f.resultado === e ? "selected" : ""}>${LABEL[e]}</option>`).join("")}</select></label>
        <button class="btn btn-primary">Aplicar</button><button type="button" class="btn btn-ghost" id="clr">Limpiar filtros</button>
      </form></section>
      <section class="card"><div class="card-h"><div><div class="eyebrow">Registros de inspección</div><h2>Resultados encontrados</h2></div>
        <span class="spacer"></span><span class="pill demo">${fmt(ins.total)} registros</span>
        <button type="button" class="btn btn-ghost" id="reset" style="color:#c92a2a;border-color:#f1aeb5;margin-left:10px">Reiniciar historial</button></div>${table(ins.registros, true)}</section>`;
  }
  function confirmReset() {
    const bg = document.createElement("div"); bg.className = "drawer-bg";
    bg.style.cssText = "justify-content:center;align-items:center";
    bg.innerHTML = `<div class="card" role="dialog" aria-label="Reiniciar historial" style="max-width:440px;padding:24px;margin:16px">
      <div class="eyebrow" style="color:#c92a2a">Acción permanente</div>
      <h2 style="margin:6px 0 10px">¿Reiniciar el historial?</h2>
      <p class="muted" style="margin:0 0 18px">Se borrarán todas las inspecciones, sus fotos y las revisiones de QA. Los usuarios no se borran. Esta acción no se puede deshacer.</p>
      <div style="display:flex;gap:10px;justify-content:flex-end">
        <button type="button" class="btn btn-ghost" id="no">Cancelar</button>
        <button type="button" class="btn btn-primary" id="si" style="background:#c92a2a;border-color:#c92a2a">Borrar historial</button></div></div>`;
    document.body.appendChild(bg);
    const close = () => bg.remove();
    bg.addEventListener("click", (e) => e.target === bg && close());
    bg.querySelector("#no").onclick = close;
    bg.querySelector("#si").onclick = async () => {
      bg.querySelector("#si").disabled = true;
      try {
        const r = await api("/inspecciones", { method: "DELETE" });
        close(); S.last = null; S.filters = {};
        toast(`Historial reiniciado · ${fmt(r.inspecciones_borradas)} inspecciones borradas`);
        render();
      } catch (err) { close(); toast(`No se pudo reiniciar: ${err.message}`, true); }
    };
  }
  function bindFilters() {
    const form = $app.querySelector("#flt");
    form.onsubmit = (e) => { e.preventDefault(); S.filters = Object.fromEntries(new FormData(form)); render(); };
    $app.querySelector("#clr").onclick = () => { S.filters = {}; render(); };
    const reset = $app.querySelector("#reset");
    if (reset) reset.onclick = confirmReset;
  }

  // ---------- Métricas del modelo ----------
  const TABS = { prueba: "Prueba", validacion_cruzada: "Validación cruzada", operacion_qa: "En operación (QA)" };
  const TAB_NOTE = {
    prueba: "2 machetes completos apartados desde el inicio; el modelo nunca los vio. Se evaluaron una sola vez.",
    validacion_cruzada: "Cada machete se predijo con un modelo entrenado sin él (dejando un machete fuera). Con estas predicciones se eligió el umbral.",
    operacion_qa: "Piezas inspeccionadas en este sistema que QA ya confirmó. Crece con el uso y sirve para detectar si el modelo se degrada.",
  };
  const p100 = (x) => (x == null ? "—" : `${(x * 100).toFixed(1)}%`);

  function supMetricas(m) {
    const tab = S.metricTab || "prueba";
    const d = m[tab];
    const md = m.modelo; const ds = m.dataset || {}; const tr = m.entrenamiento || {};
    const card = (label, val, help) => `<div class="card kpi" style="display:block"><div class="eyebrow">${label}</div>
      <div class="val">${val}</div><small>${help}</small></div>`;
    return `
      <div class="eyebrow">Desempeño del modelo</div>
      <h1 style="font-size:30px;margin:6px 0 4px">Métricas del modelo v${esc(md.version)}</h1>
      <p class="muted" style="margin:0 0 16px">Clase positiva = DEFECTO. Umbral ${md.umbral} · zona de revisión hasta ${md.umbral_revision ?? "—"} · ${esc(md.estado_umbral)}</p>
      <div class="seg" style="grid-template-columns:repeat(3,minmax(0,1fr));max-width:620px;margin-bottom:8px">
        ${Object.entries(TABS).map(([k, v]) => `<button data-tab="${k}" class="${k === tab ? "on ok" : ""}">${v}</button>`).join("")}</div>
      <p class="muted" style="font-size:13px;margin:6px 0 18px">${TAB_NOTE[tab]}</p>
      ${d && d.n < 20 ? `<div class="pill rev" style="margin:-6px 0 16px">Muestra muy pequeña (n = ${d.n}): estas cifras no son concluyentes</div>` : ""}
      ${!d ? `<section class="card"><div class="empty">${tab === "operacion_qa" ? "Aún no hay piezas confirmadas por QA. Confirma piezas en «Revisión QA» o desde el historial." : "Sin datos en la ficha del modelo."}</div></section>` : `
      <div class="kpis" style="grid-template-columns:repeat(3,minmax(0,1fr));margin-top:0">
        ${card("Accuracy", p100(d.accuracy), `Aciertos totales · ${d.matriz.vp + d.matriz.vn} de ${d.n}`)}
        ${card("Precisión", p100(d.precision), "De lo marcado DEFECTO, cuánto lo era")}
        ${card("Recall · sensibilidad", p100(d.recall), "De los defectuosos, cuántos detectó")}
        ${card("F1-score", d.f1 == null ? "—" : d.f1.toFixed(3), "Media armónica de precisión y recall")}
        ${card("Especificidad", p100(d.especificidad), "De los buenos, cuántos aprobó")}
        ${card("AUC", d.auc == null ? "—" : d.auc.toFixed(3), "0.5 = azar · 1.0 = perfecto")}
      </div>
      <div class="grid-2">
        <section class="card"><div class="card-h"><div><div class="eyebrow">${TABS[tab]} · ${d.n} fotos</div><h2>Matriz de confusión</h2></div></div>
          <div class="card-b">${confMatrix(d.matriz)}
          <p class="muted" style="font-size:13px;margin:14px 0 0">Tasa de falsos PASS: <b style="color:var(--bad)">${p100(d.tasa_falsos_pass)}</b> de los defectuosos se aprobaron.
          Tasa de falsos rechazos: <b>${p100(d.tasa_falsos_rechazos)}</b> de los buenos se rechazaron.</p></div></section>
        <section class="card"><div class="card-h"><div><div class="eyebrow">Validación cruzada</div><h2>Elección del umbral</h2></div></div>
          <div class="card-b">${sweepChart(m.barrido_umbrales, md.umbral)}
          <p class="muted" style="font-size:13px;margin:12px 0 0">${esc(m.regla_umbral || "")}</p></div></section>
      </div>`}
      <section class="card"><div class="card-h"><div><div class="eyebrow">Trazabilidad</div><h2>Cómo se obtuvieron estas métricas</h2></div></div>
        <div class="kv" style="grid-template-columns:repeat(4,minmax(0,1fr))">
          <div><div class="eyebrow">Fotos / machetes</div><div class="v">${fmt(ds.fotos)} / ${fmt(ds.machetes)}</div></div>
          <div><div class="eyebrow">Por clase</div><div class="v">${Object.entries(ds.por_clase || {}).map(([k, v]) => `${esc(k)} ${v}`).join(" · ") || "—"}</div></div>
          <div><div class="eyebrow">Machetes de prueba</div><div class="v">${esc((ds.prueba_machetes || []).join(", ") || "—")}</div></div>
          <div><div class="eyebrow">Modelo base</div><div class="v">${esc(tr.base || md.nombre)}</div></div>
          <div><div class="eyebrow">Imagen / épocas</div><div class="v">${tr.imgsz ?? md.imgsz ?? "—"} px · ${tr.epochs ?? "—"}</div></div>
          <div><div class="eyebrow">Preproceso</div><div class="v">${esc(tr.preproceso || md.preproceso || "—")}</div></div>
          <div><div class="eyebrow">Semilla</div><div class="v">${tr.seed ?? "—"}</div></div>
          <div><div class="eyebrow">Entrenado</div><div class="v">${md.entrenado ? new Date(md.entrenado).toLocaleString("es-SV") : "—"}</div></div>
        </div>
        <div class="note">${esc(m.advertencia || "")}</div></section>`;
  }

  function confMatrix(c) {
    const cell = (n, label, bg, ink) => `<td style="background:${bg};color:${ink};text-align:center;padding:16px;border:2px solid #fff;border-radius:8px">
      <div style="font-size:26px;font-weight:700">${n}</div><div style="font-size:12px">${label}</div></td>`;
    return `<table style="border-collapse:separate;border-spacing:0"><thead><tr><th style="background:none"></th>
      <th style="background:none;text-align:center">Predicho DEFECTO</th><th style="background:none;text-align:center">Predicho OK</th></tr></thead><tbody>
      <tr><th style="background:none">Real Defectuoso</th>${cell(c.vp, "Verdadero positivo", "var(--ok-soft)", "var(--ok)")}${cell(c.fn, "Falso PASS", "var(--bad-soft)", "var(--bad)")}</tr>
      <tr><th style="background:none">Real Bueno</th>${cell(c.fp, "Falso rechazo", "var(--rev-soft)", "var(--rev-ink)")}${cell(c.vn, "Verdadero negativo", "var(--ok-soft)", "var(--ok)")}</tr>
      </tbody></table>`;
  }

  function sweepChart(rows, chosen) {
    if (!rows || !rows.length) return '<div class="empty">La ficha del modelo no incluye el barrido de umbrales.</div>';
    const W = 600, H = 200, L = 34, B = 26, T = 14, RP = 96;
    const max = Math.max(...rows.map((r) => Math.max(r.falsos_PASS, r.falsos_rechazos)), 1);
    const x = (u) => L + ((u - 0.05) / 0.9) * (W - L - RP);
    const y = (v) => T + (1 - v / max) * (H - T - B);
    const series = [["falsos_PASS", "Falsos PASS", "#dc2626"], ["falsos_rechazos", "Falsos rechazos", "#2563eb"]];
    let svg = [0, Math.round(max / 2), max].map((t) => `<line x1="${L}" x2="${W - RP}" y1="${y(t)}" y2="${y(t)}" stroke="#efede8"/>
      <text x="${L - 6}" y="${y(t) + 4}" font-size="10" text-anchor="end" fill="#7b8794">${t}</text>`).join("");
    [0.05, 0.25, 0.5, 0.75, 0.95].forEach((u) => (svg += `<text x="${x(u)}" y="${H - 8}" font-size="10" text-anchor="middle" fill="#7b8794">${u}</text>`));
    svg += `<line x1="${x(chosen)}" x2="${x(chosen)}" y1="${T}" y2="${H - B}" stroke="#52606d" stroke-width="1"/>
      <text x="${x(chosen) + 5}" y="${T + 10}" font-size="10" fill="#52606d">umbral elegido ${chosen}</text>`;
    series.forEach(([k, label, col]) => {
      svg += `<polyline fill="none" stroke="${col}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round" points="${rows.map((r) => `${x(r.umbral)},${y(r[k])}`).join(" ")}"/>`;
      const last = rows[rows.length - 1];
      svg += `<text x="${x(last.umbral) + 8}" y="${y(last[k]) + 4}" font-size="11" fill="#52606d">${label}</text>`;
    });
    rows.forEach((r) => {
      const tip = `Umbral ${r.umbral} · falsos PASS ${r.falsos_PASS} · falsos rechazos ${r.falsos_rechazos} · accuracy ${(r.accuracy * 100).toFixed(1)}%`;
      series.forEach(([k, , col]) => (svg += `<circle cx="${x(r.umbral)}" cy="${y(r[k])}" r="4" fill="${col}" stroke="#fff" stroke-width="2" data-tip="${tip}"/>`));
    });
    const legend = series.map(([, label, col]) => `<span style="display:inline-flex;gap:6px;align-items:center;margin-right:14px;font-size:12px;color:#52606d"><span style="width:14px;height:2px;background:${col};display:inline-block"></span>${label}</span>`).join("");
    return `<div style="margin-bottom:8px">${legend}</div><svg viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-label="Falsos PASS y falsos rechazos según el umbral">${svg}</svg>
      <div class="muted" style="font-size:11px;text-align:center">Umbral de probabilidad de defecto</div>`;
  }

  // ---------- Gráficos (SVG, sin librerías) ----------
  function donut(data, k) {
    const total = data.reduce((a, [, n]) => a + n, 0);
    const R = 74, r = 56, cx = 90, cy = 90, gap = total > 0 && data.filter(([, n]) => n).length > 1 ? 0.025 : 0;
    let a0 = -Math.PI / 2; let segs = "";
    if (!total) segs = `<circle cx="${cx}" cy="${cy}" r="${(R + r) / 2}" fill="none" stroke="#efede8" stroke-width="${R - r}"/>`;
    data.forEach(([e, n]) => {
      if (!n) return;
      const a1 = a0 + (2 * Math.PI * n) / total;
      const s = a0 + gap / 2, en = Math.max(s + 0.001, a1 - gap / 2), large = en - s > Math.PI ? 1 : 0;
      const p = (rad, ang) => `${cx + rad * Math.cos(ang)} ${cy + rad * Math.sin(ang)}`;
      const d = n === total
        ? `M ${p(R, -Math.PI / 2)} A ${R} ${R} 0 1 1 ${p(R, Math.PI * 1.5 - 0.0001)} L ${p(r, Math.PI * 1.5 - 0.0001)} A ${r} ${r} 0 1 0 ${p(r, -Math.PI / 2)} Z`
        : `M ${p(R, s)} A ${R} ${R} 0 ${large} 1 ${p(R, en)} L ${p(r, en)} A ${r} ${r} 0 ${large} 0 ${p(r, s)} Z`;
      segs += `<path d="${d}" fill="${COLORS[e]}" data-tip="${LABEL[e]}: ${n} (${((100 * n) / total).toFixed(1)}%)"/>`;
      a0 = a1;
    });
    return `<svg width="180" height="180" viewBox="0 0 180 180" role="img" aria-label="Distribución de resultados">${segs}
      <text x="90" y="88" text-anchor="middle" font-size="24" font-weight="700" fill="#1f2933">${k.tasa_aprobacion != null ? k.tasa_aprobacion.toFixed(1) + "%" : "—"}</text>
      <text x="90" y="108" text-anchor="middle" font-size="10" letter-spacing="1" fill="#7b8794">APROBACIÓN</text></svg>`;
  }
  function defectBars(rows) {
    if (!rows.length) return '<div class="empty">Aún no hay defectos confirmados por QA.<br><small>Revisa piezas en «Revisión QA» para alimentar este análisis.</small></div>';
    const max = Math.max(...rows.map((x) => x.n));
    return `<div class="hbar">${rows.map((x) => `<div data-tip="${esc(x.defecto)}: ${x.n}"><div class="lab"><span>${esc(x.defecto)}</span><b>${x.n}</b></div>
      <div class="track"><div class="fill" style="width:${(100 * x.n) / max}%"></div></div></div>`).join("")}</div>`;
  }
  function columns(days) {
    if (!days.length) return '<div class="empty">Sin inspecciones registradas.</div>';
    const H = 170, W = 520, pad = 28, n = days.length;
    const max = Math.max(...days.map((d) => d.OK + d.DEFECTO + d.REVISION));
    const band = (W - pad) / n, bw = Math.min(24, band * 0.6);
    const ticks = [0, Math.ceil(max / 2), max];
    let svg = ticks.map((t) => { const y = H - (t / max) * (H - 10); return `<line x1="${pad}" x2="${W}" y1="${y}" y2="${y}" stroke="#efede8"/><text x="${pad - 6}" y="${y + 4}" font-size="10" text-anchor="end" fill="#7b8794">${t}</text>`; }).join("");
    days.forEach((d, i) => {
      const x = pad + i * band + (band - bw) / 2; let y = H;
      const stack = ["OK", "REVISION", "DEFECTO"].filter((e) => d[e]);
      stack.forEach((e, j) => {
        const h = (d[e] / max) * (H - 10); const top = j === stack.length - 1;
        const hh = Math.max(1, h - (j > 0 ? 2 : 0));
        svg += top
          ? `<path d="M${x} ${y - (j > 0 ? 2 : 0)} V${y - h + 4} Q${x} ${y - h} ${x + 4} ${y - h} H${x + bw - 4} Q${x + bw} ${y - h} ${x + bw} ${y - h + 4} V${y - (j > 0 ? 2 : 0)} Z" fill="${COLORS[e]}" data-tip="${d.fecha} · ${LABEL[e]}: ${d[e]}"/>`
          : `<rect x="${x}" y="${y - h}" width="${bw}" height="${hh}" fill="${COLORS[e]}" data-tip="${d.fecha} · ${LABEL[e]}: ${d[e]}"/>`;
        y -= h;
      });
      svg += `<text x="${x + bw / 2}" y="${H + 16}" font-size="10" text-anchor="middle" fill="#7b8794">${d.fecha.slice(5).split("-").reverse().join("/")}</text>`;
    });
    const legend = ["OK", "REVISION", "DEFECTO"].map((e) => `<span style="display:inline-flex;gap:6px;align-items:center;margin-right:14px;font-size:12px;color:#52606d"><span class="sw" style="width:10px;height:10px;border-radius:3px;background:${COLORS[e]}"></span>${LABEL[e]}</span>`).join("");
    return `<div style="margin-bottom:10px">${legend}</div><svg viewBox="0 0 ${W} ${H + 22}" width="100%" role="img" aria-label="Inspecciones por día">${svg}</svg>`;
  }
  function bindTips() {
    let tip = document.querySelector(".chart-tip");
    if (!tip) { tip = document.createElement("div"); tip.className = "chart-tip"; document.body.appendChild(tip); }
    $app.querySelectorAll("[data-tip]").forEach((el) => {
      el.addEventListener("mousemove", (e) => { tip.textContent = el.dataset.tip; tip.style.left = `${e.clientX + 12}px`; tip.style.top = `${e.clientY + 12}px`; tip.style.opacity = 1; });
      el.addEventListener("mouseleave", () => (tip.style.opacity = 0));
    });
  }

  // ---------- Enrutador ----------
  async function render() {
    if (!S.token) return S.perfil ? viewLogin() : viewPerfil();
    try {
      S.estado = await api("/estado");
      return S.estado.usuario.rol === "supervisor" ? viewSupervisor() : viewOperario();
    } catch (err) { if (S.token) toast(err.message, true); }
  }
  fetch("/ui/api/branding").then((r) => r.json()).then((b) => { HAS_LOGO = !!b.logo; }).catch(() => {}).finally(render);
})();