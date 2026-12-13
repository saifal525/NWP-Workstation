async function startAtlas() {
  const products = await api("products"),
    tip = el("tip"),
    map = el("map"),
    matrix = el("matrix");
  el("slab").insertBefore(el("timeline"), el("matrix"));
  const groups = {
    Surface: {
      basic: "Basic Plan",
      fog: "Fog Plan",
      trail: "Rain & Thunder",
      pw: "Precipitable water",
    },
    "Upper air": {
      four: "Four-Level Plan",
      upper850: "850 hPa",
      front850: "Frontogenesis",
      front925: "925 hPa front",
    },
    Convection: {
      reflectivity: "Reflectivity",
      tracks: "Storm Tracks",
      cape: "CAPE Index",
      cin: "CIN",
      combined: "CAPE + radar",
    },
    Aviation: {
      shear01: "0–1 km shear",
      shear015: "0–1.5 km shear",
      shear06: "0–6 km shear",
      freezing: "Freezing level",
      lowest: "Lowest crossing",
      visibility: "Visibility",
      edr: "Peak EDR",
    },
    "Thermal Plan": {
      temperature: "Temperature",
      dewpoint: "Dew point",
      humidity: "Humidity",
    },
  };
  const levels = [500, 250, 850, 700];
  const enabled = (k) =>
    Object.hasOwn(products, k) && !products[k].missing.length;
  products.four = {
    title: "Four-Level Plan",
    missing: levels.every((h) => enabled("upper" + h))
      ? []
      : ["upper-air fields"],
  };
  product.replaceChildren();
  const seen = new Set();
  function add(group, k, title) {
    if (seen.has(k)) return;
    seen.add(k);
    const op = new Option(title, k);
    op.disabled = !enabled(k);
    op.title = products[k].missing.join(", ");
    group.append(op);
  }
  for (const [name, items] of Object.entries(groups)) {
    const h = document.createElement("h2");
    h.textContent = name;
    el("rail").append(h);
    const group = document.createElement("optgroup");
    group.label = name;
    product.append(group);
    for (const [k, label] of Object.entries(items)) {
      const btn = document.createElement("button");
      btn.textContent = label;
      btn.dataset.key = k;
      btn.disabled = !enabled(k);
      btn.title = btn.disabled
        ? "Requires " + products[k].missing.join(", ")
        : products[k].title;
      btn.onclick = () => select(k);
      el("rail").append(btn);
      add(group, k, products[k].title);
    }
  }
  const other = document.createElement("optgroup");
  other.label = "Other fields";
  product.append(other);
  for (const [k, p] of Object.entries(products)) add(other, k, p.title);
  slider.max = cap.times.length - 1;
  el("banner").textContent = cap.synthetic
    ? "Synthetic example"
    : "Local NetCDF";
  el("doctor").textContent = fmt(cap.system);
  let pin = null,
    hoverId = 0,
    timer,
    play = false,
    zoom = 1,
    tx = 0,
    ty = 0,
    drag = null,
    revision = 0;
  const params = (data) => new URLSearchParams(data);
  const coords = () => ({ lat: +el("lat").value, lon: +el("lon").value });
  const marker = el("pin");
  function place() {
    if (!pin || !map.grid || pin.x === undefined) {
      marker.hidden = true;
      return;
    }
    const [left, top, w, h, nx, ny] = map.grid.rect;
    marker.hidden = false;
    marker.style.left =
      tx + zoom * map.clientWidth * (left + (w * (pin.x + 0.5)) / nx) + "px";
    marker.style.top =
      ty +
      zoom * map.clientHeight * (top + h * (1 - (pin.y + 0.5) / ny)) +
      "px";
  }
  window.addEventListener("resize", place);
  function refreshPlaces() {
    el("places").replaceChildren(new Option("Saved points", ""));
    for (const entry of JSON.parse(localStorage.getItem("nwp-saved") || "[]"))
      el("places").add(new Option(entry, entry));
  }
  refreshPlaces();
  el("favorite").onclick = () => {
    const loc = coords(),
      name = [loc.lat, loc.lon].join(", ");
    const items = JSON.parse(localStorage.getItem("nwp-saved") || "[]");
    localStorage.setItem(
      "nwp-saved",
      JSON.stringify([...new Set([name, ...items])].slice(0, 30)),
    );
    refreshPlaces();
  };
  el("places").onchange = () => {
    if (el("places").value) {
      [el("lat").value, el("lon").value] = el("places").value.split(", ");
      el("sample").click();
    }
  };
  const pointText = (r) =>
    [
      r.lat.toFixed(3) + "°, " + r.lon.toFixed(3) + "°",
      r.utc.replace("_", " ") + " UTC",
      ...Object.entries(r.values).map(
        ([k, v]) => k + "   " + (v == null ? "—" : v.toFixed(2)),
      ),
      r.method,
    ].join("\n");
  function transform() {
    map.style.transform =
      "translate(" + tx + "px," + ty + "px) scale(" + zoom + ")";
    place();
  }
  el("reset").onclick = () => {
    zoom = 1;
    tx = ty = 0;
    transform();
  };
  function hide() {
    tip.hidden = true;
    clearTimeout(timer);
    hoverId++;
  }
  map.onwheel = (e) => {
    e.preventDefault();
    hide();
    const rect = map.getBoundingClientRect(),
      next = Math.max(1, Math.min(6, zoom * (e.deltaY < 0 ? 1.22 : 1 / 1.22)));
    tx -= (e.clientX - rect.left) * (next / zoom - 1);
    ty -= (e.clientY - rect.top) * (next / zoom - 1);
    zoom = next;
    if (zoom === 1) tx = ty = 0;
    transform();
  };
  async function inspect(img, e, save) {
    const info = img.grid;
    if (!info) return;
    const [left, top, w, h, nx, ny] = info.rect,
      r = img.getBoundingClientRect();
    const fx = ((e.clientX - r.left) / r.width - left) / w,
      fy = ((e.clientY - r.top) / r.height - top) / h;
    if (fx < 0 || fy < 0 || fx >= 1 || fy >= 1) {
      hide();
      return;
    }
    const id = ++hoverId;
    const row = await api(
      "probe?" +
        params({
          product: info.k,
          index: info.n,
          x: Math.floor(fx * nx),
          y: ny - 1 - Math.floor(fy * ny),
        }),
    );
    if (img.grid !== info) return;
    if (save) {
      pin = { lat: row.lat, lon: row.lon, x: row.x, y: row.y };
      place();
      el("lat").value = row.lat.toFixed(5);
      el("lon").value = row.lon.toFixed(5);
      el("note").textContent = "Pinned grid cell";
      el("plot").hidden = true;
      el("readout").textContent = pointText(row);
      return;
    }
    if (id !== hoverId) return;
    tip.textContent = pointText(row);
    tip.hidden = false;
    tip.style.left =
      Math.max(
        3,
        e.clientX + tip.offsetWidth + 20 > innerWidth
          ? e.clientX - tip.offsetWidth - 14
          : e.clientX + 14,
      ) + "px";
    tip.style.top =
      Math.max(
        3,
        Math.min(e.clientY + 12, innerHeight - tip.offsetHeight - 6),
      ) + "px";
  }
  function link(img) {
    img.draggable = false;
    img.onpointerdown = (e) => {
      drag = { sx: e.clientX, sy: e.clientY, x: tx, y: ty };
      img.setPointerCapture(e.pointerId);
    };
    img.onpointermove = (e) => {
      if (drag) {
        if (img === map && zoom > 1) {
          tx = Math.min(
            0,
            Math.max(
              img.clientWidth * (1 - zoom),
              drag.x + e.clientX - drag.sx,
            ),
          );
          ty = Math.min(
            0,
            Math.max(
              img.clientHeight * (1 - zoom),
              drag.y + e.clientY - drag.sy,
            ),
          );
          transform();
        }
        hide();
        return;
      }
      clearTimeout(timer);
      timer = setTimeout(() => inspect(img, e, false), 65);
    };
    img.onpointerup = (e) => {
      if (drag && Math.hypot(e.clientX - drag.sx, e.clientY - drag.sy) < 6)
        inspect(img, e, true);
      drag = null;
    };
    img.onpointercancel = () => (drag = null);
    img.onpointerleave = hide;
    img.ondblclick = async (e) => {
      await inspect(img, e, true);
      if (cap.charts.includes("tephigram")) chart("tephigram");
    };
  }
  link(map);
  async function draw(img, k, n) {
    const ticket = (img.ticket = (img.ticket || 0) + 1);
    img.grid = null;
    img.style.visibility = "hidden";
    const url =
      "/plan.png?" +
      params({
        index: n,
        product: k,
        wind: el("windLayer").checked,
        contours: el("contours").checked,
      });
    const response = await fetch(scoped(url));
    if (!response.ok) {
      if (ticket !== img.ticket) return;
      el("banner").textContent = "Unavailable";
      el("save").hidden = true;
      el("slab").classList.remove("busy");
      play = false;
      el("play").textContent = "▶ Play";
      throw Error((await response.json()).detail);
    }
    const data = await response.blob();
    if (img.ticket !== ticket) return;
    const old = img.objectURL || "";
    img.objectURL = img.src = URL.createObjectURL(data);
    if (old.startsWith("blob:")) URL.revokeObjectURL(old);
    try {
      await img.decode();
    } catch (e) {
      if (ticket !== img.ticket) return;
      throw e;
    }
    if (img.ticket !== ticket) return;
    img.style.visibility = "visible";
    img.grid = { rect: JSON.parse(response.headers.get("X-Grid")), k, n };
    if (img === map) el("save").href = url;
    else img.parentElement.querySelector("a").href = url;
  }
  const panels = levels.map((h) => {
    const box = document.createElement("div");
    box.className = "cell";
    box.innerHTML =
      "<button>" +
      h +
      ' hPa ↗</button> <small></small> <a download="upper.png">PNG</a><img alt="Upper air"><input type="range" min="0" max="' +
      slider.max +
      '">';
    matrix.append(box);
    const img = box.querySelector("img"),
      input = box.querySelector("input");
    link(img);
    const update = () => {
      box.querySelector("small").textContent =
        cap.times[input.value].slice(11, 16) + " UTC";
      return draw(img, "upper" + h, input.value);
    };
    input.oninput = update;
    box.querySelector("button").onclick = () => {
      const big = matrix.classList.toggle("big");
      for (const child of matrix.children) child.hidden = big && child !== box;
    };
    return { box, input, update };
  });
  async function show() {
    const rev = ++revision,
      k = product.value,
      n = +slider.value,
      four = k === "four";
    hide();
    el("error").textContent = "";
    el("stamp").textContent = cap.times[n].replace("_", " ") + " UTC";
    el("heading").textContent = products[k].title;
    for (const btn of el("rail").querySelectorAll("button"))
      btn.classList.toggle("active", btn.dataset.key === k);
    matrix.hidden = !four;
    el("viewport").hidden = four;
    el("save").hidden = four;
    el("banner").textContent = "Rendering…";
    el("slab").classList.add("busy");
    el("readout").textContent = "";
    if (four)
      await Promise.all(
        panels
          .filter((p) => !p.box.hidden)
          .map((p) => {
            p.input.value = n;
            return p.update();
          }),
      );
    else await draw(map, k, n);
    if (rev !== revision) return;
    el("slab").classList.remove("busy");
    place();
    el("banner").textContent = cap.synthetic
      ? "Synthetic example"
      : "Local NetCDF";
    if (pin && !four) {
      const r = await api(
        "probe?" + params({ product: k, index: n, lat: pin.lat, lon: pin.lon }),
      );
      if (rev === revision) el("readout").textContent = pointText(r);
    }
  }
  function select(k) {
    product.value = k;
    el("plot").hidden = true;
    return show();
  }
  product.onchange =
    slider.oninput =
    el("windLayer").onchange =
    el("contours").onchange =
      show;
  el("next").onclick = () => {
    slider.stepUp();
    show();
  };
  el("prev").onclick = () => {
    slider.stepDown();
    show();
  };
  el("play").onclick = async () => {
    play = !play;
    el("play").textContent = play ? "Pause" : "▶ Play";
    while (play) {
      slider.value = (+slider.value + 1) % cap.times.length;
      await show();
      await new Promise((resolve) => setTimeout(resolve, 650));
    }
  };
  el("sample").onclick = async () => {
    pin = coords();
    const k = product.value === "four" ? "upper500" : product.value;
    const r = await api(
      "probe?" + params({ product: k, index: slider.value, ...pin }),
    );
    pin.x = r.x;
    pin.y = r.y;
    place();
    el("readout").textContent = pointText(r);
    const d =
      2 *
      6371 *
      Math.asin(
        Math.min(
          1,
          Math.sqrt(
            Math.sin(((pin.lat - r.lat) * Math.PI) / 360) ** 2 +
              Math.cos((pin.lat * Math.PI) / 180) *
                Math.cos((r.lat * Math.PI) / 180) *
                Math.sin(((pin.lon - r.lon) * Math.PI) / 360) ** 2,
          ),
        ),
      );
    el("note").textContent = d.toFixed(1) + " km to nearest cell";
  };
  el("plot").hidden = true;
  const updateSeries = async () => {
    el("plot").hidden = true;
    if (!cap.products.includes(product.value)) return;
    const id = ++seq;
    const rows = await api(
      "point?" + params({ ...coords(), product: product.value }),
    );
    if (id !== seq) return;
    const values = rows.map((row) => row.value),
      lo = Math.min(...values),
      hi = Math.max(...values);
    const points = values
      .map((v, i) =>
        [
          8 + (232 * i) / Math.max(1, values.length - 1),
          98 - (86 * (v - lo)) / (hi - lo || 1),
        ].join(","),
      )
      .join(" ");
    el("plot").innerHTML =
      '<polyline fill="none" stroke="#00776e" stroke-width="3" points="' +
      points +
      '"/><text x="8" y="120" font-size="12">' +
      lo.toFixed(1) +
      " to " +
      hi.toFixed(1) +
      " " +
      cap.units[product.value] +
      "</text>";
    el("plot").hidden = false;
  };
  el("sample").addEventListener("click", updateSeries);
  product.addEventListener("change", updateSeries);
  const opts = el("chartOptions");
  if (cap.charts.length) {
    opts.innerHTML =
      '<details><summary>Chart settings</summary><select id="top"><option value="3000">0–3 km</option><option value="1000">0–1 km</option><option value="5000">0–5 km</option><option value="0">Full column</option></select><select id="reference"><option>AGL</option><option>MSL</option></select><label>Parcel<select id="parcel"><option>surface</option><option>mixed</option><option>unstable</option></select></label><label>Scenario T °C<input type="number" id="tc"></label><label>Scenario Td °C<input type="number" id="dc"></label></details>';
    for (const k of ["meteogram", "time-section", "tephigram"]) {
      if (
        !cap.charts.includes(k) ||
        (k !== "tephigram" && cap.times.length < 2)
      )
        continue;
      const b = document.createElement("button");
      b.textContent = k[0].toUpperCase() + k.slice(1);
      b.onclick = () => chart(k);
      opts.append(b);
    }
  }
  async function chart(kind) {
    const q = params({
      kind,
      index: slider.value,
      ...coords(),
      top: el("top").value,
      reference: el("reference").value,
      parcel: el("parcel").value,
    });
    for (const [id, key] of [
      ["tc", "temperature"],
      ["dc", "dewpoint"],
    ])
      if (el(id).value) q.set(key, el(id).value);
    const r = await fetch(scoped("/chart.png?" + q));
    if (!r.ok) throw Error((await r.json()).detail);
    URL.revokeObjectURL(el("chartImage").src);
    el("chartImage").src = el("saveChart").href = URL.createObjectURL(
      await r.blob(),
    );
    el("chart").showModal();
  }
  const requested = new URLSearchParams(location.search).get("product");
  const initial =
    requested !== "four" && enabled(requested)
      ? requested
      : enabled("basic")
        ? "basic"
        : cap.products[0];
  if (cap.synthetic) slider.value = Math.min(5, +slider.max);
  else if (initial === "basic" && cap.times.length > 1)
    slider.value = slider.max;
  await select(initial);
  if (!map.grid) return;
  const rect = map.grid.rect;
  const mid = await api(
    "probe?" +
      params({
        product: initial,
        x: Math.floor(rect[4] / 2),
        y: Math.floor(rect[5] / 2),
      }),
  );
  el("lat").value = mid.lat.toFixed(4);
  el("lon").value = mid.lon.toFixed(4);
  const edge = await api(
    "probe?" +
      params({
        product: initial,
        x: Math.floor(rect[4] * 0.75),
        y: Math.floor(rect[5] * 0.75),
      }),
  );
  el("endLat").value = edge.lat.toFixed(4);
  el("endLon").value = edge.lon.toFixed(4);
}
