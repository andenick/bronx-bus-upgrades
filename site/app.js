/* Bronx Bus Upgrades — Interactive Public Data Guide */
/* Pure Vanilla JS, zero dependencies, works offline via file:// or any static host. */

(() => {
  "use strict";

  const DATA = window.BRONX_BUS_DATA;
  if (!DATA) {
    console.error("BRONX_BUS_DATA missing — verify data.js loaded before app.js.");
    return;
  }

  const WALK_MPH = DATA.walking_mph || 3.8;
  const corridorsBySlug = new Map(DATA.corridors.map((c) => [c.slug, c]));
  const upcomingById = new Map(DATA.upcoming.map((u) => [u.id, u]));
  const routesByCode = new Map(DATA.route_index.map((r) => [r.route, r]));

  const state = {
    walkMode: "compare",
    selectedRoute: "BX36",
    selectedCorridorSlug: "bx36_tremont_busway",
    selectedUpcomingId: null,
    mapMode: "interactive",
    mapFilter: "all",
    galleryFilter: "all",
    gallerySort: "pct",
    corridorTable: { sortCol: "pct_faster", sortDir: "desc", query: "" },
    aceTable: { sortCol: "tickets", sortDir: "desc", query: "", cleanOnly: false },
    tspTable: { sortCol: "date", sortDir: "desc", query: "", cleanOnly: false },
    lightboxItems: [],
    lightboxIndex: 0,
    lastFocused: null,
  };

  /* -------------------- HELPERS -------------------- */
  function esc(val) {
    return String(val ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function fmtSignedPct(n, digits = 1) {
    if (n === null || n === undefined || Number.isNaN(Number(n))) return "—";
    const num = Number(n);
    if (num > 0) return `+${num.toFixed(digits)}%`;
    if (num < 0) return `−${Math.abs(num).toFixed(digits)}%`;
    return `0.0%`;
  }

  function fmtSignedPp(n, digits = 2) {
    if (n === null || n === undefined || Number.isNaN(Number(n))) return "—";
    const num = Number(n);
    if (num > 0) return `+${num.toFixed(digits)} pp`;
    if (num < 0) return `−${Math.abs(num).toFixed(digits)} pp`;
    return `0.00 pp`;
  }

  function fmtInt(n) {
    if (n === null || n === undefined || Number.isNaN(Number(n))) return "—";
    return Number(n).toLocaleString("en-US");
  }

  function fmtMin(n) {
    if (n === null || n === undefined) return "—";
    const num = Number(n);
    if (Math.abs(num) < 0.05) return "0.0 min";
    return num > 0 ? `${num.toFixed(1)} min saved` : `${Math.abs(num).toFixed(1)} min slower`;
  }

  function fmtHours(n) {
    if (n === null || n === undefined) return "—";
    const num = Number(n);
    if (Math.abs(num) < 0.05) return "No change / yr";
    return num > 0 ? `~${num.toFixed(1)} hrs saved/yr` : `~${Math.abs(num).toFixed(1)} hrs lost/yr`;
  }

  function toneForGroup(group) {
    if (group === "dedicated") return "good";
    if (group === "offset") return "mid";
    return "bad";
  }

  function toneForPct(pct) {
    if (pct === null || pct === undefined) return "neutral";
    if (pct >= 12) return "good";
    if (pct >= 2.5) return "mid";
    return "bad";
  }

  function colorForGroup(group) {
    if (group === "dedicated") return "#0F766E";
    if (group === "offset") return "#B45309";
    return "#B9382C";
  }

  function badgeClass(tone) {
    if (tone === "good") return "badge-good";
    if (tone === "mid" || tone === "early") return "badge-mid";
    if (tone === "navy") return "badge-navy";
    return "badge-bad";
  }

  function mtaTagHtml(route) {
    const isSbs = route.endsWith("+");
    const label = isSbs ? `${route.slice(0, -1)}+ SBS` : route;
    return `<span class="mta-tag${isSbs ? " is-sbs" : ""}">${esc(label)}</span>`;
  }

  function bestToneForRoute(routeObj) {
    if (routeObj.corridor_slugs && routeObj.corridor_slugs.length > 0) {
      const groups = routeObj.corridor_slugs
        .map((s) => corridorsBySlug.get(s))
        .filter(Boolean)
        .map((c) => c.design_group);
      if (groups.includes("dedicated")) return "good";
      if (groups.includes("offset")) return "mid";
      return "bad";
    }
    if (routeObj.upcoming_ids && routeObj.upcoming_ids.length > 0) return "upcoming";
    return "none";
  }

  /* -------------------- MISSING EXPLAINER FALLBACK -------------------- */
  function wireImageFallbacks(root = document) {
    root.querySelectorAll("figure.explainer-figure img.explainer-img").forEach((img) => {
      const figure = img.closest("figure.explainer-figure");
      const markMissing = () => {
        if (figure) figure.classList.add("is-missing");
      };
      img.addEventListener("error", markMissing);
      if (img.complete && img.naturalWidth === 0) {
        markMissing();
      }
    });
  }

  /* -------------------- HERO: WALK BAR STRIP -------------------- */
  function renderWalkBars() {
    const container = document.getElementById("walk-bars");
    if (!container) return;

    const maxMph = Math.max(
      12.2,
      ...DATA.corridors.map((c) => Math.max(c.mph_pre, c.mph_post))
    );
    const walkPct = (WALK_MPH / maxMph) * 100;

    const sorted = [...DATA.corridors].sort((a, b) => b.pct_faster - a.pct_faster);
    const single = state.walkMode !== "compare";

    container.innerHTML = sorted
      .map((c) => {
        const tone = toneForGroup(c.design_group);
        const preW = Math.min(100, (c.mph_pre / maxMph) * 100).toFixed(1);
        const postW = Math.min(100, (c.mph_post / maxMph) * 100).toFixed(1);
        const shortName = c.slug === "b41_flatbush" ? "Flatbush Ave (BK)" : c.title.replace(" (EB)", "");
        const showPre = state.walkMode === "compare" || state.walkMode === "pre";
        const showPost = state.walkMode === "compare" || state.walkMode === "post";

        let valueHtml = "";
        if (state.walkMode === "pre") {
          valueHtml = `<strong>${c.mph_pre.toFixed(1)} mph</strong><span class="delta">${(c.mph_pre / WALK_MPH).toFixed(1)}&times; walk</span>`;
        } else if (state.walkMode === "post") {
          valueHtml = `<strong>${c.mph_post.toFixed(1)} mph</strong><span class="delta tone-${tone}">${(c.mph_post / WALK_MPH).toFixed(1)}&times; walk</span>`;
        } else {
          valueHtml = `<strong>${c.mph_post.toFixed(1)} mph</strong><span class="delta tone-${tone}">${fmtSignedPct(c.pct_faster)}</span>`;
        }

        return `
          <button type="button" class="walk-row" data-jump-corridor="${esc(c.slug)}" title="Inspect ${esc(c.title)} (${c.mph_pre.toFixed(1)} → ${c.mph_post.toFixed(1)} mph)">
            <span class="walk-row-label">
              <span class="walk-row-name">${esc(shortName)}</span>
              <span class="walk-row-meta">${esc(c.route_display)} &middot; ${esc(c.design_short)}</span>
            </span>
            <span class="walk-track${single ? " mode-single" : ""}">
              ${showPre ? `<span class="walk-bar-pre" style="width:${preW}%"></span>` : ""}
              ${showPost ? `<span class="walk-bar-post tone-${tone}" style="width:${postW}%"></span>` : ""}
              <span class="walk-line" style="left:${walkPct.toFixed(1)}%" title="Brisk walk: ${WALK_MPH} mph"></span>
            </span>
            <span class="walk-row-val">${valueHtml}</span>
          </button>
        `;
      })
      .join("");

    container.querySelectorAll("[data-jump-corridor]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const slug = btn.getAttribute("data-jump-corridor");
        selectCorridor(slug, { scrollToResult: true });
      });
    });
  }

  function initWalkModeToggle() {
    document.querySelectorAll("[data-walk-mode]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.walkMode = btn.getAttribute("data-walk-mode");
        document.querySelectorAll("[data-walk-mode]").forEach((b) => {
          const active = b === btn;
          b.classList.toggle("is-active", active);
          b.setAttribute("aria-selected", String(active));
        });
        renderWalkBars();
      });
    });
  }

  /* -------------------- HERO: 6-TIER GRADIENT -------------------- */
  function renderGradient() {
    const container = document.getElementById("gradient-list");
    if (!container) return;

    // Zero line sits at 16% of track so negative values extend leftward cleanly
    const zeroPos = 16;
    const negScale = 16 / 6; // -6% reaches 0%
    const posScale = 84 / 38; // +38% reaches 100%

    container.innerHTML = DATA.gradient
      .map((g) => {
        const val = Number(g.pct);
        let style = "";
        if (val >= 0) {
          const width = Math.max(0.8, Math.min(84, val * posScale));
          style = `left:${zeroPos}%;width:${width.toFixed(1)}%;`;
        } else {
          const width = Math.max(1.2, Math.min(zeroPos, Math.abs(val) * negScale));
          style = `left:${(zeroPos - width).toFixed(1)}%;width:${width.toFixed(1)}%;`;
        }
        const metaParts = [g.tier, `n = ${g.n}`];
        if (g.note) metaParts.push(g.note);

        return `
          <div class="grad-item">
            <div class="grad-top">
              <span class="grad-label">${esc(g.label)}</span>
              <span class="grad-val tone-${esc(g.tone)}">${fmtSignedPct(val)}</span>
            </div>
            <div class="grad-track">
              <span class="grad-zero"></span>
              <span class="grad-fill tone-${esc(g.tone)}" style="${style}"></span>
            </div>
            <div class="grad-meta">${esc(metaParts.join(" · "))}</div>
          </div>
        `;
      })
      .join("");
  }

  /* -------------------- ROUTE LOOKUP & COMMUTER RESULT -------------------- */
  function renderRouteControls() {
    const selectEl = document.getElementById("route-select");
    const pillsEl = document.getElementById("featured-route-pills");
    if (!selectEl || !pillsEl) return;

    // Populate dropdown with optgroups for scannability
    const upgraded = [];
    const upcomingOnly = [];
    const otherRoutes = [];

    DATA.route_index.forEach((r) => {
      if (r.corridor_slugs && r.corridor_slugs.length > 0) upgraded.push(r);
      else if (r.upcoming_ids && r.upcoming_ids.length > 0) upcomingOnly.push(r);
      else otherRoutes.push(r);
    });

    const optHtml = (r) => {
      const speedTxt = r.mph_2026 != null ? ` · ${r.mph_2026.toFixed(1)} mph` : "";
      return `<option value="${esc(r.route)}">${esc(r.display)}${esc(speedTxt)}</option>`;
    };

    selectEl.innerHTML = `
      <optgroup label="Routes on studied corridors (${upgraded.length})">${upgraded.map(optHtml).join("")}</optgroup>
      <optgroup label="Upcoming bottleneck routes (${upcomingOnly.length})">${upcomingOnly.map(optHtml).join("")}</optgroup>
      <optgroup label="All other Bronx routes (${otherRoutes.length})">${otherRoutes.map(optHtml).join("")}</optgroup>
    `;
    selectEl.value = state.selectedRoute;

    selectEl.addEventListener("change", () => {
      selectRoute(selectEl.value);
    });

    // Featured route pills
    const featured = DATA.route_index.filter((r) => r.is_featured);
    pillsEl.innerHTML = featured
      .map((r) => {
        const dot = bestToneForRoute(r);
        const active = r.route === state.selectedRoute;
        return `
          <button type="button" class="route-pill${active ? " is-active" : ""}" data-route-pill="${esc(r.route)}" aria-pressed="${active}">
            <span class="pill-dot dot-${dot}" aria-hidden="true"></span>
            ${esc(r.display)}
          </button>
        `;
      })
      .join("");

    pillsEl.querySelectorAll("[data-route-pill]").forEach((btn) => {
      btn.addEventListener("click", () => {
        selectRoute(btn.getAttribute("data-route-pill"));
      });
    });

    // Search box filtering all 52 routes
    const searchEl = document.getElementById("route-search");
    const matchesEl = document.getElementById("search-matches");
    if (searchEl && matchesEl) {
      searchEl.addEventListener("input", () => {
        const q = searchEl.value.trim().toUpperCase().replace(/\s+/g, "");
        if (!q) {
          matchesEl.hidden = true;
          matchesEl.innerHTML = "";
          return;
        }
        const matches = DATA.route_index.filter((r) => {
          const code = r.route.toUpperCase();
          const disp = r.display.toUpperCase().replace(/\s+/g, "");
          const corNames = (r.corridor_slugs || [])
            .map((s) => (corridorsBySlug.get(s)?.title || "").toUpperCase())
            .join(" ");
          const upNames = (r.upcoming_ids || [])
            .map((id) => (upcomingById.get(id)?.name || "").toUpperCase())
            .join(" ");
          return code.includes(q) || disp.includes(q) || corNames.includes(q) || upNames.includes(q);
        });
        matchesEl.hidden = false;
        if (matches.length === 0) {
          matchesEl.innerHTML = `<span>No matching route for &ldquo;${esc(searchEl.value.trim())}&rdquo;. Try BX12, BX6+, BX36, or B41.</span>`;
          return;
        }
        matchesEl.innerHTML =
          `<span>${matches.length} match${matches.length === 1 ? "" : "es"}:</span>` +
          matches
            .slice(0, 14)
            .map((r) => {
              const dot = bestToneForRoute(r);
              return `<button type="button" class="route-pill${r.route === state.selectedRoute ? " is-active" : ""}" data-search-pick="${esc(r.route)}"><span class="pill-dot dot-${dot}"></span>${esc(r.display)}</button>`;
            })
            .join("");
        matchesEl.querySelectorAll("[data-search-pick]").forEach((btn) => {
          btn.addEventListener("click", () => {
            selectRoute(btn.getAttribute("data-search-pick"));
          });
        });
      });

      searchEl.addEventListener("keydown", (e) => {
        if (e.key === "Enter") {
          const firstPick = matchesEl.querySelector("[data-search-pick]");
          if (firstPick) {
            e.preventDefault();
            selectRoute(firstPick.getAttribute("data-search-pick"));
          }
        }
      });
    }
  }

  function syncActiveRouteUI() {
    const selectEl = document.getElementById("route-select");
    if (selectEl && routesByCode.has(state.selectedRoute)) {
      selectEl.value = state.selectedRoute;
    }
    document.querySelectorAll("[data-route-pill], [data-search-pick]").forEach((btn) => {
      const code = btn.getAttribute("data-route-pill") || btn.getAttribute("data-search-pick");
      const active = code === state.selectedRoute;
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-pressed", String(active));
    });
  }

  function selectRoute(routeCode, opts = {}) {
    const routeObj = routesByCode.get(routeCode);
    if (!routeObj) return;
    state.selectedRoute = routeCode;
    if (routeObj.corridor_slugs && routeObj.corridor_slugs.length > 0) {
      if (opts.preferredSlug && routeObj.corridor_slugs.includes(opts.preferredSlug)) {
        state.selectedCorridorSlug = opts.preferredSlug;
      } else {
        state.selectedCorridorSlug = routeObj.corridor_slugs[0];
      }
      state.selectedUpcomingId = null;
    } else {
      state.selectedCorridorSlug = null;
      state.selectedUpcomingId = routeObj.upcoming_ids?.[0] || null;
    }

    syncActiveRouteUI();
    renderCommuterResult();
    updateMapSelection();
    renderMapInspector();

    if (opts.scrollToResult) {
      const target = document.getElementById("commuter-result");
      if (target) target.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  }

  function selectCorridor(slug, opts = {}) {
    const c = corridorsBySlug.get(slug);
    if (!c) return;
    state.selectedCorridorSlug = slug;
    state.selectedUpcomingId = null;
    // Keep current route if it already serves this corridor; otherwise pick first route on corridor
    const currRoute = routesByCode.get(state.selectedRoute);
    if (!currRoute || !(currRoute.corridor_slugs || []).includes(slug)) {
      state.selectedRoute = c.routes[0];
    }
    syncActiveRouteUI();
    renderCommuterResult();
    updateMapSelection();
    renderMapInspector();

    if (opts.scrollToResult) {
      const target = document.getElementById("commuter-result");
      if (target) target.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  }

  function renderCommuterResult() {
    const container = document.getElementById("commuter-result");
    if (!container) return;

    const routeObj = routesByCode.get(state.selectedRoute);
    if (!routeObj) return;

    // Case 1: Selected route belongs to 1+ studied physical corridors
    if (state.selectedCorridorSlug && corridorsBySlug.has(state.selectedCorridorSlug)) {
      const c = corridorsBySlug.get(state.selectedCorridorSlug);
      const tone = toneForGroup(c.design_group);
      const multiSlugs = routeObj.corridor_slugs || [];

      const switcherHtml =
        multiSlugs.length > 1
          ? `
            <div class="corridor-switcher" role="group" aria-label="Upgraded stretches served by ${esc(routeObj.display)}">
              <span class="switcher-label">${esc(routeObj.display)} crosses ${multiSlugs.length} studied corridors:</span>
              ${multiSlugs
                .map((s) => {
                  const sc = corridorsBySlug.get(s);
                  if (!sc) return "";
                  const act = s === c.slug;
                  return `<button type="button" class="switch-tab${act ? " is-active" : ""}" data-switch-corridor="${esc(s)}">${esc(sc.title)} (${fmtSignedPct(sc.pct_faster)})</button>`;
                })
                .join("")}
            </div>
          `
          : "";

      const maxDirAbs = Math.max(
        20,
        Math.abs(c.fwd_pct_faster || 0),
        Math.abs(c.rev_pct_faster || 0)
      );

      const dirRowHtml = (label, pct) => {
        if (pct === null || pct === undefined) return "";
        const dTone = toneForPct(pct);
        const w = Math.max(3, Math.min(100, (Math.abs(pct) / maxDirAbs) * 100)).toFixed(1);
        return `
          <div class="dir-row">
            <span class="dir-name">${esc(label)}</span>
            <span class="dir-val tone-${dTone === "neutral" ? "bad" : dTone}">${fmtSignedPct(pct)}</span>
            <span class="dir-track"><span class="dir-fill tone-${dTone === "neutral" ? "bad" : dTone}" style="width:${w}%"></span></span>
          </div>
        `;
      };

      const isAmberCaveat = c.early_read || c.slug === "bx6_161st_st";
      const caveatPrefix = c.early_read
        ? "Early Week 1–2 snapshot:"
        : c.slug === "bx6_161st_st"
          ? "Important directional split:"
          : "Measurement window:";

      container.innerHTML = `
        <article class="result-card">
          ${switcherHtml}

          <div class="result-top">
            <div>
              <div class="result-badges">
                <span class="badge ${badgeClass(c.design_badge_tone)}">${esc(c.design_plain)}</span>
                <span class="badge ${badgeClass(tone)}">${esc(c.verdict_tag)}</span>
                <span class="badge badge-neutral">${esc(c.borough)} &middot; ${esc(c.length_mi)} mi &middot; Launched ${esc(c.launch_pretty)}</span>
              </div>
              <h3 class="result-title">${esc(c.title)}</h3>
              <p class="result-meta">${esc(c.neighborhoods)} &mdash; ${esc(c.endpoints)} &middot; ${esc(c.rider_stat_label)}</p>
              <p class="result-verdict">${esc(c.verdict_headline)}</p>
            </div>
            <div class="result-route-chip-box" aria-label="Routes served">
              ${c.routes.map(mtaTagHtml).join("")}
            </div>
          </div>

          <div class="stat-trio">
            <div class="stat-box">
              <div class="stat-kicker">Speed change</div>
              <div class="stat-main tone-${tone}">${fmtSignedPct(c.pct_faster)}</div>
              <div class="stat-detail">${c.mph_pre.toFixed(1)} &rarr; <strong>${c.mph_post.toFixed(1)} mph</strong></div>
              <div class="stat-sub">${c.walk_ratio_pre.toFixed(2)}&times; &rarr; ${c.walk_ratio_post.toFixed(2)}&times; a brisk walk (${WALK_MPH} mph)</div>
            </div>

            <div class="stat-box">
              <div class="stat-kicker">Time saved per ride</div>
              <div class="stat-main tone-${tone}">${esc(fmtMin(c.minutes_saved))}</div>
              <div class="stat-detail">${c.minutes_pre.toFixed(1)} &rarr; <strong>${c.minutes_post.toFixed(1)} min</strong> typical trip</div>
              <div class="stat-sub">${esc(fmtHours(c.hours_saved_yr))} (round-trip weekday commuter)</div>
            </div>

            <div class="stat-box">
              <div class="stat-kicker">Odds of getting stuck (&gt;${c.threshold_min} min)</div>
              <div class="stat-main tone-${tone}">${esc(c.stuck_pre_ratio)} &rarr; ${esc(c.stuck_post_ratio)}</div>
              <div class="stat-detail">${c.stuck_pre_pct.toFixed(0)}% &rarr; <strong>${c.stuck_post_pct.toFixed(0)}%</strong> of plotted trips</div>
              <div class="stat-sub">Year-over-year: ${c.yoy_stuck_pre_pct.toFixed(0)}% &rarr; ${c.yoy_stuck_post_pct.toFixed(0)}% (${fmtInt(c.trips_pre)} / ${fmtInt(c.trips_post)} trips)</div>
            </div>
          </div>

          <div class="dir-peak-strip">
            <div class="dir-bars">
              ${dirRowHtml(c.fwd_dir_word, c.fwd_pct_faster)}
              ${c.rev_pct_faster !== null && c.rev_pct_faster !== undefined ? dirRowHtml(c.rev_dir_word, c.rev_pct_faster) : `<div class="stat-sub">One-way eastbound (Bronx-bound) segment evaluated.</div>`}
            </div>
            <div class="peak-note-box">
              <strong>Rush-Hour &amp; Directional Takeaway</strong>
              <p>${esc(c.peak_note)}</p>
            </div>
          </div>

          <div class="result-story-grid">
            <div class="story-col">
              <h4>What changed</h4>
              <p>${esc(c.what_changed)}</p>
            </div>
            <div class="story-col">
              <h4>Why it worked (or didn&rsquo;t)</h4>
              <p>${esc(c.why_it_worked)}</p>
            </div>
            <div class="story-col">
              <h4>Local context</h4>
              <p>${esc(c.outsider_context)}</p>
            </div>
          </div>

          <div class="caveat-bar${isAmberCaveat ? " is-amber" : ""}">
            <strong>${esc(caveatPrefix)}</strong> ${esc(c.caveat)} <span>(${esc(c.yoy_label)})</span>
          </div>

          <div class="result-posters">
            <figure class="poster-frame">
              <button type="button" class="poster-zoom-btn" data-lb-corridor="${esc(c.slug)}" data-lb-kind="1" aria-label="Zoom into ${esc(c.title)} 3D Street View poster">
                <img class="poster-img" src="${esc(c.poster1_rel)}" alt="${esc(c.title)} Poster 1: 3D isometric street view showing real NYC buildings and bus lane geometry." loading="lazy" decoding="async">
                <span class="zoom-hint" aria-hidden="true">Zoom 2400&times;3000 PNG</span>
              </button>
              <figcaption><strong>Poster 1 &mdash; 3D Street View:</strong> Actual NYC 3D building footprints (<code>5zhs-2jue</code>) and street lane allocation along ${esc(c.official_title)}.</figcaption>
            </figure>

            <figure class="poster-frame">
              <button type="button" class="poster-zoom-btn" data-lb-corridor="${esc(c.slug)}" data-lb-kind="2" aria-label="Zoom into ${esc(c.title)} 2,000 Real Bus Trips poster">
                <img class="poster-img" src="${esc(c.poster2_rel)}" alt="${esc(c.title)} Poster 2: Time-distance trajectories of real bus trips comparing ${esc(c.marey_before_label)} before vs ${esc(c.marey_after_label)} after." loading="lazy" decoding="async">
                <span class="zoom-hint" aria-hidden="true">Zoom 2400&times;3000 PNG</span>
              </button>
              <figcaption><strong>Poster 2 &mdash; Real Bus Trips:</strong> ${fmtInt(c.trips_pre)} before trips (${esc(c.marey_before_label)}) vs. ${fmtInt(c.trips_post)} after trips (${esc(c.marey_after_label)}). Steeper lines = faster buses.</figcaption>
            </figure>
          </div>
        </article>
      `;

      container.querySelectorAll("[data-switch-corridor]").forEach((btn) => {
        btn.addEventListener("click", () => {
          selectCorridor(btn.getAttribute("data-switch-corridor"));
        });
      });
      container.querySelectorAll("[data-lb-corridor]").forEach((btn) => {
        btn.addEventListener("click", () => {
          openCorridorLightbox(btn.getAttribute("data-lb-corridor"), Number(btn.getAttribute("data-lb-kind")));
        });
      });
      return;
    }

    // Case 2: Route has NO studied physical corridor upgrade
    const upcomingList = (routeObj.upcoming_ids || [])
      .map((id) => upcomingById.get(id))
      .filter(Boolean);

    const speedTxt =
      routeObj.mph_2026 != null
        ? `${routeObj.mph_2026.toFixed(2)} mph`
        : "Not reported";
    const walkRatio =
      routeObj.mph_2026 != null
        ? `${(routeObj.mph_2026 / WALK_MPH).toFixed(2)}× a brisk walk (${WALK_MPH} mph)`
        : "Special / seasonal or limited MTA monthly feed";

    const aceText = routeObj.has_ace
      ? `Yes — ${fmtInt(routeObj.ace_tickets)} tickets issued. Year-over-year speed change after launch: ${routeObj.ace_yoy_pct != null ? fmtSignedPct(routeObj.ace_yoy_pct) : "outside baseline window"}.`
      : "No automated bus-mounted ACE enforcement cameras recorded on this route in the study dataset.";

    const tspText = routeObj.has_tsp && routeObj.tsp_corridors && routeObj.tsp_corridors.length > 0
      ? `Yes — smart traffic lights active along: ${routeObj.tsp_corridors.join("; ")}.`
      : "No TSP smart-light deployment logged for this route in the dataset.";

    const upcomingHtml = upcomingList
      .map(
        (u) => `
          <div class="status-callout">
            <h4>Upcoming bottleneck corridor: ${esc(u.name)} (${esc(u.status)})</h4>
            <p><strong>Slowest stretch:</strong> ${esc(u.slowest_where)} &mdash; <strong>${u.slowest_mph.toFixed(1)} mph</strong> (${fmtInt(u.weekday_taps)} weekday taps). ${esc(u.plain_why)}</p>
          </div>
        `
      )
      .join("");

    container.innerHTML = `
      <article class="result-card">
        <div class="result-top">
          <div>
            <div class="result-badges">
              <span class="badge ${upcomingList.length ? "badge-navy" : "badge-neutral"}">${upcomingList.length ? "Upcoming Redesign Bottleneck" : "No Physical Street Redesign Yet"}</span>
              <span class="badge badge-neutral">2026 MTA Route Profile</span>
            </div>
            <h3 class="result-title">${esc(routeObj.display)} &mdash; Route Status</h3>
            <p class="result-meta">This route does not run on one of the 13 completed physical bus-lane redesign corridors analyzed in this study.</p>
            <p class="result-verdict">
              ${
                upcomingList.length
                  ? `${esc(routeObj.display)} is pinned near walking speed on one of the Bronx's highest-priority corridors awaiting physical street space.`
                  : `Without physical lane separation, cameras and smart lights alone rarely deliver noticeable speed gains.`
              }
            </p>
          </div>
          <div class="result-route-chip-box">${mtaTagHtml(routeObj.route)}</div>
        </div>

        <div class="status-grid">
          <div class="stat-box">
            <div class="stat-kicker">2026 average speed</div>
            <div class="stat-main">${esc(speedTxt)}</div>
            <div class="stat-sub">${esc(walkRatio)}</div>
          </div>
          <div class="stat-box">
            <div class="stat-kicker">Weekday ridership taps</div>
            <div class="stat-main">${fmtInt(routeObj.weekday_taps_2026)}</div>
            <div class="stat-sub">Average weekday OMNY / MetroCard taps (2026)</div>
          </div>
          <div class="stat-box">
            <div class="stat-kicker">Street redesign status</div>
            <div class="stat-main">${upcomingList.length ? esc(upcomingList[0].status) : "Not studied"}</div>
            <div class="stat-sub">${upcomingList.length ? "See bottleneck details below" : "Compare against BX36 or BX6+ above"}</div>
          </div>
        </div>

        ${upcomingHtml}

        <div class="status-extras">
          <div class="status-mini">
            <h4>ACE Bus Cameras</h4>
            <p>${esc(aceText)}</p>
          </div>
          <div class="status-mini">
            <h4>TSP Smart Traffic Lights</h4>
            <p>${esc(tspText)}</p>
          </div>
        </div>
      </article>
    `;
  }

  /* -------------------- 60-SECOND GLOSSARY -------------------- */
  function renderGlossary() {
    const contextEl = document.getElementById("bronx-context-text");
    if (contextEl && DATA.stats?.bronx_car_free_context) {
      contextEl.textContent = DATA.stats.bronx_car_free_context;
    }
    const grid = document.getElementById("glossary-grid");
    if (!grid) return;
    grid.innerHTML = DATA.glossary
      .map(
        (g) => `
          <article class="glossary-card">
            <h3>${esc(g.term)}</h3>
            <p>${esc(g.plain)}</p>
          </article>
        `
      )
      .join("");
  }

  /* -------------------- INTERACTIVE SVG MAP -------------------- */
  const SVG_NS = "http://www.w3.org/2000/svg";

  function svgEl(tag, attrs = {}) {
    const el = document.createElementNS(SVG_NS, tag);
    Object.entries(attrs).forEach(([k, v]) => el.setAttribute(k, String(v)));
    return el;
  }

  function makeProjector(lonMin, lonMax, latMin, latMax, x0, y0, w, h, cosLat) {
    const spanX = (lonMax - lonMin) * cosLat;
    const spanY = latMax - latMin;
    const scale = Math.min(w / spanX, h / spanY);
    const drawW = spanX * scale;
    const drawH = spanY * scale;
    const padX = x0 + (w - drawW) / 2;
    const padY = y0 + (h - drawH) / 2;
    return (lon, lat) => [
      padX + (lon - lonMin) * cosLat * scale,
      padY + (latMax - lat) * scale,
    ];
  }

  function ringToPath(ring, proj) {
    if (!ring || ring.length === 0) return "";
    return (
      ring
        .map((pt, i) => {
          const [x, y] = proj(pt[0], pt[1]);
          return `${i === 0 ? "M" : "L"}${x.toFixed(1)},${y.toFixed(1)}`;
        })
        .join(" ") + " Z"
    );
  }

  function lineToPath(line, proj) {
    if (!line || line.length === 0) return "";
    return line
      .map((pt, i) => {
        const [x, y] = proj(pt[0], pt[1]);
        return `${i === 0 ? "M" : "L"}${x.toFixed(1)},${y.toFixed(1)}`;
      })
      .join(" ");
  }

  function renderMap() {
    const svg = document.getElementById("corridor-svg-map");
    if (!svg) return;
    svg.innerHTML = "";

    const defs = svgEl("defs");
    const bxClip = svgEl("clipPath", { id: "clip-bronx-main" });
    bxClip.appendChild(svgEl("rect", { x: 0, y: 0, width: 604, height: 560 }));
    defs.appendChild(bxClip);

    const bkClip = svgEl("clipPath", { id: "clip-brooklyn-inset" });
    bkClip.appendChild(svgEl("rect", { x: 608, y: 318, width: 196, height: 224, rx: 8 }));
    defs.appendChild(bkClip);
    svg.appendChild(defs);

    const cosBx = Math.cos((40.85 * Math.PI) / 180);
    const projBx = makeProjector(-73.946, -73.776, 40.793, 40.916, 14, 14, 578, 532, cosBx);

    // Main Bronx group
    const mainG = svgEl("g", { "clip-path": "url(#clip-bronx-main)" });
    const boroughs = DATA.map.boroughs.boroughs;

    // Neighbor boroughs first
    ["Manhattan", "Queens"].forEach((name) => {
      const rings = boroughs[name] || [];
      rings.forEach((ring) => {
        mainG.appendChild(
          svgEl("path", {
            d: ringToPath(ring, projBx),
            class: "map-borough is-neighbor",
          })
        );
      });
    });

    // Bronx
    (boroughs.Bronx || []).forEach((ring) => {
      mainG.appendChild(
        svgEl("path", {
          d: ringToPath(ring, projBx),
          class: "map-borough is-bronx",
        })
      );
    });

    // Background bus lines
    DATA.map.bg_lines.forEach((ln) => {
      mainG.appendChild(
        svgEl("path", {
          d: lineToPath(ln, projBx),
          class: "map-bg-line",
        })
      );
    });

    // Water labels
    const waterMarks = [
      { text: "Hudson River", lon: -73.936, lat: 40.893, rot: -65 },
      { text: "East River", lon: -73.854, lat: 40.799, rot: -10 },
      { text: "Long Island Sound", lon: -73.803, lat: 40.848, rot: 0 },
    ];
    waterMarks.forEach((w) => {
      const [wx, wy] = projBx(w.lon, w.lat);
      const attrs = {
        x: wx.toFixed(1),
        y: wy.toFixed(1),
        class: "map-water-label",
      };
      if (w.rot) attrs.transform = `rotate(${w.rot} ${wx.toFixed(1)} ${wy.toFixed(1)})`;
      const t = svgEl("text", attrs);
      t.textContent = w.text;
      mainG.appendChild(t);
    });

    // Upcoming bottleneck dashed corridors
    DATA.upcoming.forEach((u) => {
      const g = svgEl("g", {
        class: "map-corridor-group",
        "data-map-group": "upcoming",
        "data-map-upcoming": u.id,
      });
      const d = lineToPath(u.approx_wgs84, projBx);
      g.appendChild(
        svgEl("path", {
          d,
          class: "map-corridor-line",
          stroke: "#1E3A5F",
          "stroke-width": 4,
          "stroke-dasharray": "7 5",
        })
      );
      const hit = svgEl("path", { d, class: "map-corridor-hit", tabindex: "0", role: "button", "aria-label": `${u.name} (${u.status})` });
      bindMapTooltip(hit, {
        title: u.name,
        line1: `${u.routes.join(", ")} · ${u.status}`,
        line2: `Slowest: ${u.slowest_mph.toFixed(1)} mph · Click to inspect`,
      });
      hit.addEventListener("click", () => {
        state.selectedUpcomingId = u.id;
        state.selectedCorridorSlug = null;
        if (routesByCode.has(u.routes[0])) state.selectedRoute = u.routes[0];
        syncActiveRouteUI();
        updateMapSelection();
        renderMapInspector();
        renderCommuterResult();
      });
      hit.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          hit.dispatchEvent(new Event("click"));
        }
      });
      g.appendChild(hit);
      mainG.appendChild(g);
    });

    // Studied Bronx corridors
    DATA.corridors
      .filter((c) => c.borough === "Bronx")
      .forEach((c) => {
        const g = svgEl("g", {
          class: "map-corridor-group",
          "data-map-group": c.design_group,
          "data-map-slug": c.slug,
        });
        const d = lineToPath(c.line_wgs84, projBx);
        g.appendChild(svgEl("path", { d, class: "map-corridor-outline", "stroke-width": 7.5 }));
        g.appendChild(
          svgEl("path", {
            d,
            class: "map-corridor-line",
            stroke: colorForGroup(c.design_group),
            "stroke-width": 4.6,
          })
        );
        const hit = svgEl("path", { d, class: "map-corridor-hit", tabindex: "0", role: "button", "aria-label": `${c.title} (${fmtSignedPct(c.pct_faster)})` });
        bindMapTooltip(hit, {
          title: c.title,
          line1: `${c.route_display} · ${c.design_short}`,
          line2: `${c.mph_pre.toFixed(1)} → ${c.mph_post.toFixed(1)} mph (${fmtSignedPct(c.pct_faster)})`,
        });
        hit.addEventListener("click", () => selectCorridor(c.slug));
        hit.addEventListener("keydown", (e) => {
          if (e.key === "Enter" || e.key === " ") {
            e.preventDefault();
            selectCorridor(c.slug);
          }
        });
        g.appendChild(hit);
        mainG.appendChild(g);
      });

    // Neighborhood labels
    DATA.map.neighborhood_labels.forEach((lb) => {
      const [lx, ly] = projBx(lb.lon, lb.lat);
      const t = svgEl("text", { x: lx.toFixed(1), y: ly.toFixed(1), class: "map-label" });
      t.textContent = lb.name;
      mainG.appendChild(t);
    });

    svg.appendChild(mainG);

    // Side border separating Bronx from Brooklyn inset column
    svg.appendChild(
      svgEl("rect", { x: 598, y: 0, width: 222, height: 560, fill: "#EBF1F5" })
    );
    svg.appendChild(
      svgEl("line", { x1: 598, y1: 0, x2: 598, y2: 560, stroke: "#CFC5B4", "stroke-width": 1 })
    );

    // Info callout & North arrow in upper right panel
    const panelTitle = svgEl("text", { x: 616, y: 34, class: "map-inset-title" });
    panelTitle.textContent = "The Bronx";
    svg.appendChild(panelTitle);

    const panelMeta = svgEl("text", { x: 616, y: 52, "font-size": 10, fill: "#5C5852", "font-family": "Inter, sans-serif" });
    panelMeta.textContent = "12 studied corridors";
    svg.appendChild(panelMeta);
    const panelMeta2 = svgEl("text", { x: 616, y: 66, "font-size": 10, fill: "#5C5852", "font-family": "Inter, sans-serif" });
    panelMeta2.textContent = "4 crawling bottlenecks";
    svg.appendChild(panelMeta2);
    const panelMeta3 = svgEl("text", { x: 616, y: 80, "font-size": 10, fill: "#5C5852", "font-family": "Inter, sans-serif" });
    panelMeta3.textContent = "1 Brooklyn benchmark";
    svg.appendChild(panelMeta3);

    // Simple crisp north arrow + 2-mile scale
    const compassG = svgEl("g", { transform: "translate(622, 114)" });
    compassG.appendChild(svgEl("line", { x1: 0, y1: 24, x2: 0, y2: 2, stroke: "#1A1A1F", "stroke-width": 1.6 }));
    compassG.appendChild(svgEl("path", { d: "M-4,8 L0,0 L4,8 Z", fill: "#1A1A1F" }));
    const nLabel = svgEl("text", { x: 0, y: 36, "text-anchor": "middle", "font-size": 9, "font-weight": 700, fill: "#1A1A1F", "font-family": "Plus Jakarta Sans, sans-serif" });
    nLabel.textContent = "N";
    compassG.appendChild(nLabel);

    // ~2 mi scale at lat 40.85: 2 / (69.0 * cos(40.85°)) = 0.03832 deg lon
    const [sx1] = projBx(-73.9, 40.85);
    const [sx2] = projBx(-73.9 + 0.03832, 40.85);
    const scalePx = sx2 - sx1;
    compassG.appendChild(svgEl("line", { x1: 28, y1: 22, x2: 28 + scalePx, y2: 22, stroke: "#1A1A1F", "stroke-width": 2 }));
    compassG.appendChild(svgEl("line", { x1: 28, y1: 18, x2: 28, y2: 26, stroke: "#1A1A1F", "stroke-width": 1.5 }));
    compassG.appendChild(svgEl("line", { x1: 28 + scalePx, y1: 18, x2: 28 + scalePx, y2: 26, stroke: "#1A1A1F", "stroke-width": 1.5 }));
    const sLabel = svgEl("text", { x: 28 + scalePx / 2, y: 36, "text-anchor": "middle", "font-size": 9, fill: "#5C5852", "font-family": "Inter, sans-serif" });
    sLabel.textContent = "2 miles";
    compassG.appendChild(sLabel);
    svg.appendChild(compassG);

    // Quick clickable corridor pill list hint inside right column
    const clickHint = svgEl("text", { x: 616, y: 186, "font-size": 9.5, fill: "#5C5852", "font-family": "Inter, sans-serif" });
    clickHint.textContent = "Click any line to inspect";
    svg.appendChild(clickHint);
    const clickHint2 = svgEl("text", { x: 616, y: 200, "font-size": 9.5, fill: "#5C5852", "font-family": "Inter, sans-serif" });
    clickHint2.textContent = "details, speeds & posters.";
    svg.appendChild(clickHint2);

    // Brooklyn Inset Box (Flatbush Ave B41 benchmark)
    const insetTitle = svgEl("text", { x: 612, y: 300, class: "map-inset-title" });
    insetTitle.textContent = "Brooklyn Benchmark";
    svg.appendChild(insetTitle);
    const insetSub = svgEl("text", { x: 612, y: 312, "font-size": 8.8, fill: "#5C5852", "font-family": "Inter, sans-serif" });
    insetSub.textContent = "Downtown BK / Flatbush Ave";
    svg.appendChild(insetSub);

    svg.appendChild(
      svgEl("rect", {
        x: 608,
        y: 318,
        width: 196,
        height: 224,
        rx: 8,
        fill: "#DCE8EF",
        stroke: "#BFB4A3",
        "stroke-width": 1.2,
      })
    );

    const cosBk = Math.cos((40.68 * Math.PI) / 180);
    const projBk = makeProjector(-74.008, -73.946, 40.653, 40.708, 610, 320, 192, 220, cosBk);
    const bkG = svgEl("g", { "clip-path": "url(#clip-brooklyn-inset)" });
    (boroughs.Brooklyn || []).forEach((ring) => {
      bkG.appendChild(
        svgEl("path", {
          d: ringToPath(ring, projBk),
          class: "map-borough is-brooklyn-inset",
        })
      );
    });
    const b41 = corridorsBySlug.get("b41_flatbush");
    if (b41) {
      const g = svgEl("g", {
        class: "map-corridor-group",
        "data-map-group": b41.design_group,
        "data-map-slug": b41.slug,
      });
      const d = lineToPath(b41.line_wgs84, projBk);
      g.appendChild(svgEl("path", { d, class: "map-corridor-outline", "stroke-width": 8.5 }));
      g.appendChild(
        svgEl("path", {
          d,
          class: "map-corridor-line",
          stroke: colorForGroup(b41.design_group),
          "stroke-width": 5.5,
        })
      );
      const hit = svgEl("path", { d, class: "map-corridor-hit", tabindex: "0", role: "button", "aria-label": "Flatbush Ave B41 benchmark (+35.0%)" });
      bindMapTooltip(hit, {
        title: "Flatbush Ave (Brooklyn)",
        line1: "B41 · Center lane benchmark",
        line2: `${b41.mph_pre.toFixed(1)} → ${b41.mph_post.toFixed(1)} mph (+35.0%)`,
      });
      hit.addEventListener("click", () => selectCorridor(b41.slug));
      hit.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          selectCorridor(b41.slug);
        }
      });
      g.appendChild(hit);
      bkG.appendChild(g);

      const [lx, ly] = projBk(-73.974, 40.669);
      const lb = svgEl("text", { x: lx.toFixed(1), y: ly.toFixed(1), class: "map-label" });
      lb.textContent = "B41 (+35%)";
      bkG.appendChild(lb);
    }
    svg.appendChild(bkG);

    updateMapSelection();
  }

  function bindMapTooltip(el, info) {
    const tip = document.getElementById("map-tooltip");
    const stage = el.closest(".svg-map-stage") || document.querySelector(".svg-map-stage");
    if (!tip || !stage) return;

    const show = (e) => {
      tip.innerHTML = `<strong>${esc(info.title)}</strong>${esc(info.line1)}<br>${esc(info.line2)}`;
      tip.hidden = false;
      const rect = stage.getBoundingClientRect();
      let x = (e.clientX ? e.clientX - rect.left : rect.width / 2) + 12;
      let y = (e.clientY ? e.clientY - rect.top : rect.height / 2) - 18;
      if (x + 230 > rect.width) x = rect.width - 236;
      if (x < 6) x = 6;
      if (y < 6) y = 6;
      tip.style.left = `${x}px`;
      tip.style.top = `${y}px`;
    };
    const hide = () => {
      tip.hidden = true;
    };
    el.addEventListener("pointerenter", show);
    el.addEventListener("pointermove", show);
    el.addEventListener("pointerleave", hide);
    el.addEventListener("blur", hide);
  }

  function updateMapSelection() {
    document.querySelectorAll("#corridor-svg-map .map-corridor-group").forEach((g) => {
      const grp = g.getAttribute("data-map-group");
      const slug = g.getAttribute("data-map-slug");
      const upId = g.getAttribute("data-map-upcoming");
      const matchesFilter = state.mapFilter === "all" || grp === state.mapFilter;
      g.classList.toggle("is-dimmed", !matchesFilter);
      const isSelected =
        (slug && slug === state.selectedCorridorSlug) ||
        (upId && upId === state.selectedUpcomingId);
      g.classList.toggle("is-selected", Boolean(isSelected));
    });
  }

  function renderMapInspector() {
    const el = document.getElementById("map-inspector");
    if (!el) return;

    if (state.selectedUpcomingId && upcomingById.has(state.selectedUpcomingId)) {
      const u = upcomingById.get(state.selectedUpcomingId);
      el.innerHTML = `
        <p class="inspector-kicker">Upcoming Bottleneck</p>
        <h3 class="inspector-title">${esc(u.name)}</h3>
        <p class="inspector-sub">${esc(u.neighborhoods)} &middot; ${esc(u.routes.join(", "))}</p>
        <div class="inspector-stats">
          <div class="inspector-stat">
            <span>Slowest segment</span>
            <strong style="color:var(--bad)">${u.slowest_mph.toFixed(1)} mph</strong>
          </div>
          <div class="inspector-stat">
            <span>Weekday taps</span>
            <strong>${fmtInt(u.weekday_taps)}</strong>
          </div>
        </div>
        <p class="inspector-text"><strong>${esc(u.status)}.</strong> ${esc(u.plain_why)}</p>
        <button type="button" class="btn-primary" id="inspector-jump-btn">View route status above &uarr;</button>
      `;
      el.querySelector("#inspector-jump-btn").addEventListener("click", () => {
        document.getElementById("commuter-result")?.scrollIntoView({ behavior: "smooth", block: "start" });
      });
      return;
    }

    const c = corridorsBySlug.get(state.selectedCorridorSlug) || DATA.corridors[0];
    const tone = toneForGroup(c.design_group);
    el.innerHTML = `
      <p class="inspector-kicker">${esc(c.design_plain)} &middot; ${esc(c.borough)}</p>
      <h3 class="inspector-title">${esc(c.title)}</h3>
      <p class="inspector-sub">${esc(c.neighborhoods)} &middot; ${esc(c.route_display)}</p>
      <div class="inspector-stats">
        <div class="inspector-stat">
          <span>Speed change</span>
          <strong style="color:var(--${tone})">${fmtSignedPct(c.pct_faster)}</strong>
        </div>
        <div class="inspector-stat">
          <span>Before &rarr; After</span>
          <strong>${c.mph_pre.toFixed(1)} &rarr; ${c.mph_post.toFixed(1)} mph</strong>
        </div>
        <div class="inspector-stat">
          <span>Time saved</span>
          <strong>${esc(fmtMin(c.minutes_saved))}</strong>
        </div>
        <div class="inspector-stat">
          <span>Stuck (&gt;${c.threshold_min}m)</span>
          <strong>${esc(c.stuck_pre_ratio.replace(" buses", ""))} &rarr; ${esc(c.stuck_post_ratio.replace(" buses", ""))}</strong>
        </div>
      </div>
      <div class="inspector-thumbs">
        <img src="${esc(c.poster1_rel)}" alt="${esc(c.title)} 3D street preview" loading="lazy">
        <img src="${esc(c.poster2_rel)}" alt="${esc(c.title)} trip trajectory preview" loading="lazy">
      </div>
      <p class="inspector-text">${esc(c.verdict_headline)}</p>
      <button type="button" class="btn-primary" id="inspector-jump-btn">Open full card &amp; 2400&times;3000 posters &uarr;</button>
    `;
    el.querySelector("#inspector-jump-btn").addEventListener("click", () => {
      document.getElementById("commuter-result")?.scrollIntoView({ behavior: "smooth", block: "start" });
    });
  }

  function initMapControls() {
    document.querySelectorAll("[data-map-mode]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const mode = btn.getAttribute("data-map-mode");
        state.mapMode = mode;
        document.querySelectorAll("[data-map-mode]").forEach((b) => {
          const act = b === btn;
          b.classList.toggle("is-active", act);
          b.setAttribute("aria-selected", String(act));
        });
        const inter = document.getElementById("interactive-map-view");
        const prt = document.getElementById("print-map-view");
        if (inter && prt) {
          inter.hidden = mode !== "interactive";
          prt.hidden = mode !== "print";
        }
      });
    });

    document.querySelectorAll("[data-map-filter]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.mapFilter = btn.getAttribute("data-map-filter");
        document.querySelectorAll("[data-map-filter]").forEach((b) => {
          b.classList.toggle("is-active", b === btn);
        });
        updateMapSelection();
      });
    });
  }

  /* -------------------- GALLERY (ALL 13 CORRIDORS) -------------------- */
  function getFilteredSortedCorridors() {
    const list = DATA.corridors.filter((c) => {
      if (state.galleryFilter === "all") return true;
      return c.design_group === state.galleryFilter;
    });
    const key = state.gallerySort;
    return list.sort((a, b) => {
      if (key === "minutes") return b.minutes_saved - a.minutes_saved;
      if (key === "stuck") return (b.stuck_pre_pct - b.stuck_post_pct) - (a.stuck_pre_pct - a.stuck_post_pct);
      if (key === "date") return b.launch_date.localeCompare(a.launch_date);
      return b.pct_faster - a.pct_faster;
    });
  }

  function renderGallery() {
    const grid = document.getElementById("gallery-grid");
    if (!grid) return;
    const list = getFilteredSortedCorridors();

    grid.innerHTML = list
      .map((c) => {
        const tone = toneForGroup(c.design_group);
        const showCaveat = c.early_read || c.slug === "bx6_161st_st";
        return `
          <article class="corridor-card">
            <div class="card-thumbs">
              <button type="button" class="poster-zoom-btn" data-lb-corridor="${esc(c.slug)}" data-lb-kind="1" aria-label="Zoom into ${esc(c.title)} Poster 1">
                <img class="poster-img" src="${esc(c.poster1_rel)}" alt="${esc(c.title)} 3D street geometry poster" loading="lazy" decoding="async">
                <span class="zoom-hint" aria-hidden="true">3D view</span>
              </button>
              <button type="button" class="poster-zoom-btn" data-lb-corridor="${esc(c.slug)}" data-lb-kind="2" aria-label="Zoom into ${esc(c.title)} Poster 2">
                <img class="poster-img" src="${esc(c.poster2_rel)}" alt="${esc(c.title)} bus trips trajectory poster" loading="lazy" decoding="async">
                <span class="zoom-hint" aria-hidden="true">Trips</span>
              </button>
            </div>
            <div class="card-body">
              <div class="card-badges">
                <span class="badge ${badgeClass(c.design_badge_tone)}">${esc(c.design_short)}</span>
                <span class="badge ${badgeClass(tone)}">${fmtSignedPct(c.pct_faster)}</span>
                <span class="badge badge-neutral">${esc(c.route_display)}</span>
              </div>
              <h3 class="card-title">${esc(c.title)}</h3>
              <p class="card-meta">${esc(c.neighborhoods)} &middot; Launched ${esc(c.launch_pretty)}</p>
              <p class="card-verdict">${esc(c.verdict_headline)}</p>
              <div class="card-metrics">
                <div class="card-metric">
                  <span>Speed</span>
                  <strong class="tone-${tone}">${c.mph_pre.toFixed(1)} &rarr; ${c.mph_post.toFixed(1)}</strong>
                </div>
                <div class="card-metric">
                  <span>Per ride</span>
                  <strong>${esc(fmtMin(c.minutes_saved).replace(" saved", ""))}</strong>
                </div>
                <div class="card-metric">
                  <span>Stuck &gt;${c.threshold_min}m</span>
                  <strong>${c.stuck_pre_pct.toFixed(0)}% &rarr; ${c.stuck_post_pct.toFixed(0)}%</strong>
                </div>
              </div>
              ${showCaveat ? `<p class="card-caveat"><strong>Note:</strong> ${esc(c.caveat)}</p>` : ""}
              <div class="card-actions">
                <button type="button" class="btn-secondary" data-inspect-slug="${esc(c.slug)}">Inspect Full Story</button>
                <button type="button" class="btn-secondary" data-lb-corridor="${esc(c.slug)}" data-lb-kind="1">Enlarge Posters</button>
              </div>
            </div>
          </article>
        `;
      })
      .join("");

    grid.querySelectorAll("[data-lb-corridor]").forEach((btn) => {
      btn.addEventListener("click", () => {
        openCorridorLightbox(btn.getAttribute("data-lb-corridor"), Number(btn.getAttribute("data-lb-kind")));
      });
    });
    grid.querySelectorAll("[data-inspect-slug]").forEach((btn) => {
      btn.addEventListener("click", () => {
        selectCorridor(btn.getAttribute("data-inspect-slug"), { scrollToResult: true });
      });
    });
  }

  function initGalleryControls() {
    document.querySelectorAll("#gallery-filters [data-filter]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.galleryFilter = btn.getAttribute("data-filter");
        document.querySelectorAll("#gallery-filters [data-filter]").forEach((b) => {
          b.classList.toggle("is-active", b === btn);
        });
        renderGallery();
      });
    });

    const sortEl = document.getElementById("gallery-sort");
    if (sortEl) {
      sortEl.addEventListener("change", () => {
        state.gallerySort = sortEl.value;
        renderGallery();
      });
    }
  }

  /* -------------------- CAMERAS, LIGHTS & UPCOMING -------------------- */
  function renderCamerasAndLights() {
    const ace = DATA.ace;
    const tsp = DATA.tsp;
    const aceEl = document.getElementById("ace-summary-card");
    const tspEl = document.getElementById("tsp-summary-card");

    if (aceEl) {
      const tot = ace.total_violations || 1;
      const pDouble = ((ace.double_parked / tot) * 100).toFixed(1);
      const pStop = ((ace.bus_stop / tot) * 100).toFixed(1);
      const pLane = ((ace.bus_lane / tot) * 100).toFixed(1);

      aceEl.innerHTML = `
        <p class="evidence-kicker">ACE / ABLE Automated Bus Cameras</p>
        <p class="evidence-big">${fmtInt(ace.tickets_issued)} tickets</p>
        <p class="evidence-lead">Issued out of <strong>${fmtInt(ace.total_violations)}</strong> violations logged across <strong>${ace.unique_routes}</strong> Bronx routes.</p>

        <div class="stacked-bar" role="img" aria-label="Violation share: ${pDouble}% double-parked, ${pStop}% bus stop, ${pLane}% bus lane">
          <span class="stacked-seg-1" style="width:${pDouble}%"></span>
          <span class="stacked-seg-2" style="width:${pStop}%"></span>
          <span class="stacked-seg-3" style="width:${pLane}%"></span>
        </div>
        <div class="stacked-legend">
          <span><i class="swatch" style="background:#1E3A5F"></i>Double-parked (${fmtInt(ace.double_parked)})</span>
          <span><i class="swatch" style="background:#B45309"></i>Bus stop (${fmtInt(ace.bus_stop)})</span>
          <span><i class="swatch" style="background:#B9382C"></i>Bus lane (${fmtInt(ace.bus_lane)})</span>
        </div>

        <div class="evidence-stat-row">
          <div class="evidence-stat">
            <span>Clean ACE-only median (n&nbsp;=&nbsp;${ace.clean_n})</span>
            <strong>${fmtSignedPct(ace.clean_median_yoy_pct)}</strong>
          </div>
          <div class="evidence-stat">
            <span>vs. Bronx baseline</span>
            <strong>${fmtSignedPp(ace.clean_median_excess_pp)}</strong>
          </div>
        </div>

        <p class="evidence-body">
          More than half of camera violations are double-parked cars&mdash;meaning drivers still squeeze into the street whenever curb space stays wide open. Cameras can reinforce a well-designed lane, but ticketing alone did not speed up Bronx buses.
        </p>
      `;
    }

    if (tspEl) {
      tspEl.innerHTML = `
        <p class="evidence-kicker">TSP Smart Traffic Lights</p>
        <p class="evidence-big">${tsp.unique_corridors} corridors</p>
        <p class="evidence-lead"><strong>${tsp.eval_events}</strong> deployment &amp; adjustment events evaluated across the Bronx.</p>

        <div class="evidence-stat-row">
          <div class="evidence-stat">
            <span>Clean TSP-only median (n&nbsp;=&nbsp;${tsp.clean_n})</span>
            <strong>${fmtSignedPct(tsp.clean_median_yoy_pct)}</strong>
          </div>
          <div class="evidence-stat">
            <span>vs. Bronx baseline</span>
            <strong>${fmtSignedPp(tsp.clean_median_excess_pp)}</strong>
          </div>
        </div>

        <div class="evidence-stat-row">
          <div class="evidence-stat">
            <span>Isolated TSP-only ladder tier (n&nbsp;=&nbsp;9)</span>
            <strong>&minus;2.5%</strong>
          </div>
          <div class="evidence-stat">
            <span>vs. Bronx baseline</span>
            <strong>&minus;0.83 pp</strong>
          </div>
        </div>

        <p class="evidence-body">
          Holding a green light a few seconds longer helps a bus that can actually reach the intersection. When queues of cars and delivery trucks block the block ahead of the signal, smart lights cannot move a trapped bus through bumper-to-bumper traffic.
        </p>
      `;
    }

    // 4 Upcoming crawling bottlenecks
    const upGrid = document.getElementById("upcoming-grid");
    if (upGrid) {
      const maxMph = 7.5;
      const walkTick = ((WALK_MPH / maxMph) * 100).toFixed(1);
      upGrid.innerHTML = DATA.upcoming
        .map((u) => {
          const fillW = Math.min(100, (u.slowest_mph / maxMph) * 100).toFixed(1);
          return `
            <article class="upcoming-card">
              <div class="upcoming-top">
                <span class="badge badge-navy">${esc(u.status)}</span>
                <span class="badge badge-neutral">${fmtInt(u.weekday_taps)} weekday taps</span>
              </div>
              <h4>${esc(u.name)}</h4>
              <p class="upcoming-hoods">${esc(u.neighborhoods)} &middot; ${esc(u.routes.join(" / "))}</p>
              <div class="upcoming-meter">
                <div class="upcoming-meter-head">
                  <span>Slowest segment (vs. ${WALK_MPH} mph walk line)</span>
                  <strong>${u.slowest_mph.toFixed(1)} mph</strong>
                </div>
                <div class="upcoming-bar-track">
                  <div class="upcoming-bar-fill" style="width:${fillW}%"></div>
                  <span class="upcoming-walk-tick" style="left:${walkTick}%" title="Brisk walk (${WALK_MPH} mph)"></span>
                </div>
                <p class="upcoming-where">${esc(u.slowest_where)}</p>
              </div>
              <p class="upcoming-why">${esc(u.plain_why)}</p>
            </article>
          `;
        })
        .join("");
    }
  }

  /* -------------------- TECHNICAL APPENDIX TABLES -------------------- */
  function sortArray(arr, col, dir) {
    const mult = dir === "asc" ? 1 : -1;
    return [...arr].sort((a, b) => {
      let va = col === "stuck_drop" ? (a.stuck_pre_pct - a.stuck_post_pct) : a[col];
      let vb = col === "stuck_drop" ? (b.stuck_pre_pct - b.stuck_post_pct) : b[col];
      if (va === null || va === undefined) return 1;
      if (vb === null || vb === undefined) return -1;
      if (typeof va === "boolean") return (va === vb ? 0 : va ? -1 : 1) * mult;
      if (typeof va === "number" && typeof vb === "number") return (va - vb) * mult;
      return String(va).localeCompare(String(vb)) * mult;
    });
  }

  function updateSortHeaders(tableId, sortCol, sortDir) {
    document.querySelectorAll(`#${tableId} thead th[data-sort-col]`).forEach((th) => {
      const col = th.getAttribute("data-sort-col");
      if (col === sortCol) th.setAttribute("aria-sort", sortDir === "desc" ? "descending" : "ascending");
      else th.removeAttribute("aria-sort");
      th.classList.toggle("is-sorted", col === sortCol);
      th.classList.toggle("desc", col === sortCol && sortDir === "desc");
    });
  }

  function renderMethodsSources() {
    const ul = document.getElementById("methods-sources-list");
    if (!ul) return;
    const s = DATA.stats;
    ul.innerHTML = `
      <li><strong>Bus GPS pings:</strong> ${esc(s.total_gps_pings)} MTA Bus Time observations across ${s.corridors_analyzed} analyzed corridors (${s.bronx_corridors} Bronx + 1 Brooklyn benchmark).</li>
      <li><strong>3D buildings:</strong> ${fmtInt(s.total_buildings_3d)} NYC Open Data 3D Building Footprints (dataset <code>5zhs-2jue</code>) used to extrude exact streetscapes in Poster 1.</li>
      <li><strong>Monthly route speeds:</strong> ${s.months_mta_speeds} months of MTA Bus Route Segment / Monthly Speed data used for ACE, TSP, and 2026 baseline profiles.</li>
      <li><strong>ACE / ABLE cameras:</strong> ${fmtInt(s.ace_total_violations)} violation records (${fmtInt(s.ace_tickets_issued)} tickets issued) across ${s.ace_unique_routes} Bronx routes.</li>
      <li><strong>TSP smart lights:</strong> ${s.tsp_unique_corridors} unique Bronx corridors (${DATA.tsp.eval_events} evaluation events).</li>
      <li><strong>Borough polygons:</strong> ${esc(DATA.map.boroughs.source || "NYC Borough Boundaries")}.</li>
    `;
  }

  function renderCorridorTable() {
    const tbody = document.querySelector("#corridor-table tbody");
    if (!tbody) return;
    const q = state.corridorTable.query.trim().toLowerCase();
    const filtered = DATA.corridors.filter((c) => {
      if (!q) return true;
      return `${c.title} ${c.routes.join(" ")} ${c.design_short} ${c.borough}`.toLowerCase().includes(q);
    });
    const sorted = sortArray(filtered, state.corridorTable.sortCol, state.corridorTable.sortDir);
    updateSortHeaders("corridor-table", state.corridorTable.sortCol, state.corridorTable.sortDir);

    tbody.innerHTML = sorted
      .map((c) => {
        const cls = toneForGroup(c.design_group);
        const dirTxt =
          c.rev_pct_faster === null || c.rev_pct_faster === undefined
            ? `${fmtSignedPct(c.fwd_pct_faster)} (1-way)`
            : `${fmtSignedPct(c.fwd_pct_faster)} / ${fmtSignedPct(c.rev_pct_faster)}`;
        return `
          <tr>
            <td><strong>${esc(c.title)}</strong>${c.early_read ? ' <span class="badge badge-mid">Early</span>' : ""}</td>
            <td>${esc(c.design_short)}</td>
            <td>${esc(c.launch_date)}</td>
            <td class="num">${c.length_mi.toFixed(2)}</td>
            <td class="num">${c.mph_pre.toFixed(2)}</td>
            <td class="num">${c.mph_post.toFixed(2)}</td>
            <td class="num cell-${cls}">${fmtSignedPct(c.pct_faster)}</td>
            <td class="num">${c.minutes_saved >= 0 ? "+" : "−"}${Math.abs(c.minutes_saved).toFixed(2)}</td>
            <td class="num">${c.stuck_pre_pct.toFixed(0)}% &rarr; ${c.stuck_post_pct.toFixed(0)}%</td>
            <td class="num">${esc(dirTxt)}</td>
          </tr>
        `;
      })
      .join("");
  }

  function renderAceTable() {
    const tbody = document.querySelector("#ace-table tbody");
    if (!tbody) return;
    const q = state.aceTable.query.trim().toLowerCase();
    const filtered = DATA.ace.rows.filter((r) => {
      if (state.aceTable.cleanOnly && !r.clean_only) return false;
      if (!q) return true;
      return `${r.route} ${r.program} ${r.status}`.toLowerCase().includes(q);
    });
    const sorted = sortArray(filtered, state.aceTable.sortCol, state.aceTable.sortDir);
    updateSortHeaders("ace-table", state.aceTable.sortCol, state.aceTable.sortDir);

    tbody.innerHTML = sorted
      .map((r) => {
        const yoyCls = r.yoy_pct === null ? "" : r.yoy_pct > 0 ? "cell-good" : "cell-bad";
        const exCls = r.excess_pp === null ? "" : r.excess_pp > 0 ? "cell-good" : "cell-bad";
        return `
          <tr>
            <td><strong>${esc(r.route)}</strong></td>
            <td>${esc(r.program)}</td>
            <td>${esc(r.date)}</td>
            <td class="num">${fmtInt(r.tickets)}</td>
            <td class="num ${yoyCls}">${fmtSignedPct(r.yoy_pct)}</td>
            <td class="num ${exCls}">${fmtSignedPp(r.excess_pp, 1)}</td>
            <td>${r.clean_only ? "Yes" : "No"}</td>
            <td>${esc(r.status.replace(/_/g, " "))}</td>
          </tr>
        `;
      })
      .join("");
  }

  function renderTspTable() {
    const tbody = document.querySelector("#tsp-table tbody");
    if (!tbody) return;
    const q = state.tspTable.query.trim().toLowerCase();
    const filtered = DATA.tsp.rows.filter((r) => {
      if (state.tspTable.cleanOnly && !r.clean_only) return false;
      if (!q) return true;
      return `${r.routes} ${r.corridor} ${r.event_type}`.toLowerCase().includes(q);
    });
    const sorted = sortArray(filtered, state.tspTable.sortCol, state.tspTable.sortDir);
    updateSortHeaders("tsp-table", state.tspTable.sortCol, state.tspTable.sortDir);

    tbody.innerHTML = sorted
      .map((r) => {
        const yoyCls = r.yoy_pct === null ? "" : r.yoy_pct > 0 ? "cell-good" : "cell-bad";
        const exCls = r.excess_pp === null ? "" : r.excess_pp > 0 ? "cell-good" : "cell-bad";
        return `
          <tr>
            <td><strong>${esc(r.routes)}</strong></td>
            <td>${esc(r.corridor)}</td>
            <td>${esc(r.event_type.replace(/_/g, " "))}</td>
            <td>${esc(r.date)}</td>
            <td class="num ${yoyCls}">${fmtSignedPct(r.yoy_pct)}</td>
            <td class="num ${exCls}">${fmtSignedPp(r.excess_pp, 1)}</td>
            <td>${r.clean_only ? "Yes" : "No"}</td>
          </tr>
        `;
      })
      .join("");
  }

  function initTables() {
    const bindSort = (tableId, tableState, renderFn) => {
      document.querySelectorAll(`#${tableId} thead th[data-sort-col]`).forEach((th) => {
        const button = document.createElement("button");
        button.type = "button";
        button.className = "sort-heading";
        button.textContent = th.textContent;
        th.replaceChildren(button);
        th.addEventListener("click", () => {
          const col = th.getAttribute("data-sort-col");
          if (tableState.sortCol === col) {
            tableState.sortDir = tableState.sortDir === "asc" ? "desc" : "asc";
          } else {
            tableState.sortCol = col;
            tableState.sortDir = col === "title" || col === "route" || col === "routes" || col === "corridor" ? "asc" : "desc";
          }
          renderFn();
        });
      });
    };

    bindSort("corridor-table", state.corridorTable, renderCorridorTable);
    bindSort("ace-table", state.aceTable, renderAceTable);
    bindSort("tsp-table", state.tspTable, renderTspTable);

    document.getElementById("corridor-table-search")?.addEventListener("input", (e) => {
      state.corridorTable.query = e.target.value;
      renderCorridorTable();
    });
    document.getElementById("ace-table-search")?.addEventListener("input", (e) => {
      state.aceTable.query = e.target.value;
      renderAceTable();
    });
    document.getElementById("ace-clean-only")?.addEventListener("change", (e) => {
      state.aceTable.cleanOnly = e.target.checked;
      renderAceTable();
    });
    document.getElementById("tsp-table-search")?.addEventListener("input", (e) => {
      state.tspTable.query = e.target.value;
      renderTspTable();
    });
    document.getElementById("tsp-clean-only")?.addEventListener("change", (e) => {
      state.tspTable.cleanOnly = e.target.checked;
      renderTspTable();
    });

    renderMethodsSources();
    renderCorridorTable();
    renderAceTable();
    renderTspTable();
  }

  /* -------------------- LIGHTBOX -------------------- */
  function buildAllPosterDeck() {
    const deck = [];
    DATA.corridors.forEach((c) => {
      deck.push({
        slug: c.slug,
        kind: 1,
        src: c.poster1_rel,
        title: `${c.title} — 3D Street View`,
        caption: `${c.design_plain} · ${c.mph_pre.toFixed(1)} → ${c.mph_post.toFixed(1)} mph (${fmtSignedPct(c.pct_faster)}) · 2400×3000 PNG`,
      });
      deck.push({
        slug: c.slug,
        kind: 2,
        src: c.poster2_rel,
        title: `${c.title} — Real Bus Trips`,
        caption: `${fmtInt(c.trips_pre)} before (${c.marey_before_label}) vs. ${fmtInt(c.trips_post)} after (${c.marey_after_label}) · 2400×3000 PNG`,
      });
    });
    return deck;
  }

  function openCorridorLightbox(slug, kind) {
    const deck = buildAllPosterDeck();
    const idx = Math.max(0, deck.findIndex((item) => item.slug === slug && item.kind === kind));
    openLightbox(deck, idx);
  }

  function openLightbox(items, startIndex = 0) {
    const lb = document.getElementById("lightbox");
    if (!lb || !items.length) return;
    state.lastFocused = document.activeElement;
    state.lightboxItems = items;
    state.lightboxIndex = startIndex;
    updateLightboxSlide();
    lb.hidden = false;
    document.body.classList.add("has-lightbox");
    document.getElementById("lightbox-close")?.focus();
  }

  function updateLightboxSlide() {
    const item = state.lightboxItems[state.lightboxIndex];
    if (!item) return;
    const img = document.getElementById("lightbox-img");
    const title = document.getElementById("lightbox-title");
    const caption = document.getElementById("lightbox-caption");
    const dl = document.getElementById("lightbox-download");
    const prev = document.getElementById("lightbox-prev");
    const next = document.getElementById("lightbox-next");

    if (img) {
      img.src = item.src;
      img.alt = item.title;
    }
    if (title) title.textContent = item.title;
    if (caption) {
      const pos = state.lightboxItems.length > 1 ? ` (${state.lightboxIndex + 1} / ${state.lightboxItems.length})` : "";
      caption.textContent = `${item.caption || ""}${pos}`;
    }
    if (dl) {
      dl.href = item.src;
      dl.setAttribute("download", item.src.split("/").pop());
    }
    if (prev) prev.disabled = state.lightboxItems.length <= 1;
    if (next) next.disabled = state.lightboxItems.length <= 1;
  }

  function stepLightbox(delta) {
    if (state.lightboxItems.length <= 1) return;
    state.lightboxIndex =
      (state.lightboxIndex + delta + state.lightboxItems.length) % state.lightboxItems.length;
    updateLightboxSlide();
  }

  function closeLightbox() {
    const lb = document.getElementById("lightbox");
    if (!lb || lb.hidden) return;
    lb.hidden = true;
    document.body.classList.remove("has-lightbox");
    if (state.lastFocused && typeof state.lastFocused.focus === "function") {
      state.lastFocused.focus();
    }
  }

  function initLightbox() {
    document.querySelectorAll("[data-lightbox-close]").forEach((el) => {
      el.addEventListener("click", closeLightbox);
    });
    document.getElementById("lightbox-prev")?.addEventListener("click", () => stepLightbox(-1));
    document.getElementById("lightbox-next")?.addEventListener("click", () => stepLightbox(1));

    // Explainer zoom buttons
    document.querySelectorAll("[data-zoom-src]").forEach((btn) => {
      btn.addEventListener("click", () => {
        openLightbox(
          [
            {
              src: btn.getAttribute("data-zoom-src"),
              title: btn.getAttribute("data-zoom-title") || "Illustration",
              caption: btn.getAttribute("data-zoom-caption") || "",
            },
          ],
          0
        );
      });
    });

    document.addEventListener("keydown", (e) => {
      const lb = document.getElementById("lightbox");
      if (!lb || lb.hidden) return;
      if (e.key === "Tab") {
        const controls = lb.querySelectorAll("button:not(:disabled), a[href]");
        const first = controls[0];
        const last = controls[controls.length - 1];
        if (e.shiftKey && document.activeElement === first) {
          e.preventDefault();
          last.focus();
        } else if (!e.shiftKey && document.activeElement === last) {
          e.preventDefault();
          first.focus();
        }
      } else if (e.key === "Escape") closeLightbox();
      else if (e.key === "ArrowLeft") stepLightbox(-1);
      else if (e.key === "ArrowRight") stepLightbox(1);
    });
  }

  /* -------------------- BOOT -------------------- */
  function init() {
    renderWalkBars();
    initWalkModeToggle();
    renderGradient();
    renderRouteControls();
    renderCommuterResult();
    renderGlossary();
    wireImageFallbacks();
    renderMap();
    renderMapInspector();
    initMapControls();
    renderGallery();
    initGalleryControls();
    renderCamerasAndLights();
    initTables();
    initLightbox();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
