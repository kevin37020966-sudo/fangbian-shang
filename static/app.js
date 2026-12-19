(function () {
  const cfg = window.__APP_CONFIG__;
  const state = {
    lat: cfg.defaultLat,
    lng: cfg.defaultLng,
    radius_m: 6000,
    filters: {
      accessible: false,
      family: false,
      gender_friendly: false,
      open_24h: false,
      has_tissue: false,
    },
    seat: null,
  };

  const map = L.map("map").setView([state.lat, state.lng], 14);
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: "&copy; OpenStreetMap",
  }).addTo(map);

  let markersLayer = L.layerGroup().addTo(map);
  let userMarker = null;

  const statusText = document.getElementById("status-text");
  const listEl = document.getElementById("toilet-list");
  const modal = document.getElementById("report-modal");
  const reportForm = document.getElementById("report-form");
  const reportCategory = document.getElementById("report-category");
  const reportValue = document.getElementById("report-value");
  const reportFeedback = document.getElementById("report-feedback");

  const REPORT_OPTIONS = {
    tissue: [
      { value: "available", label: "有衛生紙" },
      { value: "empty", label: "缺衛生紙" },
    ],
    cleanliness: [
      { value: "5", label: "5 分（非常乾淨）" },
      { value: "4", label: "4 分（乾淨）" },
      { value: "3", label: "3 分（普通）" },
      { value: "2", label: "2 分（偏髒）" },
      { value: "1", label: "1 分（很髒）" },
    ],
    out_of_order: [
      { value: "true", label: "故障 / 暫停使用" },
      { value: "false", label: "已恢復正常" },
    ],
  };

  function syncReportValueOptions() {
    const opts = REPORT_OPTIONS[reportCategory.value] || [];
    reportValue.innerHTML = opts
      .map((o) => `<option value="${o.value}">${o.label}</option>`)
      .join("");
  }
  reportCategory.addEventListener("change", syncReportValueOptions);
  syncReportValueOptions();

  function formatDistance(m) {
    return m >= 1000 ? `${(m / 1000).toFixed(1)} 公里` : `${m} 公尺`;
  }

  function badge(text, cls) {
    return `<span class="inline-block rounded-full px-2 py-0.5 text-[11px] font-medium ${cls}">${text}</span>`;
  }

  function renderTags(t) {
    const tags = [];
    if (t.grade) tags.push(badge(t.grade, "bg-emerald-50 text-emerald-700 border border-emerald-200"));
    if (t.is_accessible === true) tags.push(badge("無障礙", "bg-sky-50 text-sky-700 border border-sky-200"));
    if (t.has_family === true) tags.push(badge("親子/尿布台", "bg-indigo-50 text-indigo-700 border border-indigo-200"));
    if (t.is_gender_friendly === true) tags.push(badge("性別友善", "bg-purple-50 text-purple-700 border border-purple-200"));
    if (t.is_24h === true) tags.push(badge("24小時", "bg-amber-50 text-amber-800 border border-amber-200"));
    else if (t.is_24h === null) tags.push(badge("營業時間未提供", "bg-slate-100 text-slate-500"));
    if (t.seat_types && t.seat_types.length) {
      tags.push(badge(t.seat_types.join("/"), "bg-slate-100 text-slate-700"));
    }
    return tags.join(" ");
  }

  function renderReportSummary(rs) {
    const parts = [];
    if (rs.out_of_order_alert) {
      parts.push(`<span class="text-rose-600 font-semibold">近期回報故障</span>`);
    }
    if (rs.tissue_status === "available") {
      parts.push(`<span class="text-emerald-700">回報有衛生紙</span>`);
    } else if (rs.tissue_status === "empty") {
      parts.push(`<span class="text-amber-700 font-medium">回報缺衛生紙</span>`);
    }
    if (rs.recent_cleanliness_avg !== null) {
      parts.push(`<span class="text-slate-600">近期乾淨度 ${rs.recent_cleanliness_avg} / 5</span>`);
    }
    if (!parts.length) {
      return `<p class="text-[11px] text-slate-400">尚無近 72 小時匿名回報</p>`;
    }
    return `<p class="text-[11px] flex flex-wrap gap-2">${parts.join(" · ")}</p>`;
  }

  function openReportModal(id, name) {
    document.getElementById("report-toilet-id").value = id;
    document.getElementById("report-toilet-name").textContent = name;
    document.getElementById("report-note").value = "";
    reportFeedback.classList.add("hidden");
    modal.classList.remove("hidden");
    modal.classList.add("flex");
  }

  function closeReportModal() {
    modal.classList.add("hidden");
    modal.classList.remove("flex");
  }

  document.getElementById("close-modal-btn").addEventListener("click", closeReportModal);
  modal.addEventListener("click", (e) => {
    if (e.target === modal) closeReportModal();
  });

  async function fetchToilets() {
    const params = new URLSearchParams({
      lat: state.lat,
      lng: state.lng,
      radius_m: state.radius_m,
      limit: 30,
    });
    Object.entries(state.filters).forEach(([k, v]) => {
      if (v) params.set(k, "true");
    });
    if (state.seat) params.set("seat", state.seat);

    statusText.textContent = "搜尋附近公廁中…";
    try {
      const resp = await fetch(`/api/toilets?${params.toString()}`);
      const data = await resp.json();
      renderResults(data.items || []);
      statusText.textContent = `找到 ${data.count} 間附近公廁`;
    } catch (err) {
      statusText.textContent = "讀取失敗，請稍後再試";
    }
  }

  function renderResults(items) {
    markersLayer.clearLayers();
    if (!items.length) {
      listEl.innerHTML = `<div class="rounded-xl bg-white border border-slate-200 p-6 text-center text-sm text-slate-500">附近沒有符合篩選條件的公廁，試著放寬篩選或拖曳地圖。</div>`;
      return;
    }

    listEl.innerHTML = items
      .map(
        (t) => `
      <article class="rounded-2xl bg-white border border-slate-200 p-4 shadow-sm space-y-2.5">
        <div class="flex items-start justify-between gap-2">
          <div>
            <h2 class="font-bold text-sm text-slate-900">${t.name}</h2>
            <p class="text-xs text-slate-500 mt-0.5">${t.address || t.district}</p>
          </div>
          <span class="shrink-0 rounded-lg bg-sky-50 px-2 py-1 text-xs font-semibold text-sky-700">
            ${formatDistance(t.distance_m)}
          </span>
        </div>
        <div class="flex flex-wrap gap-1.5">${renderTags(t)}</div>
        ${renderReportSummary(t.report_summary)}
        <div class="flex gap-2 pt-1">
          <a href="${t.google_maps_url}" target="_blank" rel="noopener" class="flex-1 text-center rounded-xl bg-sky-600 py-2 text-xs font-semibold text-white hover:bg-sky-700">
            Google Maps 導航
          </a>
          <button type="button" data-report-id="${t.id}" data-report-name="${t.name.replace(/"/g, "&quot;")}" class="report-btn rounded-xl border border-slate-300 px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50">
            匿名回報
          </button>
        </div>
      </article>`
      )
      .join("");

    items.forEach((t) => {
      const marker = L.marker([t.lat, t.lng]).addTo(markersLayer);
      marker.bindPopup(
        `<div style="min-width:160px"><strong>${t.name}</strong><br/><span style="font-size:12px;color:#475569">${formatDistance(t.distance_m)}</span><br/><a href="${t.google_maps_url}" target="_blank" rel="noopener" style="color:#0284c7;font-size:12px;font-weight:600">開啟導航 &rarr;</a></div>`
      );
    });

    listEl.querySelectorAll(".report-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        openReportModal(btn.dataset.reportId, btn.dataset.reportName);
      });
    });
  }

  document.querySelectorAll(".filter-chip").forEach((btn) => {
    btn.addEventListener("click", () => {
      const key = btn.dataset.filter;
      state.filters[key] = !state.filters[key];
      btn.classList.toggle("chip-active", state.filters[key]);
      fetchToilets();
    });
  });

  document.querySelectorAll(".seat-chip").forEach((btn) => {
    btn.addEventListener("click", () => {
      const seat = btn.dataset.seat;
      state.seat = state.seat === seat ? null : seat;
      document.querySelectorAll(".seat-chip").forEach((el) => {
        el.classList.toggle("chip-active", el.dataset.seat === state.seat);
      });
      fetchToilets();
    });
  });

  document.getElementById("search-center-btn").addEventListener("click", () => {
    const center = map.getCenter();
    state.lat = center.lat;
    state.lng = center.lng;
    fetchToilets();
  });

  document.getElementById("locate-btn").addEventListener("click", () => {
    if (!navigator.geolocation) {
      statusText.textContent = "瀏覽器不支援定位，請直接拖曳地圖";
      return;
    }
    statusText.textContent = "取得 GPS 定位中…";
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        state.lat = pos.coords.latitude;
        state.lng = pos.coords.longitude;
        map.setView([state.lat, state.lng], 15);
        if (userMarker) userMarker.remove();
        userMarker = L.circleMarker([state.lat, state.lng], {
          radius: 8,
          color: "#0284c7",
          fillColor: "#38bdf8",
          fillOpacity: 0.9,
        }).addTo(map);
        fetchToilets();
      },
      () => {
        statusText.textContent = "無法取得定位權限，維持地圖中心搜尋";
        fetchToilets();
      },
      { enableHighAccuracy: true, timeout: 8000 }
    );
  });

  reportForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const toiletId = document.getElementById("report-toilet-id").value;
    const payload = {
      category: reportCategory.value,
      value: reportValue.value,
      note: document.getElementById("report-note").value || null,
    };

    try {
      const resp = await fetch(`/api/toilets/${encodeURIComponent(toiletId)}/reports`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await resp.json();
      if (!resp.ok) {
        reportFeedback.textContent = data.detail || "回報失敗";
        reportFeedback.className = "text-xs text-rose-600";
        return;
      }
      reportFeedback.textContent = "感謝回報！已更新狀態。";
      reportFeedback.className = "text-xs text-emerald-700";
      setTimeout(() => {
        closeReportModal();
        fetchToilets();
      }, 600);
    } catch (err) {
      reportFeedback.textContent = "網路錯誤，請稍後再試";
      reportFeedback.className = "text-xs text-rose-600";
    }
  });

  fetchToilets();
})();
