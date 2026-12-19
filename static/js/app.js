/* ==========================================================================
   书脉 · BookPulse — Client Runtime Helpers
   Theme toggle, ECharts live theming, quick search, count-up, SQL highlight,
   copy buttons, gallery/table toggle, deterministic clothbound spine tones.
   ========================================================================== */
(function () {
    "use strict";

    const THEME_KEY = "bp-theme";
    const VIEW_KEY = "bp-book-view";
    const prefersReducedMotion =
        window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    const chartRegistry = [];

    function getCurrentTheme() {
        const attr = document.documentElement.getAttribute("data-bs-theme");
        return attr === "dark" ? "dark" : "light";
    }

    function getChartTheme() {
        const isDark = getCurrentTheme() === "dark";
        return {
            isDark: isDark,
            text: isDark ? "#E2E8F0" : "#1E293B",
            muted: isDark ? "#94A3B8" : "#64748B",
            axisLine: isDark ? "rgba(255,255,255,0.14)" : "rgba(15,23,42,0.12)",
            splitLine: isDark ? "rgba(255,255,255,0.07)" : "rgba(15,23,42,0.06)",
            tooltipBg: isDark ? "rgba(19, 26, 38, 0.96)" : "rgba(255, 255, 255, 0.97)",
            tooltipBorder: isDark ? "rgba(255,255,255,0.14)" : "rgba(15,23,42,0.10)",
            tooltipText: isDark ? "#F1F5F9" : "#0F172A",
            cardBg: isDark ? "#131A26" : "#FFFFFF",
            platforms: {
                dangdang: isDark ? "#FB7A5A" : "#E04F33",
                douban: isDark ? "#34D399" : "#0E8A5F",
                weread: isDark ? "#60A5FA" : "#2563EB"
            },
            palette: isDark
                ? ["#60A5FA", "#38BDF8", "#34D399", "#FBBF24", "#FB7A5A"]
                : ["#1E40AF", "#3B82F6", "#0E8A5F", "#D97706", "#E04F33"]
        };
    }

    function registerChart(el, buildOptionFn) {
        if (!el || typeof window.echarts === "undefined" || typeof buildOptionFn !== "function") {
            return null;
        }
        const chart = window.echarts.init(el);
        const entry = { el: el, chart: chart, buildOption: buildOptionFn };
        chart.setOption(buildOptionFn(getChartTheme()), true);
        chartRegistry.push(entry);

        if (typeof window.ResizeObserver !== "undefined") {
            const ro = new ResizeObserver(function () {
                chart.resize();
            });
            ro.observe(el);
        }
        return chart;
    }

    function refreshAllCharts() {
        const theme = getChartTheme();
        chartRegistry.forEach(function (entry) {
            entry.chart.setOption(entry.buildOption(theme), true);
            entry.chart.resize();
        });
    }

    function applyTheme(theme) {
        const next = theme === "dark" ? "dark" : "light";
        document.documentElement.setAttribute("data-bs-theme", next);
        try {
            localStorage.setItem(THEME_KEY, next);
        } catch (err) {
            // ignore storage errors
        }
        const toggleBtn = document.getElementById("themeToggleBtn");
        if (toggleBtn) {
            toggleBtn.setAttribute("aria-pressed", next === "dark" ? "true" : "false");
            toggleBtn.setAttribute(
                "title",
                next === "dark" ? "切换为暖白日间模式" : "切换为深夜书房模式"
            );
        }
        refreshAllCharts();
        window.dispatchEvent(new CustomEvent("bp:themechange", { detail: { theme: next } }));
    }

    function initThemeToggle() {
        const toggleBtn = document.getElementById("themeToggleBtn");
        if (!toggleBtn) return;
        const cur = getCurrentTheme();
        toggleBtn.setAttribute("aria-pressed", cur === "dark" ? "true" : "false");
        toggleBtn.addEventListener("click", function () {
            applyTheme(getCurrentTheme() === "dark" ? "light" : "dark");
        });
    }

    function initScrollChrome() {
        const progressBar = document.querySelector(".bp-scroll-progress");
        const backBtn = document.getElementById("backToTopBtn");
        if (!progressBar && !backBtn) return;

        function onScroll() {
            const scrollTop = window.scrollY || document.documentElement.scrollTop || 0;
            if (progressBar) {
                const max = document.documentElement.scrollHeight - window.innerHeight;
                const pct = max > 0 ? Math.min(100, Math.max(0, (scrollTop / max) * 100)) : 0;
                progressBar.style.width = pct.toFixed(1) + "%";
            }
            if (backBtn) {
                if (scrollTop > 320) {
                    backBtn.classList.add("is-visible");
                } else {
                    backBtn.classList.remove("is-visible");
                }
            }
        }

        window.addEventListener("scroll", onScroll, { passive: true });
        onScroll();

        if (backBtn) {
            backBtn.addEventListener("click", function () {
                window.scrollTo({ top: 0, behavior: prefersReducedMotion ? "auto" : "smooth" });
            });
        }
    }

    function initQuickSearchShortcut() {
        const input = document.getElementById("globalSearchInput") || document.getElementById("q");
        if (!input) return;

        document.addEventListener("keydown", function (e) {
            const tag = (e.target && e.target.tagName ? e.target.tagName : "").toLowerCase();
            const isTyping =
                tag === "input" ||
                tag === "textarea" ||
                tag === "select" ||
                (e.target && e.target.isContentEditable);

            if ((e.key === "/" && !isTyping) || ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k")) {
                e.preventDefault();
                input.focus();
                input.select();
            } else if (e.key === "Escape" && document.activeElement === input) {
                input.blur();
            }
        });
    }

    function initCountUp() {
        const nodes = document.querySelectorAll("[data-countup]");
        if (!nodes.length || prefersReducedMotion) return;

        nodes.forEach(function (el) {
            const raw = el.textContent.trim();
            if (!raw || raw === "—") return;

            const match = raw.match(/^([^0-9\-]*)([0-9][0-9,]*(?:\.[0-9]+)?)(.*)$/);
            if (!match) return;

            const prefix = match[1];
            const numStr = match[2].replace(/,/g, "");
            const suffix = match[3];
            const target = parseFloat(numStr);
            if (!isFinite(target) || target === 0) return;

            const decimals = numStr.indexOf(".") >= 0 ? numStr.split(".")[1].length : 0;
            const useCommas = match[2].indexOf(",") >= 0;
            const duration = 620;
            const start = performance.now();

            function format(val) {
                let formatted = decimals > 0 ? val.toFixed(decimals) : String(Math.round(val));
                if (useCommas) {
                    const parts = formatted.split(".");
                    parts[0] = parts[0].replace(/\B(?=(\d{3})+(?!\d))/g, ",");
                    formatted = parts.join(".");
                }
                return prefix + formatted + suffix;
            }

            function step(now) {
                const t = Math.min(1, (now - start) / duration);
                const eased = 1 - Math.pow(1 - t, 3);
                el.textContent = format(target * eased);
                if (t < 1) {
                    requestAnimationFrame(step);
                } else {
                    el.textContent = raw;
                }
            }

            requestAnimationFrame(step);
        });
    }

    function escapeHtml(str) {
        return str
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;");
    }

    function highlightSqlText(raw) {
        const tokenRe =
            /('(?:[^']|'')*')|(\b\d+(?:\.\d+)?\b)|(\b(?:SELECT|DISTINCT|FROM|WHERE|AND|OR|NOT|IS|NULL|BETWEEN|AS|ORDER|BY|GROUP|HAVING|LIMIT|ASC|DESC|CASE|WHEN|THEN|ELSE|END|JOIN|LEFT|RIGHT|INNER|ON|IN|UNION|ALL|OVER|PARTITION)\b)|(\b(?:ROUND|ABS|COUNT|AVG|SUM|MIN|MAX|COALESCE|LAG|LEAD|ROW_NUMBER|RANK|DENSE_RANK|TIMESTAMPDIFF)\b)/gi;

        let out = "";
        let lastIndex = 0;
        let match;
        while ((match = tokenRe.exec(raw)) !== null) {
            out += escapeHtml(raw.slice(lastIndex, match.index));
            const tok = escapeHtml(match[0]);
            if (match[1]) {
                out += '<span class="sql-str">' + tok + "</span>";
            } else if (match[2]) {
                out += '<span class="sql-num">' + tok + "</span>";
            } else if (match[3]) {
                out += '<span class="sql-kw">' + tok + "</span>";
            } else if (match[4]) {
                out += '<span class="sql-fn">' + tok + "</span>";
            } else {
                out += tok;
            }
            lastIndex = tokenRe.lastIndex;
        }
        out += escapeHtml(raw.slice(lastIndex));
        return out;
    }

    function initSqlHighlighter() {
        document.querySelectorAll(".sql-box code").forEach(function (codeEl) {
            if (codeEl.dataset.highlighted === "1") return;
            const raw = codeEl.textContent;
            codeEl.dataset.rawSql = raw;
            codeEl.innerHTML = highlightSqlText(raw);
            codeEl.dataset.highlighted = "1";
        });
    }

    function copyText(text) {
        if (navigator.clipboard && window.isSecureContext) {
            return navigator.clipboard.writeText(text);
        }
        return new Promise(function (resolve, reject) {
            try {
                const ta = document.createElement("textarea");
                ta.value = text;
                ta.setAttribute("readonly", "");
                ta.style.position = "fixed";
                ta.style.opacity = "0";
                document.body.appendChild(ta);
                ta.select();
                document.execCommand("copy");
                document.body.removeChild(ta);
                resolve();
            } catch (err) {
                reject(err);
            }
        });
    }

    function initCopyButtons() {
        document.querySelectorAll(".js-copy-btn").forEach(function (btn) {
            btn.addEventListener("click", function () {
                let text = btn.dataset.copyText || "";
                if (!text && btn.dataset.copyTarget) {
                    const target = document.querySelector(btn.dataset.copyTarget);
                    if (target) {
                        text = target.dataset.rawSql || target.textContent.trim();
                    }
                }
                if (!text) return;

                const originalHtml = btn.innerHTML;
                copyText(text)
                    .then(function () {
                        btn.classList.add("is-copied");
                        btn.textContent = "已复制 ✓";
                        setTimeout(function () {
                            btn.classList.remove("is-copied");
                            btn.innerHTML = originalHtml;
                        }, 1600);
                    })
                    .catch(function () {
                        btn.textContent = "复制失败";
                        setTimeout(function () {
                            btn.innerHTML = originalHtml;
                        }, 1600);
                    });
            });
        });
    }

    function initSpineTones() {
        document.querySelectorAll("[data-spine-seed]").forEach(function (el) {
            const seed = el.dataset.spineSeed || "";
            let hash = 0;
            for (let i = 0; i < seed.length; i++) {
                hash = (hash * 31 + seed.charCodeAt(i)) >>> 0;
            }
            const tone = hash % 6;
            el.classList.add("spine-tone-" + tone);
        });
    }

    function initBookViewToggle() {
        const gridEl = document.getElementById("bookGridView");
        const tableEl = document.getElementById("bookTableView");
        const buttons = document.querySelectorAll("[data-book-view-btn]");
        if (!gridEl || !tableEl || !buttons.length) return;

        function setView(view) {
            const mode = view === "table" ? "table" : "grid";
            if (mode === "table") {
                gridEl.classList.add("d-none");
                tableEl.classList.remove("d-none");
            } else {
                tableEl.classList.add("d-none");
                gridEl.classList.remove("d-none");
            }
            buttons.forEach(function (btn) {
                const isActive = btn.dataset.bookViewBtn === mode;
                btn.classList.toggle("active", isActive);
                btn.setAttribute("aria-pressed", isActive ? "true" : "false");
            });
            try {
                localStorage.setItem(VIEW_KEY, mode);
            } catch (err) {
                // ignore storage errors
            }
        }

        let saved = "grid";
        try {
            saved = localStorage.getItem(VIEW_KEY) || "grid";
        } catch (err) {
            saved = "grid";
        }
        setView(saved);

        buttons.forEach(function (btn) {
            btn.addEventListener("click", function () {
                setView(btn.dataset.bookViewBtn);
            });
        });
    }

    function initSynopsisToggle() {
        const box = document.getElementById("bookSynopsis");
        const btn = document.getElementById("synopsisToggleBtn");
        if (!box || !btn) return;

        if (box.scrollHeight > 195) {
            box.classList.add("is-clamped");
            btn.classList.remove("d-none");
            btn.addEventListener("click", function () {
                const clamped = box.classList.toggle("is-clamped");
                btn.textContent = clamped ? "展开全部简介 ↓" : "收起简介 ↑";
            });
        }
    }

    function initTableSizeBars() {
        const items = document.querySelectorAll("[data-table-size-kb]");
        if (!items.length) return;

        let maxKb = 1;
        items.forEach(function (el) {
            const val = parseFloat(el.dataset.tableSizeKb) || 0;
            if (val > maxKb) maxKb = val;
        });

        items.forEach(function (el) {
            const val = parseFloat(el.dataset.tableSizeKb) || 0;
            const fill = el.querySelector(".bp-size-bar-fill");
            if (fill) {
                const pct = Math.max(val > 0 ? 4 : 0, (val / maxKb) * 100);
                fill.style.width = pct.toFixed(1) + "%";
            }
        });
    }

    window.addEventListener("resize", function () {
        chartRegistry.forEach(function (entry) {
            entry.chart.resize();
        });
    });

    window.BookPulse = {
        getCurrentTheme: getCurrentTheme,
        getChartTheme: getChartTheme,
        registerChart: registerChart,
        applyTheme: applyTheme
    };

    document.addEventListener("DOMContentLoaded", function () {
        initThemeToggle();
        initScrollChrome();
        initQuickSearchShortcut();
        initSpineTones();
        initBookViewToggle();
        initSynopsisToggle();
        initTableSizeBars();
        initSqlHighlighter();
        initCopyButtons();
        initCountUp();
    });
})();
