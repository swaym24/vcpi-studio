// Browser-side scorer for the exported GradientBoosting pipeline (model/model.json).
// Mirrors sklearn exactly: median impute -> MinMax scale numerics, one-hot categoricals, sum trees.
(function (root) {
  const SERVICES = ["PhoneService","MultipleLines","OnlineSecurity","OnlineBackup","DeviceProtection","TechSupport","StreamingTV","StreamingMovies"];

  function engineer(p) {
    const yes = (k) => (p[k] === "Yes" ? 1 : 0);
    return Object.assign({}, p, {
      SeniorCitizen: Number(p.SeniorCitizen),
      tenure: Number(p.tenure),
      Tenure_Log: Math.log1p(Number(p.tenure)),
      Active_Services_Count: SERVICES.reduce((s, k) => s + yes(k), 0),
      Streaming_Services_Count: yes("StreamingTV") + yes("StreamingMovies"),
      Protection_Services_Count: yes("OnlineSecurity") + yes("TechSupport") + yes("DeviceProtection"),
    });
  }

  function vectorise(m, p) {
    const x = [];
    m.num.forEach((k, i) => {
      let v = p[k];
      if (v === null || v === undefined || Number.isNaN(v)) v = m.num_median[i];
      x.push(v * m.num_scale[i] + m.num_min[i]);
    });
    m.cat.forEach((k, i) => m.cat_levels[i].forEach((lvl) => x.push(p[k] === lvl ? 1 : 0)));
    return x;
  }

  function predict(m, profile) {
    const x = vectorise(m, engineer(profile));
    let out = m.init;
    for (const t of m.trees) {
      let n = 0;
      while (t.l[n] !== -1) n = x[t.f[n]] <= t.t[n] ? t.l[n] : t.r[n];
      out += m.lr * t.v[n];
    }
    return out;
  }

  function percentile(m, v) {
    const p = m.meta.percentiles; let i = 0;
    while (i < p.length - 1 && p[i + 1] <= v) i++;
    return i;
  }

  const api = { predict, percentile, engineer };
  if (typeof module !== "undefined") module.exports = api; else root.VCPIModel = api;
})(this);
