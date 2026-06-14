(() => {
    const legacyPage = window.location.hash.replace("#", "");
    const routes = new Set(["overview", "screener", "signals", "portfolio", "compare", "assets", "filings"]);
    if (window.location.pathname === "/" && routes.has(legacyPage)) {
      const url = new URL(window.location.href);
      url.pathname = `/${legacyPage}`;
      url.hash = "";
      window.location.replace(url.toString());
      return;
    }

    const formatInr = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 0 });
    function recalculatePortfolio() {
      const form = document.querySelector("#portfolioForm");
      if (!form) return;
      let totalValue = 0;
      let totalIncome = 0;
      form.querySelectorAll("tbody tr").forEach((row) => {
        const input = row.querySelector("input");
        const units = Number.parseFloat(input?.value || "0") || 0;
        const price = Number.parseFloat(row.dataset.price || "0") || 0;
        const dpu = Number.parseFloat(row.dataset.dpu || "0") || 0;
        const value = units * price;
        const income = units * dpu;
        totalValue += value;
        totalIncome += income;
        row.querySelector(".row-value").textContent = formatInr.format(value);
        row.querySelector(".row-income").textContent = formatInr.format(income);
      });
      document.querySelector("#portfolioValue").textContent = formatInr.format(totalValue);
      document.querySelector("#portfolioIncome").textContent = formatInr.format(totalIncome);
      document.querySelector("#portfolioYield").textContent = totalValue ? `${(totalIncome / totalValue * 100).toFixed(1)}%` : "0.0%";
    }
    document.querySelectorAll("#portfolioForm input[name^='units_']").forEach((input) => {
      input.addEventListener("input", recalculatePortfolio);
    });

    const regionLabels = {
      all: "all tracked assets",
      mumbai: "Mumbai region assets",
      bengaluru: "Bengaluru assets",
      delhi: "Delhi NCR assets",
      hyderabad: "Hyderabad assets",
      pune: "Pune assets",
    };

    function escapeHtml(value) {
      return String(value).replace(/[&<>"']/g, (char) => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;",
      })[char]);
    }

    function assetData() {
      const node = document.querySelector("#assetData");
      if (!node) return [];
      try {
        return JSON.parse(node.textContent || "[]");
      } catch {
        return [];
      }
    }

    function assetCard(asset) {
      return `<article class="asset" data-region="${escapeHtml(asset.region)}"><strong>${escapeHtml(asset.name)}</strong><div class="meta"><span>${escapeHtml(asset.ticker)}</span><span>${escapeHtml(asset.city)}</span><span>${escapeHtml(asset.size)}</span><span>${escapeHtml(asset.kind)}</span></div></article>`;
    }

    function areaValue(size) {
      return Number.parseFloat(String(size).split(" ")[0]) || 0;
    }

    function assetSummary(region, assets) {
      const visibleAssets = region === "all" ? assets : assets.filter((asset) => asset.region === region);
      const area = visibleAssets.reduce((total, asset) => total + areaValue(asset.size), 0);
      const reits = [...new Set(visibleAssets.map((asset) => asset.ticker))].sort();
      const topAssets = [...visibleAssets].sort((left, right) => areaValue(right.size) - areaValue(left.size)).slice(0, 3);
      const label = region === "all" ? "All tracked regions" : (regionLabels[region] || region).replace(" assets", "");
      return { label, count: visibleAssets.length, area, reits, topAssets };
    }

    function renderAssetSummary(region, assets) {
      const summary = assetSummary(region, assets);
      const node = document.querySelector("#assetSummary");
      if (!node) return;
      const reitText = summary.reits.length ? summary.reits.join(", ") : "No tracked REITs";
      const topRows = summary.topAssets.length
        ? summary.topAssets.map((asset) => `<li><strong>${escapeHtml(asset.name)}</strong><span>${escapeHtml(asset.ticker)} · ${escapeHtml(asset.city)} · ${escapeHtml(asset.size)}</span></li>`).join("")
        : "<li><strong>No assets</strong><span>Select another region</span></li>";
      node.innerHTML = `<p class="eyebrow">Selected region</p><h4>${escapeHtml(summary.label)}</h4><div class="summary-metrics"><div><span>Assets</span><strong>${summary.count}</strong></div><div><span>Leasable area</span><strong>${summary.area.toFixed(1)} msf</strong></div></div><p class="summary-note">${escapeHtml(reitText)}</p><ul>${topRows}</ul>`;
    }

    function setAssetRegion(region) {
      const allAssets = assetData();
      const visibleAssets = region === "all" ? allAssets : allAssets.filter((asset) => asset.region === region);
      const list = document.querySelector(".asset-list");
      if (list) {
        list.innerHTML = visibleAssets.map(assetCard).join("");
      }
      document.querySelectorAll(".map .pin").forEach((pin) => {
        pin.classList.toggle("active", pin.dataset.region === region);
      });
      document.querySelectorAll(".asset-filter").forEach((button) => {
        button.classList.toggle("active", button.dataset.region === region);
      });
      renderAssetSummary(region, allAssets);
      const status = document.querySelector("#assetFilterStatus");
      if (status) {
        status.textContent = `Showing ${regionLabels[region] || `${region} assets`}`;
      }
      const pill = document.querySelector("#assetCountPill");
      if (pill) {
        pill.textContent = `${visibleAssets.length} / ${allAssets.length} assets`;
      }
    }

    document.querySelectorAll(".map .pin, .asset-filter").forEach((control) => {
      control.addEventListener("click", (event) => {
        event.preventDefault();
        const region = control.dataset.region || "all";
        setAssetRegion(region);
        if (history.replaceState) {
          const url = new URL(window.location.href);
          if (region === "all") {
            url.searchParams.delete("asset_region");
          } else {
            url.searchParams.set("asset_region", region);
          }
          history.replaceState(null, "", url);
        }
      });
    });

    document.querySelectorAll(".compare-tab").forEach((tab) => {
      tab.addEventListener("click", () => {
        const target = tab.dataset.compareTab;
        document.querySelectorAll(".compare-tab").forEach((item) => {
          item.classList.toggle("active", item === tab);
        });
        document.querySelectorAll(".compare-panel").forEach((panel) => {
          panel.hidden = panel.dataset.comparePanel !== target;
        });
      });
    });

    window.reitRadarAppReady = true;
})();
