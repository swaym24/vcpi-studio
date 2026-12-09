(async function () {
  const form = document.getElementById("profile");
  const $ = (id) => document.getElementById(id);
  const ADDONS = ["OnlineSecurity", "OnlineBackup", "DeviceProtection", "TechSupport", "StreamingTV", "StreamingMovies"];
  const ADDON_NAMES = { OnlineSecurity: "online security", OnlineBackup: "online backup", DeviceProtection: "device protection",
    TechSupport: "tech support", StreamingTV: "streaming TV", StreamingMovies: "streaming movies" };
  const PRESETS = {
    streamer: { tenure: 2, gender: "Male", SeniorCitizen: 0, Partner: "No", Dependents: "No", PhoneService: "Yes", MultipleLines: "Yes",
      InternetService: "Fiber optic", StreamingTV: "Yes", StreamingMovies: "Yes", PaperlessBilling: "Yes", PaymentMethod: "Electronic check" },
    family: { tenure: 58, gender: "Female", SeniorCitizen: 0, Partner: "Yes", Dependents: "Yes", PhoneService: "Yes", MultipleLines: "No",
      InternetService: "DSL", OnlineSecurity: "Yes", TechSupport: "Yes", OnlineBackup: "Yes", PaperlessBilling: "No", PaymentMethod: "Bank transfer (automatic)" },
    phone: { tenure: 30, gender: "Female", SeniorCitizen: 1, Partner: "Yes", Dependents: "No", PhoneService: "Yes", MultipleLines: "No",
      InternetService: "No", PaperlessBilling: "No", PaymentMethod: "Mailed check" },
  };

  let model, metrics;
  try {
    model = window.__VCPI_MODEL__ || await (await fetch("/model/model.json")).json();
    metrics = window.__VCPI_METRICS__ || await (await fetch("/model/metrics.json")).json();
  } catch (e) {
    $("band").textContent = "Model didn't load. Run the app with uvicorn and reload.";
    return;
  }

  // ---------- read / write the form
  function read() {
    const f = form.elements, p = {};
    p.tenure = Number(f.tenure.value);
    p.gender = form.querySelector("[name=gender]:checked").value;
    p.SeniorCitizen = f.SeniorCitizen.checked ? 1 : 0;
    p.Partner = f.Partner.checked ? "Yes" : "No";
    p.Dependents = f.Dependents.checked ? "Yes" : "No";
    p.InternetService = form.querySelector("[name=InternetService]:checked").value;
    p.PhoneService = f.PhoneService.checked ? "Yes" : "No";
    p.MultipleLines = p.PhoneService === "No" ? "No phone service" : f.MultipleLines.checked ? "Yes" : "No";
    ADDONS.forEach((k) => (p[k] = p.InternetService === "No" ? "No internet service" : f[k].checked ? "Yes" : "No"));
    p.PaperlessBilling = f.PaperlessBilling.checked ? "Yes" : "No";
    p.PaymentMethod = f.PaymentMethod.value;
    return p;
  }

  function write(p) {
    const f = form.elements;
    f.tenure.value = p.tenure;
    form.querySelector(`[name=gender][value="${p.gender}"]`).checked = true;
    f.SeniorCitizen.checked = !!p.SeniorCitizen;
    f.Partner.checked = p.Partner === "Yes";
    f.Dependents.checked = p.Dependents === "Yes";
    form.querySelector(`[name=InternetService][value="${p.InternetService}"]`).checked = true;
    f.PhoneService.checked = p.PhoneService === "Yes";
    f.MultipleLines.checked = p.MultipleLines === "Yes";
    ADDONS.forEach((k) => (f[k].checked = p[k] === "Yes"));
    f.PaperlessBilling.checked = p.PaperlessBilling === "Yes";
    f.PaymentMethod.value = p.PaymentMethod;
  }

  function syncDisabled(p) {
    const noNet = p.InternetService === "No";
    ADDONS.forEach((k) => (form.elements[k].disabled = noNet));
    $("addons").classList.toggle("off", noNet);
    form.elements.MultipleLines.disabled = p.PhoneService === "No";
    $("tenureOut").textContent = p.tenure;
  }

  // ---------- scoring helpers
  const score = (p) => VCPIModel.predict(model, p);
  const pct = (v) => VCPIModel.percentile(model, v);
  const level = (r) => (r < 33 ? ["Good value", "lvl-good"] : r < 67 ? ["Watch", "lvl-watch"] : ["At risk", "lvl-risk"]);
  const fmt = (v) => v.toFixed(2);

  // ---------- quantile dot strip
  const svg = $("strip"), NS = "http://www.w3.org/2000/svg";
  const P = model.meta.percentiles, lo = P[0], hi = P[100];
  const X0 = 10, X1 = 590, xOf = (v) => X0 + ((Math.min(Math.max(v, lo), hi) - lo) / (hi - lo)) * (X1 - X0);
  function el(tag, attrs, parent = svg) { const n = document.createElementNS(NS, tag); for (const k in attrs) n.setAttribute(k, attrs[k]); parent.appendChild(n); return n; }
  const dots = [];
  (function drawStrip() {
    // stack dots that collide so dense regions read as density
    const placed = [];
    for (let i = 0; i < 100; i++) {
      const v = (P[i] + P[i + 1]) / 2, x = xOf(v);
      let lvl = 0; while (placed.some((d) => d.lvl === lvl && Math.abs(d.x - x) < 7)) lvl++;
      placed.push({ x, lvl });
      dots.push(el("circle", { cx: x, cy: 62 - lvl * 7.5, r: 3.2, fill: i < 33 ? "#2f7d6b" : i < 67 ? "#c98a12" : "#c2412d", opacity: 0.35 }));
    }
    el("line", { x1: X0, x2: X1, y1: 70, y2: 70, stroke: "#c8d0c9" });
    [[lo, "lower = better value"], [hi, "higher = feels overcharged"]].forEach(([v, t], i) =>
      el("text", { x: xOf(v), y: 88, "font-size": 12, fill: "#4a5663", "text-anchor": i ? "end" : "start", "font-family": "IBM Plex Sans" }).textContent = t);
    const g = el("g", { id: "marker" });
    el("line", { x1: 0, x2: 0, y1: 0, y2: 70, stroke: "#17212b", "stroke-width": 2 }, g);
    el("circle", { cx: 0, cy: 0, r: 5, fill: "#17212b" }, g);
  })();

  // ---------- levers
  function candidates(p) {
    const out = [];
    const add = (label, change) => out.push({ label, next: Object.assign({}, p, change) });
    if (p.InternetService === "Fiber optic") add("Move to DSL", { InternetService: "DSL" });
    if (p.InternetService === "DSL") add("Upgrade to fibre", { InternetService: "Fiber optic" });
    if (p.InternetService !== "No") ADDONS.forEach((k) => add((p[k] === "Yes" ? "Drop " : "Add ") + ADDON_NAMES[k], { [k]: p[k] === "Yes" ? "No" : "Yes" }));
    if (p.PhoneService === "Yes") add(p.MultipleLines === "Yes" ? "Go to a single line" : "Add a second line", { MultipleLines: p.MultipleLines === "Yes" ? "No" : "Yes" });
    ["Electronic check", "Mailed check", "Bank transfer (automatic)", "Credit card (automatic)"].filter((m) => m !== p.PaymentMethod)
      .forEach((m) => add("Pay by " + m.replace(" (automatic)", " (auto)").toLowerCase(), { PaymentMethod: m }));
    add(p.PaperlessBilling === "Yes" ? "Switch to paper bills" : "Switch to paperless", { PaperlessBilling: p.PaperlessBilling === "Yes" ? "No" : "Yes" });
    if (p.tenure < 60) add("Same plan, one more year in", { tenure: Math.min(72, p.tenure + 12) });
    return out;
  }

  function renderLevers(p, base) {
    const list = candidates(p).map((c) => ({ ...c, d: score(c.next) - base })).filter((c) => Math.abs(c.d) >= 0.004);
    const down = list.filter((c) => c.d < 0).sort((a, b) => a.d - b.d).slice(0, 4);
    const up = list.filter((c) => c.d > 0).sort((a, b) => b.d - a.d).slice(0, 2);
    const ol = $("levers"); ol.innerHTML = "";
    if (!down.length && !up.length) { ol.innerHTML = '<li class="fine">No single change moves this customer by more than 0.004.</li>'; return; }
    [...down, ...up].forEach((c) => {
      const li = document.createElement("li"), b = document.createElement("button");
      b.type = "button";
      b.innerHTML = `<span>${c.label}</span><span class="delta ${c.d < 0 ? "down" : "up"}">${c.d < 0 ? "−" : "+"}${Math.abs(c.d).toFixed(3)}</span>`;
      b.setAttribute("aria-label", `${c.label}: ${c.d < 0 ? "lowers" : "raises"} VCPI by ${Math.abs(c.d).toFixed(3)}. Apply.`);
      b.addEventListener("click", () => { write(c.next); update(); });
      li.appendChild(b); ol.appendChild(li);
    });
  }

  // ---------- main update
  function update() {
    const p = read();
    syncDisabled(p);
    const v = score(p), r = pct(v), [word, cls] = level(r), h = model.meta.interval90;
    $("score").textContent = fmt(v);
    $("score").className = "score-num " + cls;
    $("band").textContent = word;
    $("band").className = "band " + cls;
    $("range").textContent = `90% of similar customers fall between ${fmt(v - h)} and ${fmt(v + h)}`;
    $("rank").textContent = r <= 0 ? "Lower than every customer in the base. Each dot is 1% of the 7,043 customers."
      : `Higher than ${r}% of customers. Each dot is 1% of the 7,043 customers.`;
    document.getElementById("marker").style.transform = `translate(${xOf(v)}px, 0)`;
    dots.forEach((d, i) => d.setAttribute("opacity", i === Math.min(99, r) ? 1 : 0.35));
    renderLevers(p, v);
  }

  form.addEventListener("input", update);
  form.addEventListener("change", update);
  document.querySelectorAll("[data-preset]").forEach((b) => b.addEventListener("click", () => {
    const base = { SeniorCitizen: 0, Partner: "No", Dependents: "No", MultipleLines: "No", PaperlessBilling: "No" };
    ADDONS.forEach((k) => (base[k] = "No"));
    write(Object.assign(base, PRESETS[b.dataset.preset])); update();
  }));

  // ---------- method section
  const m = metrics, pctf = (x) => Math.round(x * 100) + "%";
  $("effCost").textContent = pctf(m.vcpi_validity.effective_variance_share.cost);
  $("effContract").textContent = pctf(m.vcpi_validity.effective_variance_share.contract);
  $("effSent").textContent = pctf(m.vcpi_validity.effective_variance_share.sentiment);
  const stats = [
    ["Test R²", m.holdout_test.r2.toFixed(3), "1,409 held-out customers"],
    ["5-fold CV R²", m.full_5fold_r2.test.toFixed(3), "± " + m.full_5fold_r2.test_std.toFixed(3)],
    ["Mean abs. error", m.holdout_test.mae.toFixed(3), "on a 0–1 scale"],
    ["Linear baseline R²", m.baselines.linear_regression.r2.toFixed(3), "same features"],
    ["VCPI vs churn AUC", m.vcpi_validity.auc_vs_churn.toFixed(2), m.vcpi_validity.auc_without_text.toFixed(2) + " without text"],
    ["Shuffled-label R²", m.shuffled_target_cv_r2.toFixed(3), "should be ≈ 0"],
  ];
  $("stats").innerHTML = stats.map(([k, v, s]) => `<div><dt>${k}</dt><dd>${v}<small>${s}</small></dd></div>`).join("");

  (function drawCurve() {
    const c = $("curve"), lc = m.learning_curve, W = 320, H = 170, L = 38, R = 12, T = 10, B = 30;
    const xs = lc.sizes, xmin = xs[0], xmax = xs[xs.length - 1], ymin = 0.75, ymax = 0.9;
    const X = (x) => L + ((x - xmin) / (xmax - xmin)) * (W - L - R), Y = (y) => T + (1 - (y - ymin) / (ymax - ymin)) * (H - T - B);
    const mk = (tag, a) => el(tag, a, c);
    [0.75, 0.8, 0.85, 0.9].forEach((t) => { mk("line", { x1: L, x2: W - R, y1: Y(t), y2: Y(t), stroke: "#dfe4df" });
      mk("text", { x: L - 6, y: Y(t) + 4, "font-size": 11, "text-anchor": "end", fill: "#4a5663" }).textContent = t.toFixed(2); });
    [[lc.train, "#17212b", "Training"], [lc.val, "#2f4bd8", "Validation"]].forEach(([ys, col, name], j) => {
      mk("polyline", { points: ys.map((y, i) => X(xs[i]) + "," + Y(Math.max(ymin, y))).join(" "), fill: "none", stroke: col, "stroke-width": 2.2 });
      ys.forEach((y, i) => mk("circle", { cx: X(xs[i]), cy: Y(Math.max(ymin, y)), r: 2.6, fill: col }));
      mk("text", { x: W - R, y: Y(ys[ys.length - 1]) + (j ? 16 : -8), "font-size": 12, "text-anchor": "end", fill: col, "font-weight": 600 }).textContent = name;
    });
    mk("text", { x: (L + W - R) / 2, y: H - 6, "font-size": 11, "text-anchor": "middle", fill: "#4a5663" }).textContent = "customers used for training";
    [xmin, xmax].forEach((x) => mk("text", { x: X(x), y: H - 18, "font-size": 11, "text-anchor": x === xmin ? "start" : "end", fill: "#4a5663" }).textContent = x.toLocaleString());
    const gap = m.holdout_train.r2 - m.holdout_test.r2;
    $("curveNote").textContent = `No. Training and validation R² converge as data grows, the final train–test gap is ${gap.toFixed(3)}, and on shuffled labels the model scores ${m.shuffled_target_cv_r2.toFixed(2)}, so it isn't memorising rows.`;
  })();

  write(Object.assign({ SeniorCitizen: 0, Partner: "No", Dependents: "No", MultipleLines: "No" }, PRESETS.streamer, { tenure: 12, MultipleLines: "No", StreamingMovies: "No" }));
  ADDONS.forEach((k) => { if (!["StreamingTV"].includes(k)) form.elements[k].checked = false; });
  update();
})();
