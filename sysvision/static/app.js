/* SysVision front end. No external libraries: works offline. */
(() => {
  "use strict";

  const HISTORY = 120; // seconds kept in the charts
  const COLORS = {
    cyan: "#2fd6ff", purple: "#b48cff", green: "#35e08f", gold: "#ffc24b",
    blue: "#5b8cff", red: "#ff5a6e", amber: "#ffb020", grid: "rgba(255,255,255,0.06)",
    muted: "#8ea3c8", track: "rgba(255,255,255,0.07)",
  };
  const hist = { cpu: [], mem: [], down: [], up: [], read: [], write: [] };
  let info = null;

  // ---------- helpers ----------
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[c]));

  function bytes(n, digits = 1) {
    if (n == null || isNaN(n)) return "–";
    const u = ["B", "KB", "MB", "GB", "TB", "PB"];
    let i = 0;
    while (Math.abs(n) >= 1024 && i < u.length - 1) { n /= 1024; i++; }
    return `${n.toFixed(i === 0 ? 0 : digits)} ${u[i]}`;
  }
  const rate = (n) => (n == null ? "–" : `${bytes(n)}/s`);
  function bits(n) {
    if (n == null) return "–";
    const b = n * 8;
    if (b >= 1e9) return `${(b / 1e9).toFixed(1)} Gbps`;
    if (b >= 1e6) return `${(b / 1e6).toFixed(1)} Mbps`;
    if (b >= 1e3) return `${(b / 1e3).toFixed(0)} kbps`;
    return `${b.toFixed(0)} bps`;
  }
  function duration(sec) {
    if (sec == null) return "–";
    const d = Math.floor(sec / 86400), h = Math.floor((sec % 86400) / 3600), m = Math.floor((sec % 3600) / 60);
    if (d) return `${d} day${d > 1 ? "s" : ""} ${h} h`;
    if (h) return `${h} h ${m} min`;
    return `${m} min`;
  }
  // green -> amber -> red depending on level
  function levelColor(p, warn = 70, bad = 90) {
    if (p >= bad) return COLORS.red;
    if (p >= warn) return COLORS.amber;
    return COLORS.green;
  }
  function word(p, warn = 70, bad = 90) {
    if (p >= bad) return ["Very busy", "bad"];
    if (p >= warn) return ["Busy", "warn"];
    if (p >= 30) return ["Normal", "ok"];
    return ["Relaxed", "ok"];
  }
  function push(arr, v) { arr.push(v); if (arr.length > HISTORY) arr.shift(); }

  function setupCanvas(canvas) {
    const dpr = window.devicePixelRatio || 1;
    const rect = canvas.getBoundingClientRect();
    const w = Math.max(rect.width, 10), h = Math.max(rect.height, 10);
    if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) {
      canvas.width = Math.round(w * dpr);
      canvas.height = Math.round(h * dpr);
    }
    const ctx = canvas.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);
    return { ctx, w, h };
  }

  // ---------- ring gauge ----------
  function gauge(canvas, value, label, color, caption) {
    const { ctx, w, h } = setupCanvas(canvas);
    const cx = w / 2, cy = h / 2, r = Math.min(w, h) / 2 - 12;
    const start = Math.PI * 0.75, end = Math.PI * 2.25;
    ctx.lineCap = "round";
    ctx.lineWidth = 14;
    ctx.strokeStyle = COLORS.track;
    ctx.beginPath(); ctx.arc(cx, cy, r, start, end); ctx.stroke();
    if (value != null) {
      const v = Math.max(0, Math.min(100, value));
      const grad = ctx.createLinearGradient(0, h, w, 0);
      grad.addColorStop(0, color);
      grad.addColorStop(1, shade(color));
      ctx.strokeStyle = grad;
      ctx.shadowColor = color; ctx.shadowBlur = 14;
      ctx.beginPath(); ctx.arc(cx, cy, r, start, start + (end - start) * (v / 100)); ctx.stroke();
      ctx.shadowBlur = 0;
    }
    ctx.fillStyle = "#e8f0ff";
    ctx.textAlign = "center"; ctx.textBaseline = "middle";
    ctx.font = `700 ${Math.round(r * 0.42)}px "Segoe UI", Ubuntu, sans-serif`;
    ctx.fillText(label, cx, cy - 4);
    ctx.fillStyle = color;
    ctx.font = `600 ${Math.round(r * 0.17)}px "Segoe UI", Ubuntu, sans-serif`;
    ctx.fillText(caption, cx, cy + r * 0.38);
  }
  function shade(hex) { // lighter variant for gradients
    const n = parseInt(hex.slice(1), 16);
    const r = Math.min(255, (n >> 16) + 60), g = Math.min(255, ((n >> 8) & 255) + 60), b = Math.min(255, (n & 255) + 60);
    return `rgb(${r},${g},${b})`;
  }

  // ---------- line chart ----------
  function lineChart(canvas, series, opts = {}) {
    const { ctx, w, h } = setupCanvas(canvas);
    const padL = 54, padR = 10, padT = 10, padB = 22;
    const cw = w - padL - padR, ch = h - padT - padB;
    let max = opts.max;
    if (max == null) {
      max = Math.max(1, ...series.flatMap((s) => s.data));
      max = niceMax(max);
    }
    ctx.font = '11px "Segoe UI", Ubuntu, sans-serif';
    ctx.fillStyle = COLORS.muted; ctx.textAlign = "right"; ctx.textBaseline = "middle";
    ctx.strokeStyle = COLORS.grid; ctx.lineWidth = 1;
    for (let i = 0; i <= 4; i++) {
      const y = padT + ch - (ch * i) / 4;
      ctx.beginPath(); ctx.moveTo(padL, y); ctx.lineTo(w - padR, y); ctx.stroke();
      ctx.fillText(opts.fmt ? opts.fmt((max * i) / 4) : `${Math.round((max * i) / 4)}`, padL - 8, y);
    }
    ctx.textAlign = "center"; ctx.textBaseline = "top";
    ["2 min ago", "1 min ago", "now"].forEach((t, i) => ctx.fillText(t, padL + (cw * i) / 2, h - padB + 6));

    for (const s of series) {
      const d = s.data;
      if (d.length < 2) continue;
      const step = cw / (HISTORY - 1);
      const x0 = padL + cw - (d.length - 1) * step;
      const pts = d.map((v, i) => [x0 + i * step, padT + ch - (Math.min(v, max) / max) * ch]);
      // area
      const grad = ctx.createLinearGradient(0, padT, 0, padT + ch);
      grad.addColorStop(0, s.color + "55");
      grad.addColorStop(1, s.color + "00");
      ctx.beginPath();
      ctx.moveTo(pts[0][0], padT + ch);
      smooth(ctx, pts, true);
      ctx.lineTo(pts[pts.length - 1][0], padT + ch);
      ctx.closePath();
      ctx.fillStyle = grad; ctx.fill();
      // line
      ctx.beginPath();
      ctx.moveTo(pts[0][0], pts[0][1]);
      smooth(ctx, pts, false);
      ctx.strokeStyle = s.color; ctx.lineWidth = 2.2;
      ctx.shadowColor = s.color; ctx.shadowBlur = 8;
      ctx.stroke(); ctx.shadowBlur = 0;
      // last point
      const [lx, ly] = pts[pts.length - 1];
      ctx.beginPath(); ctx.arc(lx, ly, 3.5, 0, Math.PI * 2); ctx.fillStyle = s.color; ctx.fill();
    }
  }
  function smooth(ctx, pts, fromBase) {
    if (fromBase) ctx.lineTo(pts[0][0], pts[0][1]);
    for (let i = 1; i < pts.length; i++) {
      const [x0, y0] = pts[i - 1], [x1, y1] = pts[i];
      const mx = (x0 + x1) / 2;
      ctx.bezierCurveTo(mx, y0, mx, y1, x1, y1);
    }
  }
  function niceMax(v) {
    const p = Math.pow(10, Math.floor(Math.log10(v)));
    const n = v / p;
    const m = n <= 1 ? 1 : n <= 2 ? 2 : n <= 5 ? 5 : 10;
    return m * p;
  }

  // ---------- donut ----------
  function donut(canvas, parts, centerText, centerSub) {
    const { ctx, w, h } = setupCanvas(canvas);
    const cx = w / 2, cy = h / 2, r = Math.min(w, h) / 2 - 14;
    const total = parts.reduce((a, p) => a + p.value, 0) || 1;
    let a = -Math.PI / 2;
    ctx.lineWidth = 18;
    for (const p of parts) {
      const da = (p.value / total) * Math.PI * 2;
      if (da <= 0) continue;
      ctx.beginPath(); ctx.strokeStyle = p.color; ctx.arc(cx, cy, r, a, a + da); ctx.stroke();
      a += da;
    }
    ctx.fillStyle = "#e8f0ff"; ctx.textAlign = "center"; ctx.textBaseline = "middle";
    ctx.font = `700 ${Math.round(r * 0.34)}px "Segoe UI", Ubuntu, sans-serif`;
    ctx.fillText(centerText, cx, cy - 6);
    ctx.fillStyle = COLORS.muted;
    ctx.font = `500 ${Math.round(r * 0.15)}px "Segoe UI", Ubuntu, sans-serif`;
    ctx.fillText(centerSub, cx, cy + r * 0.3);
  }

  function meter(pct, color) {
    return `<div class="meter"><div style="width:${Math.max(0, Math.min(100, pct)).toFixed(1)}%;background:${color}"></div></div>`;
  }

  // ---------- rendering ----------
  function renderInfo() {
    $("subtitle").textContent = `${info.hostname} · ${info.os}`;
    const about = [
      ["Computer name", info.hostname],
      ["Operating system", info.os],
      ["Computer model", info.computer_model],
      ["Processor", info.cpu_model],
      ["Cores", `${info.cpu_physical_cores} physical · ${info.cpu_logical_cores} logical`],
      ["Max speed", info.cpu_max_mhz ? `${(info.cpu_max_mhz / 1000).toFixed(2)} GHz` : "Not reported"],
      ["Memory installed", bytes(info.memory_total)],
      ["Swap / page file", bytes(info.swap_total)],
      ["Graphics", info.gpu_names.length ? info.gpu_names.join(" · ") : "Not reported"],
      ["System version", info.kernel],
      ["Architecture", info.architecture],
      ["Switched on since", new Date(info.boot_time).toLocaleString()],
    ];
    $("about").innerHTML = about.map(([k, v]) => `<div class="k">${esc(k)}</div><div class="v">${esc(v)}</div>`).join("");
    $("core-info").textContent = `${info.cpu_logical_cores} cores`;
  }

  function health(d) {
    const issues = [];
    const mainDisk = pickMainDisk(d.disks);
    const hottest = d.temperatures.length ? Math.max(...d.temperatures.map((t) => t.current)) : null;
    if (d.cpu.total >= 90) issues.push(["bad", "the processor is working at full power"]);
    else if (d.cpu.total >= 75) issues.push(["warn", "the processor is quite busy"]);
    if (d.memory.percent >= 92) issues.push(["bad", "memory is almost full, so apps may slow down"]);
    else if (d.memory.percent >= 80) issues.push(["warn", "memory is getting full"]);
    if (mainDisk && mainDisk.percent >= 95) issues.push(["bad", `the ${mainDisk.mount} drive is almost full`]);
    else if (mainDisk && mainDisk.percent >= 85) issues.push(["warn", `the ${mainDisk.mount} drive is getting full`]);
    if (hottest != null && hottest >= 90) issues.push(["bad", "it is running very hot"]);
    else if (hottest != null && hottest >= 80) issues.push(["warn", "it is running warm"]);
    if (d.battery && !d.battery.plugged && d.battery.percent <= 15) issues.push(["bad", "the battery is low"]);

    const level = issues.some((i) => i[0] === "bad") ? "bad" : issues.length ? "warn" : "ok";
    const icon = $("health-icon");
    icon.className = `health-icon ${level}`;
    icon.textContent = level === "ok" ? "✓" : "!";
    $("health-title").textContent = {
      ok: "Your computer is running smoothly",
      warn: "Your computer is working hard",
      bad: "Your computer needs attention",
    }[level];
    $("health-detail").textContent = level === "ok"
      ? "Processor, memory, storage and temperatures all look good right now."
      : "Right now " + issues.map((i) => i[1]).join(", ") + ".";
    const facts = [
      [duration(d.uptime_seconds), "Switched on"],
      [String(d.processes.total), "Running programs"],
      [d.network.connections != null ? String(d.network.connections) : "–", "Network links"],
    ];
    $("health-facts").innerHTML = facts.map(([v, l]) => `<div class="fact"><div class="v">${esc(v)}</div><div class="l">${esc(l)}</div></div>`).join("");
  }

  function pickMainDisk(disks) {
    if (!disks.length) return null;
    return disks.find((x) => x.mount === "/" || /^C:\\?$/i.test(x.mount)) || disks[0];
  }

  function renderGauges(d) {
    const g = (key) => document.querySelector(`.gauge[data-key="${key}"] canvas`);
    const [cw] = word(d.cpu.total, 70, 90);
    gauge(g("cpu"), d.cpu.total, `${Math.round(d.cpu.total)}%`, levelColor(d.cpu.total), cw);
    $("g-cpu-sub").textContent = d.cpu.mhz ? `${(d.cpu.mhz / 1000).toFixed(2)} GHz now` : `${info.cpu_logical_cores} cores`;

    const [mw] = word(d.memory.percent, 80, 92);
    gauge(g("mem"), d.memory.percent, `${Math.round(d.memory.percent)}%`, levelColor(d.memory.percent, 80, 92), mw);
    $("g-mem-sub").textContent = `${bytes(d.memory.used)} of ${bytes(d.memory.total)}`;

    const md = pickMainDisk(d.disks);
    if (md) {
      const cap = md.percent >= 95 ? "Almost full" : md.percent >= 85 ? "Getting full" : "Plenty of space";
      gauge(g("disk"), md.percent, `${Math.round(md.percent)}%`, levelColor(md.percent, 85, 95), cap);
      $("g-disk-sub").textContent = `${bytes(md.free)} free of ${bytes(md.total)}`;
    } else {
      gauge(g("disk"), null, "–", COLORS.muted, "Not found");
    }

    const temps = d.temperatures;
    const gpuTemps = d.gpus.filter((x) => x.temperature != null).map((x) => x.temperature);
    const all = temps.map((t) => t.current).concat(gpuTemps);
    if (all.length) {
      const hot = Math.max(...all);
      const cap = hot >= 80 ? "Hot" : hot >= 60 ? "Warm" : "Cool";
      gauge(g("temp"), Math.min(100, hot), `${Math.round(hot)}°`, levelColor(hot, 60, 80), cap);
      $("g-temp-title").textContent = "Temperature";
      $("g-temp-sub").textContent = `${all.length} sensor${all.length > 1 ? "s" : ""}`;
    } else if (d.battery) {
      const p = d.battery.percent;
      gauge(g("temp"), p, `${Math.round(p)}%`, p <= 15 ? COLORS.red : p <= 30 ? COLORS.amber : COLORS.green,
        d.battery.plugged ? "Charging" : "On battery");
      $("g-temp-title").textContent = "Battery";
      $("g-temp-hint").textContent = "How much charge is left in the battery.";
      $("g-temp-sub").textContent = d.battery.seconds_left ? `${duration(d.battery.seconds_left)} left` : "";
    } else {
      gauge(g("temp"), null, "–", COLORS.muted, "No sensor");
      $("g-temp-sub").textContent = "This computer does not share temperatures";
    }
  }

  function renderCharts(d) {
    push(hist.cpu, d.cpu.total);
    push(hist.mem, d.memory.percent);
    push(hist.down, d.network.down_bps);
    push(hist.up, d.network.up_bps);
    push(hist.read, d.disk_io.read_bps || 0);
    push(hist.write, d.disk_io.write_bps || 0);

    lineChart($("chart-cpu"), [
      { data: hist.mem, color: COLORS.purple },
      { data: hist.cpu, color: COLORS.cyan },
    ], { max: 100, fmt: (v) => `${Math.round(v)}%` });
    $("cpu-now").textContent = `${Math.round(d.cpu.total)}% now`;

    lineChart($("chart-net"), [
      { data: hist.up, color: COLORS.gold },
      { data: hist.down, color: COLORS.green },
    ], { fmt: (v) => bits(v) });
    $("net-now").textContent = `↓ ${bits(d.network.down_bps)}  ↑ ${bits(d.network.up_bps)}`;

    lineChart($("chart-disk"), [
      { data: hist.write, color: COLORS.red },
      { data: hist.read, color: COLORS.blue },
    ], { fmt: (v) => rate(v) });
    $("disk-now").textContent = d.disk_io.read_bps == null ? "Not reported"
      : `Read ${rate(d.disk_io.read_bps)} · Save ${rate(d.disk_io.write_bps)}`;
  }

  function renderCores(d) {
    const box = $("cores");
    if (box.children.length !== d.cpu.per_core.length) {
      box.innerHTML = d.cpu.per_core.map((_, i) =>
        `<div class="core"><div class="bar"><div class="fill"></div></div><div class="p">0%</div><div class="n">Core ${i + 1}</div></div>`).join("");
    }
    d.cpu.per_core.forEach((p, i) => {
      const el = box.children[i];
      const c = levelColor(p);
      const fill = el.querySelector(".fill");
      fill.style.height = `${Math.max(2, p)}%`;
      fill.style.background = `linear-gradient(180deg, ${shade(c)}, ${c})`;
      fill.style.boxShadow = p > 50 ? `0 0 16px ${c}` : "none";
      el.querySelector(".p").textContent = `${Math.round(p)}%`;
    });
  }

  function renderDisks(d) {
    if (!d.disks.length) { $("disks").innerHTML = '<div class="empty">No drives found.</div>'; return; }
    $("disks").innerHTML = d.disks.map((x) => {
      const c = levelColor(x.percent, 85, 95);
      return `<div class="row">
        <div class="row-top"><b>${esc(x.mount)}</b><span>${bytes(x.used)} used of ${bytes(x.total)}</span></div>
        ${meter(x.percent, c)}
        <div class="note">${bytes(x.free)} free · ${x.percent.toFixed(0)}% full${x.fstype ? " · " + esc(x.fstype) : ""}</div>
      </div>`;
    }).join("");
  }

  function renderMemory(d) {
    const m = d.memory;
    donut($("mem-donut"), [
      { value: m.used, color: COLORS.purple },
      { value: m.available, color: "rgba(255,255,255,0.08)" },
    ], `${Math.round(m.percent)}%`, "in use");
    const rows = [
      [`<span class="sw c2"></span>In use`, bytes(m.used)],
      [`<span class="sw" style="background:rgba(255,255,255,0.25)"></span>Free to use`, bytes(m.available)],
      ["Total installed", bytes(m.total)],
      ["Swap / page file", m.swap_total ? `${bytes(m.swap_used)} of ${bytes(m.swap_total)}` : "Not used"],
    ];
    $("mem-list").innerHTML = rows.map(([k, v]) => `<div class="k">${k}</div><div class="v">${esc(v)}</div>`).join("");
  }

  function renderGpus(d) {
    if (d.gpus.length) {
      $("gpus").innerHTML = d.gpus.map((g) => {
        const memPct = g.memory_total ? (g.memory_used / g.memory_total) * 100 : null;
        return `<div class="gpu"><div class="gpu-name">${esc(g.name)}</div>
          ${g.load != null ? `<div class="row"><div class="row-top"><b>Working</b><span>${g.load.toFixed(0)}%</span></div>${meter(g.load, levelColor(g.load))}</div>` : ""}
          ${memPct != null ? `<div class="row"><div class="row-top"><b>Video memory</b><span>${bytes(g.memory_used)} of ${bytes(g.memory_total)}</span></div>${meter(memPct, COLORS.blue)}</div>` : ""}
          <div class="kv">
            ${g.temperature != null ? `<div class="k">Temperature</div><div class="v">${g.temperature.toFixed(0)} °C</div>` : ""}
            ${g.power_w != null ? `<div class="k">Power</div><div class="v">${g.power_w.toFixed(0)} W</div>` : ""}
            ${g.fan != null ? `<div class="k">Fan</div><div class="v">${g.fan.toFixed(0)}%</div>` : ""}
          </div></div>`;
      }).join("");
    } else if (info.gpu_names.length) {
      $("gpus").innerHTML = info.gpu_names.map((n) => `<div class="row"><div class="row-top"><b>${esc(n)}</b><span class="pill ok">Found</span></div></div>`).join("")
        + '<div class="note">Live graphics readings are shown for NVIDIA cards (with their driver) and AMD cards on Linux.</div>';
    } else {
      $("gpus").innerHTML = '<div class="empty">No separate graphics card was found.<br>The processor is probably drawing the screen, which is normal for most office computers.</div>';
    }
  }

  function renderTemps(d) {
    const list = d.temperatures.slice().sort((a, b) => b.current - a.current).slice(0, 8);
    if (!list.length) {
      $("temps").innerHTML = `<div class="empty">This computer does not share its temperature readings.${info.platform === "windows"
        ? "<br>On Windows this is common. Running the dashboard as administrator can sometimes help." : ""}</div>`;
      return;
    }
    $("temps").innerHTML = list.map((t) => {
      const c = levelColor(t.current, 60, 80);
      const tag = t.current >= 80 ? ["Hot", "bad"] : t.current >= 60 ? ["Warm", "warn"] : ["Cool", "ok"];
      return `<div class="row"><div class="row-top"><b>${esc(friendlySensor(t))}</b>
        <span>${t.current.toFixed(0)} °C <span class="pill ${tag[1]}">${tag[0]}</span></span></div>
        ${meter(t.current, c)}</div>`;
    }).join("") + (d.fans.length ? `<div class="note">Fans: ${d.fans.map((f) => `${esc(f.label)} ${f.rpm} rpm`).join(" · ")}</div>` : "");
  }
  function friendlySensor(t) {
    const chip = (t.chip || "").toLowerCase(), label = t.label || "";
    if (/coretemp|k10temp|zenpower|cpu/.test(chip) || /package|tctl|tdie/i.test(label)) {
      return /core \d/i.test(label) ? `Processor ${label.toLowerCase()}` : "Processor";
    }
    if (/nvme/.test(chip)) return "Fast drive (NVMe)";
    if (/amdgpu|nouveau|radeon/.test(chip)) return "Graphics card";
    if (/acpitz|acpi/.test(chip)) return label.startsWith("System") ? label : "Motherboard";
    if (/iwlwifi|wifi/.test(chip)) return "Wi-Fi card";
    if (/battery|bat/.test(chip)) return "Battery";
    return label || chip;
  }

  function renderIfaces(d) {
    const list = d.network.interfaces.slice(0, 6);
    let html = list.map((i) => {
      const kind = /wl|wi-?fi|wlan|wireless/i.test(i.name) ? "Wi-Fi" : /eth|en[ops]|ethernet/i.test(i.name) ? "Cable" : "Link";
      const state = i.up ? (i.ipv4.length ? ["Connected", "ok"] : ["On, no address", "warn"]) : ["Off", "off"];
      return `<div class="iface"><div class="top-line"><b>${esc(i.name)} <span class="muted small">${kind}</span></b>
        <span class="pill ${state[1]}">${state[0]}</span></div>
        <div class="addr">${i.ipv4.length ? "IP " + esc(i.ipv4.join(", ")) : ""}${i.speed_mbps ? ` · ${i.speed_mbps} Mbps` : ""}${i.mac ? ` · MAC ${esc(i.mac)}` : ""}</div></div>`;
    }).join("");
    html += `<div class="kv" style="margin-top:12px">
      <div class="k">Downloaded since start</div><div class="v">${bytes(d.network.total_recv)}</div>
      <div class="k">Uploaded since start</div><div class="v">${bytes(d.network.total_sent)}</div></div>`;
    $("ifaces").innerHTML = html || '<div class="empty">No network connections.</div>';
  }

  function renderPower(d) {
    const b = d.battery;
    if (!b) {
      $("power").innerHTML = '<div class="empty">No battery found.<br>This computer runs on mains power.</div>';
      return;
    }
    const c = b.percent <= 15 ? COLORS.red : b.percent <= 30 ? COLORS.amber : COLORS.green;
    $("power").innerHTML = `<div class="big-number" style="color:${c}">${b.percent.toFixed(0)}%</div>
      ${meter(b.percent, c)}
      <div class="kv" style="margin-top:12px">
        <div class="k">Power cable</div><div class="v">${b.plugged ? "Plugged in" : "Not plugged in"}</div>
        <div class="k">Time left</div><div class="v">${b.plugged ? "Charging" : (b.seconds_left ? duration(b.seconds_left) : "Calculating…")}</div>
      </div>`;
  }

  function renderProcs(d) {
    const max = Math.max(1, ...d.processes.by_cpu.map((p) => p.cpu));
    $("top-cpu").innerHTML = "<tr><th>App</th><th class='num'>Processor</th><th class='num'>Memory</th></tr>" +
      d.processes.by_cpu.map((p) => `<tr><td class="name">${esc(p.name)}</td>
        <td class="num"><span class="mini"><i style="width:${(p.cpu / max) * 100}%"></i></span>${p.cpu.toFixed(1)}%</td>
        <td class="num">${bytes(p.memory)}</td></tr>`).join("");
    const mmax = Math.max(1, ...d.processes.by_memory.map((p) => p.memory));
    $("top-mem").innerHTML = "<tr><th>App</th><th class='num'>Memory</th><th class='num'>Share</th></tr>" +
      d.processes.by_memory.map((p) => `<tr><td class="name">${esc(p.name)}</td>
        <td class="num"><span class="mini"><i style="width:${(p.memory / mmax) * 100}%;background:${COLORS.purple}"></i></span>${bytes(p.memory)}</td>
        <td class="num">${((p.memory / d.memory.total) * 100).toFixed(1)}%</td></tr>`).join("");
    $("proc-count").textContent = `${d.processes.total} running`;
  }

  // ---------- history (saved readings over time) ----------
  let histHours = 1;
  let histData = null;

  function timeChart(canvas, ts, series, opts = {}) {
    const { ctx, w, h } = setupCanvas(canvas);
    const padL = 54, padR = 10, padT = 10, padB = 22;
    const cw = w - padL - padR, ch = h - padT - padB;
    const vals = series.flatMap((s) => s.data.filter((v) => v != null));
    let max = opts.max != null ? opts.max : niceMax(Math.max(1, ...vals));
    ctx.font = '11px "Segoe UI", Ubuntu, sans-serif';
    ctx.fillStyle = COLORS.muted; ctx.textAlign = "right"; ctx.textBaseline = "middle";
    ctx.strokeStyle = COLORS.grid; ctx.lineWidth = 1;
    for (let i = 0; i <= 4; i++) {
      const y = padT + ch - (ch * i) / 4;
      ctx.beginPath(); ctx.moveTo(padL, y); ctx.lineTo(w - padR, y); ctx.stroke();
      ctx.fillText(opts.fmt ? opts.fmt((max * i) / 4) : `${Math.round((max * i) / 4)}`, padL - 8, y);
    }
    const t1 = Date.now() / 1000, t0 = t1 - histHours * 3600;
    const x = (t) => padL + ((t - t0) / (t1 - t0)) * cw;
    ctx.textAlign = "center"; ctx.textBaseline = "top";
    for (let i = 0; i <= 4; i++) {
      const t = t0 + ((t1 - t0) * i) / 4;
      const d = new Date(t * 1000);
      const label = histHours > 48
        ? d.toLocaleDateString(undefined, { weekday: "short", day: "numeric" })
        : d.toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" });
      ctx.fillText(i === 4 ? "now" : label, x(t), h - padB + 6);
    }
    for (const s of series) {
      ctx.beginPath();
      let started = false, prevT = null;
      const gap = Math.max(300, (histHours * 3600) / 200);
      s.data.forEach((v, i) => {
        if (v == null) { started = false; return; }
        const px = x(ts[i]), py = padT + ch - (Math.min(v, max) / max) * ch;
        if (!started || (prevT && ts[i] - prevT > gap)) ctx.moveTo(px, py); else ctx.lineTo(px, py);
        started = true; prevT = ts[i];
      });
      ctx.strokeStyle = s.color; ctx.lineWidth = 2;
      ctx.shadowColor = s.color; ctx.shadowBlur = 6; ctx.stroke(); ctx.shadowBlur = 0;
    }
  }

  function col(name) {
    const i = histData.columns.indexOf(name);
    return histData.rows.map((r) => r[i]);
  }

  function renderHistory() {
    const box = $("history");
    if (!histData || histData.disabled) { box.hidden = true; return; }
    box.hidden = false;
    const ts = col("ts");
    const enough = ts.length >= 2;
    $("hist-empty").hidden = enough;
    document.querySelector(".hist-charts").style.display = enough ? "" : "none";
    $("hist-facts").style.display = enough ? "" : "none";
    $("hist-range-label").textContent = { 1: "in the last hour", 24: "in the last 24 hours", 168: "in the last 7 days" }[histHours];
    if (!enough) return;
    const cpu = col("cpu"), mem = col("memory"), temp = col("temp"), down = col("down"), up = col("up"), disk = col("disk");
    const ok = (a) => a.filter((v) => v != null);
    const avg = (a) => (ok(a).length ? ok(a).reduce((x, y) => x + y, 0) / ok(a).length : null);
    const peakIdx = cpu.reduce((b, v, i) => (v != null && (b < 0 || v > cpu[b]) ? i : b), -1);
    const seconds = ts.length > 1 ? (ts[ts.length - 1] - ts[0]) / (ts.length - 1) : 60;
    const downloaded = ok(down).reduce((a, b) => a + b, 0) * seconds;
    const hot = ok(temp).length ? Math.max(...ok(temp)) : null;
    const when = (t) => new Date(t * 1000).toLocaleString(undefined, histHours > 24
      ? { weekday: "short", hour: "2-digit", minute: "2-digit" } : { hour: "2-digit", minute: "2-digit" });
    const facts = [
      [avg(cpu) != null ? `${Math.round(avg(cpu))}%` : "–", "Processor on average"],
      [peakIdx >= 0 ? `${Math.round(cpu[peakIdx])}%` : "–", peakIdx >= 0 ? `Busiest moment, at ${when(ts[peakIdx])}` : "Busiest moment"],
      [hot != null ? `${Math.round(hot)} °C` : "No sensor", "Hottest it got"],
      [bytes(downloaded), "Downloaded from the internet"],
    ];
    $("hist-facts").innerHTML = facts.map(([v, l]) => `<div class="hf"><div class="v">${esc(v)}</div><div class="l">${esc(l)}</div></div>`).join("");
    timeChart($("hist-cpu"), ts, [{ data: mem, color: COLORS.purple }, { data: cpu, color: COLORS.cyan }], { max: 100, fmt: (v) => `${Math.round(v)}%` });
    timeChart($("hist-temp"), ts, [{ data: temp, color: COLORS.gold }], { max: 100, fmt: (v) => `${Math.round(v)}°` });
    timeChart($("hist-net"), ts, [{ data: up, color: COLORS.gold }, { data: down, color: COLORS.green }], { fmt: (v) => bits(v) });
    timeChart($("hist-disk"), ts, [{ data: disk, color: COLORS.blue }], { max: 100, fmt: (v) => `${Math.round(v)}%` });
  }

  async function loadHistory() {
    try {
      histData = await (await fetch(`/api/history?hours=${histHours}`, { cache: "no-store" })).json();
    } catch (e) { histData = null; }
    renderHistory();
  }

  function setupHistoryTabs() {
    const htabs = document.querySelectorAll("#history .tab");
    htabs.forEach((b) => b.addEventListener("click", () => {
      htabs.forEach((x) => x.classList.toggle("active", x === b));
      histHours = Number(b.dataset.hours);
      loadHistory();
    }));
  }

  // ---------- open ports ----------
  let portsData = null, portsScope = "network";
  async function loadPorts(fresh) {
    try { portsData = await (await fetch(`/api/ports${fresh ? "?fresh=1" : ""}`, { cache: "no-store" })).json(); } catch (e) { return; }
    if (portsData.job && portsData.job.busy && !portJob) {
      portMessage("Waiting for the administrator password. Look for the system window; it may be behind this one.");
      followPortJob();
    }
    renderPorts();
  }
  let portAsk = null;  // the row that is waiting for a yes, "TCP/8080"
  let portJob = null;  // true while the password window is open
  const portKey = (p) => `${p.protocol}/${p.port}`;
  function portMessage(text, kind) {
    $("ports-msg").hidden = !text;
    $("ports-msg").className = `ports-msg ${kind || ""}`;
    $("ports-msg").textContent = text || "";
  }
  function portAction(p, done) {
    if (p.scope !== "network" || !portsData.can_block || done.has(portKey(p))) return "";
    done.add(portKey(p));  // one button per port, even if several programs share it
    const b = (act, text, cls) => `<button class="btn small-btn ${cls}" data-act="${act}" data-key="${portKey(p)}" ${portJob ? "disabled" : ""}>${text}</button>`;
    if (p.blocked) return b("reopen", "Reopen", "ghost");
    return b("ask", "Block", "ghost");
  }
  function portConfirm(p) {
    const warn = p.warning ? `<b>Careful: the system may need this port.</b> ${esc(p.warning)}<br>` : "";
    return `<tr class="ask"><td colspan="5">${warn}Block port ${p.port} (${p.protocol}) for all other devices? They will no longer reach ${p.program ? `<b>${esc(p.program)}</b>` : "this program"}. This computer can still use it.
      <div class="ask-actions"><button class="btn small-btn danger" data-act="block" data-key="${portKey(p)}">${p.warning ? "Block it anyway" : "Yes, block it"}</button>
      <button class="btn small-btn ghost" data-act="cancel">Cancel</button></div></td></tr>`;
  }
  async function changePort(action, key) {
    const [protocol, port] = key.split("/");
    portAsk = null; portJob = true;
    portMessage("Waiting for the administrator password. Look for the system window; it may be behind this one.");
    renderPorts();
    try {
      const r = await fetch(`/api/ports/${action}`, {
        method: "POST", headers: { "X-SysVision-Token": info.token || "", "Content-Type": "application/json" },
        body: JSON.stringify({ protocol, port: Number(port), confirmed: true }),
      });
      if (r.status === 202) { followPortJob(); return; }
      const text = r.headers.get("Content-Type").includes("json") ? (await r.json()).error : "SysVision restarted. Reload this page and try again.";
      portMessage(text, "bad");
    } catch (e) { portMessage("SysVision did not answer. Try again.", "bad"); }
    portJob = null;
    renderPorts();
  }
  function followPortJob() {
    portJob = true;
    const wait = setInterval(async () => {
      let job;
      try { job = await (await fetch("/api/ports/job", { cache: "no-store" })).json(); } catch (e) { return; }
      if (job.busy) return;
      clearInterval(wait);
      portJob = null;
      // No message means SysVision restarted meanwhile: the list shows the real state.
      portMessage(job.message, job.ok ? "ok" : "bad");
      loadPorts(true);
    }, 1000);
  }
  function setupPortButtons() {
    $("ports-table").addEventListener("click", (e) => {
      const b = e.target.closest("button[data-act]");
      if (!b || portJob) return;
      if (b.dataset.act === "ask") { portAsk = b.dataset.key; portMessage(""); renderPorts(); }
      else if (b.dataset.act === "cancel") { portAsk = null; renderPorts(); }
      else changePort(b.dataset.act, b.dataset.key);
    });
  }
  function renderPorts() {
    const d = portsData;
    if (!d) return;
    const all = d.ports || [];
    const unknownNet = all.filter((p) => p.scope === "network" && !p.known && !p.blocked).length;
    $("ports-summary").textContent = `${d.network + d.local} open${d.blocked ? ` · ${d.blocked} blocked` : ""}`;
    $("ports-facts").innerHTML = `
      <div class="hf"><div class="v ${d.network ? "bad" : "ok"}">${d.network}</div><div class="l">open to the network</div></div>
      <div class="hf"><div class="v ok">${d.local}</div><div class="l">for this computer only (safe)</div></div>
      <div class="hf"><div class="v ${unknownNet ? "warn" : "ok"}">${unknownNet}</div><div class="l">open to the network by a program SysVision cannot name</div></div>`;
    const shut = (p) => p.blocked && d.blocks_active;
    const list = all.filter((p) => portsScope === "all" || (portsScope === "blocked" ? p.blocked : p.scope === portsScope && !shut(p)));
    const done = new Set();
    let asked = false;
    const empty = $("ports-empty");
    if (d.error) {
      $("ports-table").innerHTML = "";
      empty.hidden = false; empty.textContent = d.error;
    } else if (!list.length) {
      $("ports-table").innerHTML = "";
      empty.hidden = false;
      empty.textContent = portsScope === "network"
        ? "Good news: no program is waiting for connections from other devices."
        : portsScope === "blocked" ? "You have not blocked any port." : "Nothing to show here.";
    } else {
      empty.hidden = true;
      $("ports-table").innerHTML = "<tr><th>Port</th><th>Program</th><th>What it is</th><th class='hide-sm'>Who can connect</th><th></th></tr>" +
        list.map((p) => {
          const net = p.scope === "network";
          const prog = p.program ? esc(p.program) : p.idle ? "<span class='muted'>No program uses it now</span>" : "<span class='muted'>Unknown</span>";
          const sub = p.idle ? "" : p.program
            ? (p.path ? `<div class="sub">${esc(p.path)}</div>` : "")
            : `<div class="sub">${d.platform === "windows" ? "A Windows system program (its name needs administrator rights)" : "A system program (its name needs administrator rights)"}</div>`;
          const who = p.blocked
            ? (d.blocks_active ? `<span class="pill ok">Blocked</span><div class="sub">only this computer</div>`
              : `<span class="pill warn">Block is not working</span>`)
            : net
            ? `<span class="pill bad">Network</span><div class="sub">${esc(p.addresses.join(", "))}</div>`
            : `<span class="pill ok">This computer</span>`;
          const act = portAction(p, done);
          const ask = !asked && portAsk === portKey(p) && net && !p.blocked && !portJob;
          if (ask) asked = true;
          return `<tr class="${shut(p) ? "off" : net ? "net" : "loc"}">
            <td class="port">${p.port}<div class="sub">${p.protocol}</div></td>
            <td>${prog}${sub}</td>
            <td class="what">${esc(p.description || "–")}</td>
            <td class="hide-sm">${who}</td>
            <td class="act">${act}</td></tr>${ask ? portConfirm(p) : ""}`;
        }).join("");
    }
    const notes = [];
    if (d.blocked && !d.blocks_active) notes.push(d.platform === "windows"
      ? "Windows Firewall is turned off, so your blocks do nothing. Turn it on to use them again."
      : "Your blocks are saved but not active now, probably because another firewall program removed them. Restart the computer to bring them back.");
    if (d.unknown_programs) notes.push("Some programs belong to the system, so their names stay hidden unless SysVision runs with administrator rights.");
    if (d.network) notes.push("Open to the network does not mean open to the whole internet: your router and firewall usually block that. If you do not know a program here, look it up or ask someone you trust before changing anything.");
    $("ports-note").textContent = notes.join(" ");
  }
  function setupPortTabs() {
    const ptabs = document.querySelectorAll("#ports .tab");
    ptabs.forEach((b) => b.addEventListener("click", () => {
      ptabs.forEach((x) => x.classList.toggle("active", x === b));
      portsScope = b.dataset.scope;
      renderPorts();
    }));
  }

  // ---------- addresses, disk health, programs on the internet ----------
  async function getJson(url) { return (await fetch(url, { cache: "no-store" })).json(); }
  async function loadIps() {
    let d;
    try { d = await getJson("/api/ip"); } catch (e) { return; }
    const pub = !d.public_enabled ? "Turned off in config.json" : d.public || (d.local ? "Could not be checked now" : "Not connected");
    $("ips").innerHTML = `<div class="k">Your address at home or work (local IP)</div><div class="v" id="ip-local">${esc(d.local || "Not connected")}</div>
      <div class="k">Your address on the internet (public IP)</div><div class="v" id="ip-public">${esc(pub)}</div>`;
    $("ips-note").hidden = !d.public;
    $("ips-note").textContent = "Websites see the public address. Share it only with people you trust. All devices on the same internet connection usually have the same one.";
  }
  async function loadDiskHealth() {
    let d;
    try { d = await getJson("/api/disk-health"); } catch (e) { return; }
    const cls = { ok: "ok", warn: "warn", bad: "bad", unknown: "off" };
    $("disk-health").innerHTML = d.disks.map((x) => {
      const more = [bytes(x.size), x.device, x.temp_c != null ? `${x.temp_c} °C` : "",
        x.hours ? (x.hours >= 8760 ? `on for ${(x.hours / 8760).toFixed(1)} years in total` : `on for ${Math.max(1, Math.round(x.hours / 24))} days in total`) : ""].filter(Boolean);
      return `<div class="health-row"><div class="top-line"><b>${esc(x.name)}</b><span class="pill ${cls[x.level]}">${esc(x.title)}</span></div>
        <p>${esc(x.text)}</p><p class="muted small">${esc(more.join(" · "))}</p></div>`;
    }).join("") + (d.disks.some((x) => x.level === "ok") ? '<div class="note">A disk can still fail without warning, so always keep a backup.</div>' : "")
      || '<div class="empty">Disk health cannot be read on this computer without administrator rights.</div>';
  }
  async function loadTraffic() {
    if (stopped || document.hidden) return;
    let d;
    try { d = await getJson("/api/traffic"); } catch (e) { return; }
    const list = d.programs.slice(0, 10);
    $("traffic-count").textContent = d.programs.length === 1 ? "1 program" : `${d.programs.length} programs`;
    $("traffic-empty").hidden = list.length > 0;
    $("traffic-empty").textContent = d.error || "No program is connected to the internet right now.";
    const speed = (n) => (n >= 100 ? rate(n) : "–");
    const row = (name, sub, down, up, count) => `<tr><td>${name}${sub ? `<div class="muted small">${sub}</div>` : ""}</td>
      ${d.amounts ? `<td class="num">${speed(down)}</td><td class="num">${speed(up)}</td>` : ""}<td class="num">${count}</td></tr>`;
    const rest = d.rest && d.rest.down_bps + d.rest.up_bps > 2048 ? d.rest : null;
    $("traffic-table").innerHTML = !list.length && !rest ? "" :
      `<tr><th>Program</th>${d.amounts ? "<th class='num'>Download</th><th class='num'>Upload</th>" : ""}<th class="num">Connections</th></tr>` +
      list.map((p) => row(esc(p.program), p.udp && d.amounts ? "Also uses a connection whose amount cannot be measured" : "", p.down_bps, p.up_bps, p.connections)).join("") +
      (rest ? row("<span class='muted'>Everything else</span>", "Many videos and calls, containers, your local network", rest.down_bps, rest.up_bps, "") : "");
    $("traffic-note").textContent = d.amounts
      ? "Many videos and calls use connections that the system does not count per program. Their amount is in Everything else."
      : "How much each program downloads cannot be read without administrator rights, so this list only shows who is connected.";
  }

  // ---------- alerts ----------
  async function loadAlerts() {
    let a;
    try { a = await (await fetch("/api/alerts", { cache: "no-store" })).json(); } catch (e) { return; }
    const st = $("tg-state");
    if (!a.enabled) { st.className = "pill off"; st.textContent = "Alerts off"; }
    else if (a.telegram_ready) { st.className = "pill ok"; st.textContent = "Telegram on"; }
    else { st.className = "pill off"; st.textContent = "Telegram not set up"; }
    const r = a.rules;
    const rules = [
      ["Processor or graphics too hot", `over ${r.cpu_temp_c} °C`],
      ["A drive is almost full", `over ${r.disk_percent}%`],
      ["Memory is almost full", `over ${r.memory_percent}%`],
      ["Processor stuck at full power", `over ${r.cpu_percent}% for ${r.cpu_minutes} min`],
      ["Battery is low", `under ${r.battery_percent}%`],
      ["Same alert again after", `${r.repeat_minutes} min`],
    ];
    $("alert-rules").innerHTML = rules.map(([k, v]) => `<div class="k">${esc(k)}</div><div class="v">${esc(v)}</div>`).join("");
    $("alert-list").innerHTML = a.recent.length
      ? a.recent.slice(0, 6).map((x) => `<div class="alert-item"><span class="when">${esc(new Date(x.ts * 1000).toLocaleString(undefined, { weekday: "short", hour: "2-digit", minute: "2-digit" }))}</span><span>${esc(x.message)}${x.sent ? "" : ' <span class="muted small">(shown here only)</span>'}</span></div>`).join("")
      : '<div class="empty">No alerts. Everything has stayed within the limits.</div>';
    $("tg-help").textContent = a.telegram_ready
      ? "Messages go to your Telegram. You can change the limits in config.json."
      : "To get these alerts on your phone, set up Telegram: copy config.example.json to config.json and add your bot token and chat id. The README explains each step.";
  }

  // ---------- updates ----------
  let updBusy = false;
  function showUpdate(u) {
    const box = $("update");
    const footer = $("footer-upd");
    if (!u.enabled) { footer.textContent = "Update check off"; box.hidden = true; return; }
    if (u.updating) { followUpdate(); return; }
    if (updBusy) return;
    if (u.available) {
      box.hidden = false;
      $("upd-title").textContent = `A new version of SysVision is ready: ${u.latest}`;
      $("upd-detail").textContent = `You have ${u.current}. Updating takes about a minute, keeps your settings and history, and restarts SysVision.`;
      $("upd-notes").href = u.url;
      footer.textContent = `Version ${u.current}, update ${u.latest} available`;
    } else {
      box.hidden = true;
      footer.innerHTML = `Version ${esc(u.current)}${u.latest ? ", up to date" : ""} <button id="upd-check">Check for updates</button>`;
      $("upd-check").onclick = () => postUpdate("/api/update/check").then((r) => r.json()).then((x) => {
        showUpdate(x);
        if (!x.available && x.error) footer.insertAdjacentText("beforeend", ` · ${x.error}`);
      });
    }
    if (u.error && u.available === false && !u.latest) footer.title = u.error;
  }
  function postUpdate(url) {
    return fetch(url, { method: "POST", headers: { "X-SysVision-Token": info.token || "" } });
  }
  async function loadUpdate() {
    try { showUpdate(await (await fetch("/api/update", { cache: "no-store" })).json()); } catch (e) { /* offline */ }
  }
  function updateFailed(text) {
    updBusy = false;
    $("upd-btn").disabled = false; $("upd-btn").textContent = "Try again";
    $("upd-detail").textContent = text;
  }
  // Follow a running update until the new version answers, then reload the page.
  function followUpdate() {
    if (updBusy) return;
    updBusy = true;
    const oldVersion = info.version;
    const started = Date.now();
    $("update").hidden = false;
    $("upd-btn").disabled = true; $("upd-btn").textContent = "Updating…";
    $("upd-detail").textContent = "Downloading the new version. This page reloads by itself when it is ready.";
    const wait = setInterval(async () => {
      try {
        const now = await (await fetch("/api/info", { cache: "no-store" })).json();
        if (now.version && now.version !== oldVersion) { clearInterval(wait); location.reload(); return; }
        const u = await (await fetch("/api/update", { cache: "no-store" })).json();
        if (!u.updating && u.error) { clearInterval(wait); updateFailed(u.error); return; }
      } catch (e) { /* restarting */ }
      if (Date.now() - started > 900000) {
        clearInterval(wait);
        updateFailed("The update did not finish. Press Try again.");
      }
    }, 2000);
  }
  function setupUpdateButton() {
    $("upd-btn").onclick = async () => {
      if (updBusy) return;
      $("upd-btn").disabled = true;
      try {
        // SysVision may have restarted since this page opened: get its current key and version.
        const now = await (await fetch("/api/info", { cache: "no-store" })).json();
        if (now.version !== info.version) { location.reload(); return; }
        info.token = now.token;
        const r = await postUpdate("/api/update/apply");
        if (r.status === 409) {
          const u = await (await fetch("/api/update", { cache: "no-store" })).json();
          $("upd-btn").disabled = false;
          if (u.error) updateFailed(u.error); else showUpdate(u);
          return;
        }
        if (!r.ok) { updateFailed(`SysVision could not start the update (${r.status}).`); return; }
      } catch (e) { updateFailed("SysVision did not answer. Press Try again."); return; }
      followUpdate();
    };
  }

  // ---------- quit ----------
  let stopped = false;
  function setupQuit() {
    $("quit-btn").onclick = () => { $("quit-confirm").hidden = false; $("quit-confirm").scrollIntoView({ behavior: "smooth" }); };
    $("quit-no").onclick = () => { $("quit-confirm").hidden = true; };
    $("quit-yes").onclick = async () => {
      stopped = true;
      try { await postUpdate("/api/quit"); } catch (e) { /* already stopping */ }
      $("stopped").hidden = false;
      $("stopped-detail").textContent = "You can close this tab now. To open it again, use the SysVision icon in your menu, or restart the computer if automatic start is on.";
      document.querySelector(".live").style.opacity = 0.3;
    };
  }

  let last = null;
  function render(d) {
    last = d;
    health(d);
    renderGauges(d);
    renderCharts(d);
    renderCores(d);
    renderDisks(d);
    renderMemory(d);
    renderGpus(d);
    renderTemps(d);
    renderIfaces(d);
    renderPower(d);
    renderProcs(d);
  }

  async function tick() {
    if (stopped) return;
    try {
      const r = await fetch("/api/live", { cache: "no-store" });
      render(await r.json());
      document.querySelector(".live").style.opacity = 1;
    } catch (e) {
      document.querySelector(".live").style.opacity = 0.3;
    }
  }

  function clock() { $("clock").textContent = new Date().toLocaleString(); }

  async function start() {
    clock(); setInterval(clock, 1000);
    try {
      info = await (await fetch("/api/info")).json();
    } catch (e) {
      $("subtitle").textContent = "Cannot reach the dashboard program. Is it still running?";
      return;
    }
    renderInfo();
    $("footer-ver").textContent = `Python ${info.python}`;
    setTimeout(loadUpdate, 8000);
    await tick();
    setInterval(tick, 1000);
    setupHistoryTabs();
    setupPortTabs();
    setupPortButtons();
    setupUpdateButton();
    setupQuit();
    loadUpdate(); setInterval(loadUpdate, 30 * 60000);
    loadHistory(); setInterval(loadHistory, 60000);
    loadAlerts(); setInterval(loadAlerts, 15000);
    loadPorts(); setInterval(() => loadPorts(), 30000);
    loadIps(); setInterval(loadIps, 5 * 60000);
    loadDiskHealth(); setInterval(loadDiskHealth, 10 * 60000);
    loadTraffic(); setInterval(loadTraffic, 3000);
    window.addEventListener("resize", () => { if (last) { renderGauges(last); renderCharts(last); } renderHistory(); });
  }
  start();
})();
