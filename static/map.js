// Peta hanya membantu memilih nilai kecamatan pada dropdown yang sudah ada.
(async function initDistrictMap() {
  const node = document.getElementById("district-map");
  const legendNode = document.getElementById("district-map-legend");
  const select = document.getElementById("kecamatan");
  const status = document.getElementById("map-status");
  const selected = document.getElementById("selected-district");
  const form = document.getElementById("prediction-form");
  if (!node || !select || !status || !selected || !form) return;

  const districtOptions = Array.from(select.options).filter(option => option.value);
  const known = new Set(districtOptions.map(option => option.value));
  const districtNumbers = new Map(districtOptions.map((option, index) => [option.value, index + 1]));
  const legendButtons = legendNode
    ? Array.from(legendNode.querySelectorAll("[data-map-district]"))
    : [];
  const layers = new Map();
  const markers = new Map();
  let tileFailed = false;
  let map = null;

  function selectDistrict(name) {
    if (select.disabled || !known.has(name)) return;
    select.value = name;
    select.dispatchEvent(new Event("change", { bubbles: true }));
  }

  for (const button of legendButtons) {
    const name = button.dataset.mapDistrict || button.getAttribute("data-map-district");
    button.addEventListener("click", () => selectDistrict(name));
  }

  function palette() {
    const theme = document.documentElement?.dataset?.theme;
    return theme === "dark"
      ? { outline: "#2b675e", fill: "#3b9a89", selected: "#0e5f56" }
      : { outline: "#176f65", fill: "#3a9d8d", selected: "#0d5e56" };
  }
  function districtStyle(active) {
    const colors = palette();
    return active
      ? { color: colors.selected, weight: 3, fillColor: colors.fill, fillOpacity: 0.55 }
      : { color: colors.outline, weight: 1.7, fillColor: colors.fill, fillOpacity: 0.16 };
  }

  function refreshSelection() {
    const name = select.value;
    selected.textContent = name ? `Terpilih: ${name}` : "Belum dipilih";
    for (const [district, layer] of layers) {
      layer.setStyle(districtStyle(district === name));
    }
    for (const [district, marker] of markers) {
      marker.getElement()?.classList.toggle("is-selected", district === name);
    }
    for (const button of legendButtons) {
      const district = button.dataset.mapDistrict || button.getAttribute("data-map-district");
      button.setAttribute("aria-pressed", String(district === name));
    }
    if (map && layers.has(name)) {
      layers.get(name).bringToFront();
      map.fitBounds(layers.get(name).getBounds(), { padding: [20, 20], maxZoom: 12 });
    }
  }

  select.addEventListener("change", refreshSelection);
  form.addEventListener("reset", () => setTimeout(refreshSelection, 0));
  if (window.addEventListener) window.addEventListener("themechange", refreshSelection);
  if (!window.L) {
    status.textContent = "Peta tidak tersedia. Pilih kecamatan melalui daftar atau dropdown.";
    return;
  }

  map = window.L.map(node, { scrollWheelZoom: false }).setView([-0.94, 100.4], 11);
  window.L.tileLayer(node.dataset.tilesUrl, {
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>',
    maxZoom: 18,
  }).addTo(map).on("tileerror", () => {
    tileFailed = true;
    status.textContent = "Peta dasar tidak tersedia. Batas kecamatan dan dropdown tetap dapat dipakai.";
  });

  try {
    const response = await fetch(node.dataset.geojsonUrl);
    if (!response.ok) throw new Error("GeoJSON gagal dimuat");
    const geojson = await response.json();
    if (!geojson || !Array.isArray(geojson.features)) throw new Error("GeoJSON tidak valid");
    const group = window.L.geoJSON(geojson, {
      style: districtStyle(false),
      onEachFeature(feature, layer) {
        const name = feature.properties && feature.properties.name;
        if (!known.has(name)) return;
        layers.set(name, layer);
        layer.on({ click() { selectDistrict(name); } });

        const coordinate = feature.properties && feature.properties.marker;
        if (!Array.isArray(coordinate) || coordinate.length !== 2 || !coordinate.every(Number.isFinite)) return;
        const number = String(districtNumbers.get(name)).padStart(2, "0");
        const marker = window.L.marker([coordinate[1], coordinate[0]], {
          keyboard: true,
          title: `Pilih kecamatan ${name}`,
          alt: `Penanda kecamatan ${name}`,
          icon: window.L.divIcon({
            className: "district-map-marker-icon",
            html: `<span class="district-map-marker" aria-hidden="true">${number}</span>`,
            iconSize: [30, 30],
            iconAnchor: [15, 15],
          }),
        });
        marker.on({
          add() {
            const element = marker.getElement();
            element?.setAttribute("aria-label", `Pilih kecamatan ${name}`);
            element?.setAttribute("role", "button");
          },
          click() { selectDistrict(name); },
        });
        marker.bindTooltip(name, { direction: "top", offset: [0, -12] });
        marker.addTo(map);
        markers.set(name, marker);
      },
    }).addTo(map);
    if (!layers.size) throw new Error("Tidak ada kecamatan yang cocok");
    map.fitBounds(group.getBounds(), { padding: [18, 18] });
    if (!tileFailed) {
      status.textContent = markers.size === known.size
        ? `${markers.size} penanda kecamatan siap. Pilih nomor, wilayah, daftar, atau dropdown.`
        : `${markers.size} dari ${known.size} penanda kecamatan tersedia. Daftar dan dropdown tetap dapat dipakai.`;
    }
    refreshSelection();
  } catch (error) {
    status.textContent = "Peta tidak tersedia. Pilih kecamatan melalui daftar atau dropdown.";
  }
})();
