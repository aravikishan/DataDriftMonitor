/* ==========================================================================
   DataDriftMonitor -- Single Page Application
   ========================================================================== */

(function () {
    "use strict";

    // -----------------------------------------------------------------------
    // API helpers
    // -----------------------------------------------------------------------

    async function api(method, path, body) {
        const opts = {
            method: method,
            headers: { "Content-Type": "application/json" },
        };
        if (body) opts.body = JSON.stringify(body);
        const resp = await fetch("/api" + path, opts);
        if (!resp.ok) {
            const err = await resp.json().catch(() => ({}));
            throw new Error(err.detail || resp.statusText);
        }
        return resp.json();
    }

    function severityClass(sev) {
        return "severity severity-" + (sev || "none");
    }

    function severityColor(sev) {
        var map = { none: "#6b7280", low: "#22c55e", medium: "#f59e0b", high: "#ef4444" };
        return map[sev] || map.none;
    }

    function fmtDate(iso) {
        if (!iso) return "—";
        var d = new Date(iso);
        return d.toLocaleDateString() + " " + d.toLocaleTimeString();
    }

    function fmtNum(n, decimals) {
        if (n === null || n === undefined) return "—";
        return Number(n).toFixed(decimals !== undefined ? decimals : 4);
    }

    function escHtml(s) {
        var el = document.createElement("span");
        el.textContent = s;
        return el.innerHTML;
    }

    // -----------------------------------------------------------------------
    // Router
    // -----------------------------------------------------------------------

    var routes = {};
    var mainEl;

    function registerRoute(pattern, handler) {
        routes[pattern] = handler;
    }

    function navigateTo(hash) {
        window.location.hash = hash;
    }

    async function handleRoute() {
        var hash = window.location.hash || "#/";
        mainEl = document.getElementById("main-content");
        if (!mainEl) return;

        // Update active nav link
        document.querySelectorAll(".nav-link").forEach(function (el) {
            el.classList.remove("active");
            var route = el.getAttribute("data-route");
            if (route === "dashboard" && (hash === "#/" || hash === "#")) {
                el.classList.add("active");
            } else if (route && hash.startsWith("#/" + route)) {
                el.classList.add("active");
            }
        });

        mainEl.innerHTML = '<div class="loading-spinner">Loading...</div>';

        try {
            // Match route
            if (hash === "#/" || hash === "#" || hash === "") {
                await renderDashboard();
            } else if (hash === "#/datasets") {
                await renderDatasets();
            } else if (hash === "#/compare") {
                await renderCompare();
            } else if (hash.startsWith("#/job/")) {
                var jobId = hash.split("/")[2];
                await renderJobDetail(jobId);
            } else if (hash === "#/alerts") {
                await renderAlerts();
            } else {
                mainEl.innerHTML = '<div class="empty-state"><div class="empty-state-icon">404</div><p>Page not found</p></div>';
            }
        } catch (err) {
            mainEl.innerHTML = '<div class="empty-state"><div class="empty-state-icon">!</div><p>Error: ' + escHtml(err.message) + "</p></div>";
        }

        // Update alert badge
        updateAlertBadge();
    }

    async function updateAlertBadge() {
        try {
            var data = await api("GET", "/alerts?acknowledged=false&limit=1");
            var badge = document.getElementById("alert-badge");
            if (badge) {
                if (data.unacknowledged > 0) {
                    badge.textContent = data.unacknowledged;
                    badge.classList.remove("hidden");
                } else {
                    badge.classList.add("hidden");
                }
            }
        } catch (e) { /* ignore */ }
    }

    // -----------------------------------------------------------------------
    // Dashboard
    // -----------------------------------------------------------------------

    async function renderDashboard() {
        var health = await api("GET", "/health");
        var jobs = await api("GET", "/drift/jobs?limit=10");
        var alerts = await api("GET", "/alerts?limit=5");

        var html = '';
        html += '<div class="page-header">';
        html += '  <h1 class="page-title">Dashboard</h1>';
        html += '  <p class="page-subtitle">Drift monitoring overview</p>';
        html += '</div>';

        // Stats
        html += '<div class="stats-grid">';
        html += '  <div class="stat-card"><div class="stat-value">' + health.dataset_count + '</div><div class="stat-label">Datasets</div></div>';
        html += '  <div class="stat-card"><div class="stat-value">' + health.job_count + '</div><div class="stat-label">Comparison Jobs</div></div>';
        html += '  <div class="stat-card"><div class="stat-value">' + health.alert_count + '</div><div class="stat-label">Total Alerts</div></div>';
        html += '  <div class="stat-card"><div class="stat-value">' + alerts.unacknowledged + '</div><div class="stat-label">Unread Alerts</div></div>';
        html += '</div>';

        // Recent Jobs
        html += '<div class="card mb-3">';
        html += '  <div class="card-header"><span class="card-title">Recent Comparison Jobs</span></div>';
        if (jobs.jobs.length === 0) {
            html += '  <div class="empty-state">No comparison jobs yet. <a href="#/compare">Run one now</a>.</div>';
        } else {
            html += '  <div class="table-container"><table>';
            html += '    <thead><tr><th>ID</th><th>Status</th><th>Drift Score</th><th>Severity</th><th>Drifted</th><th>Schema</th><th>Date</th><th></th></tr></thead>';
            html += '    <tbody>';
            jobs.jobs.forEach(function (j) {
                html += '    <tr>';
                html += '      <td>#' + j.id + '</td>';
                html += '      <td>' + j.status + '</td>';
                html += '      <td class="mono">' + fmtNum(j.overall_drift_score) + '</td>';
                html += '      <td><span class="' + severityClass(j.drift_severity) + '">' + j.drift_severity + '</span></td>';
                html += '      <td>' + j.drifted_feature_count + '/' + j.total_feature_count + '</td>';
                html += '      <td>' + j.schema_changes_count + '</td>';
                html += '      <td>' + fmtDate(j.created_at) + '</td>';
                html += '      <td><a href="#/job/' + j.id + '" class="btn btn-sm btn-outline">View</a></td>';
                html += '    </tr>';
            });
            html += '    </tbody></table></div>';
        }
        html += '</div>';

        // Recent Alerts
        html += '<div class="card">';
        html += '  <div class="card-header"><span class="card-title">Recent Alerts</span><a href="#/alerts" class="btn btn-sm btn-outline">View All</a></div>';
        if (alerts.alerts.length === 0) {
            html += '  <div class="empty-state">No alerts yet.</div>';
        } else {
            alerts.alerts.forEach(function (a) {
                var icon = a.alert_type === "schema_change" ? "&#x26A0;" : "&#x25C9;";
                var ackClass = a.acknowledged ? " acknowledged" : "";
                html += '<div class="alert-item' + ackClass + '">';
                html += '  <span class="alert-icon" style="color:' + severityColor(a.severity) + '">' + icon + '</span>';
                html += '  <div class="alert-content">';
                html += '    <div class="alert-message">' + escHtml(a.message) + '</div>';
                html += '    <div class="alert-meta"><span class="' + severityClass(a.severity) + '">' + a.severity + '</span> &middot; Job #' + a.job_id + ' &middot; ' + fmtDate(a.created_at) + '</div>';
                html += '  </div>';
                html += '</div>';
            });
        }
        html += '</div>';

        mainEl.innerHTML = html;
    }

    // -----------------------------------------------------------------------
    // Datasets
    // -----------------------------------------------------------------------

    async function renderDatasets() {
        var data = await api("GET", "/datasets");

        var html = '';
        html += '<div class="page-header d-flex justify-between align-center">';
        html += '  <div><h1 class="page-title">Datasets</h1><p class="page-subtitle">Registered reference and current datasets</p></div>';
        html += '</div>';

        if (data.datasets.length === 0) {
            html += '<div class="empty-state"><div class="empty-state-icon">&#x1F4C1;</div><p>No datasets registered yet.</p></div>';
        } else {
            // Split by type
            var refs = data.datasets.filter(function(d) { return d.dataset_type === "reference"; });
            var curs = data.datasets.filter(function(d) { return d.dataset_type === "current"; });

            html += '<div class="grid-2">';

            // Reference
            html += '<div class="card">';
            html += '  <div class="card-header"><span class="card-title">Reference Datasets (' + refs.length + ')</span></div>';
            if (refs.length === 0) {
                html += '  <div class="empty-state">No reference datasets.</div>';
            } else {
                refs.forEach(function(ds) {
                    html += '<div style="padding:0.75rem;border-bottom:1px solid var(--color-border)">';
                    html += '  <div class="d-flex justify-between align-center mb-1">';
                    html += '    <strong>' + escHtml(ds.name) + '</strong>';
                    html += '    <span class="text-muted" style="font-size:0.8rem">#' + ds.id + '</span>';
                    html += '  </div>';
                    html += '  <div class="text-muted" style="font-size:0.85rem">' + ds.row_count + ' rows &middot; ' + ds.column_count + ' columns</div>';
                    if (ds.description) html += '  <div class="text-muted mt-1" style="font-size:0.8rem">' + escHtml(ds.description) + '</div>';
                    html += '</div>';
                });
            }
            html += '</div>';

            // Current
            html += '<div class="card">';
            html += '  <div class="card-header"><span class="card-title">Current Datasets (' + curs.length + ')</span></div>';
            if (curs.length === 0) {
                html += '  <div class="empty-state">No current datasets.</div>';
            } else {
                curs.forEach(function(ds) {
                    html += '<div style="padding:0.75rem;border-bottom:1px solid var(--color-border)">';
                    html += '  <div class="d-flex justify-between align-center mb-1">';
                    html += '    <strong>' + escHtml(ds.name) + '</strong>';
                    html += '    <span class="text-muted" style="font-size:0.8rem">#' + ds.id + '</span>';
                    html += '  </div>';
                    html += '  <div class="text-muted" style="font-size:0.85rem">' + ds.row_count + ' rows &middot; ' + ds.column_count + ' columns</div>';
                    if (ds.description) html += '  <div class="text-muted mt-1" style="font-size:0.8rem">' + escHtml(ds.description) + '</div>';
                    html += '</div>';
                });
            }
            html += '</div>';

            html += '</div>';  // grid-2
        }

        mainEl.innerHTML = html;
    }

    // -----------------------------------------------------------------------
    // Compare
    // -----------------------------------------------------------------------

    async function renderCompare() {
        var data = await api("GET", "/datasets");
        var refs = data.datasets.filter(function(d) { return d.dataset_type === "reference"; });
        var curs = data.datasets.filter(function(d) { return d.dataset_type === "current"; });

        var html = '';
        html += '<div class="page-header">';
        html += '  <h1 class="page-title">Run Drift Comparison</h1>';
        html += '  <p class="page-subtitle">Compare a reference dataset against a current dataset</p>';
        html += '</div>';

        html += '<div class="card" style="max-width:600px">';
        html += '  <div class="card-header"><span class="card-title">New Comparison</span></div>';
        html += '  <div class="card-body">';

        html += '    <div class="form-group">';
        html += '      <label class="form-label">Reference Dataset</label>';
        html += '      <select id="ref-select" class="form-control">';
        html += '        <option value="">Select reference dataset...</option>';
        refs.forEach(function(d) {
            html += '      <option value="' + d.id + '">' + escHtml(d.name) + ' (#' + d.id + ', ' + d.column_count + ' cols)</option>';
        });
        html += '      </select>';
        html += '    </div>';

        html += '    <div class="form-group">';
        html += '      <label class="form-label">Current Dataset</label>';
        html += '      <select id="cur-select" class="form-control">';
        html += '        <option value="">Select current dataset...</option>';
        curs.forEach(function(d) {
            html += '      <option value="' + d.id + '">' + escHtml(d.name) + ' (#' + d.id + ', ' + d.column_count + ' cols)</option>';
        });
        html += '      </select>';
        html += '    </div>';

        html += '    <div class="form-group">';
        html += '      <label class="form-label">Drift Threshold</label>';
        html += '      <input id="threshold-input" type="number" class="form-control" value="0.2" min="0" max="1" step="0.05">';
        html += '    </div>';

        html += '    <button id="run-compare-btn" class="btn btn-primary">Run Comparison</button>';
        html += '    <div id="compare-result" class="mt-2"></div>';

        html += '  </div>';
        html += '</div>';

        mainEl.innerHTML = html;

        // Bind button
        document.getElementById("run-compare-btn").addEventListener("click", async function() {
            var refId = document.getElementById("ref-select").value;
            var curId = document.getElementById("cur-select").value;
            var threshold = parseFloat(document.getElementById("threshold-input").value) || 0.2;
            var resultEl = document.getElementById("compare-result");

            if (!refId || !curId) {
                resultEl.innerHTML = '<p style="color:var(--color-danger)">Please select both datasets.</p>';
                return;
            }

            resultEl.innerHTML = '<div class="loading-spinner">Running comparison...</div>';

            try {
                var job = await api("POST", "/drift/compare", {
                    reference_dataset_id: parseInt(refId),
                    current_dataset_id: parseInt(curId),
                    threshold: threshold
                });
                resultEl.innerHTML = '<div class="card mt-2" style="border-color:' + severityColor(job.drift_severity) + '">' +
                    '<div class="card-header"><span class="card-title">Comparison Complete</span><span class="' + severityClass(job.drift_severity) + '">' + job.drift_severity + '</span></div>' +
                    '<p>' + escHtml(job.summary) + '</p>' +
                    '<p class="mt-1">Overall drift score: <strong class="mono">' + fmtNum(job.overall_drift_score) + '</strong></p>' +
                    '<a href="#/job/' + job.id + '" class="btn btn-primary btn-sm mt-2">View Details</a>' +
                    '</div>';
            } catch (err) {
                resultEl.innerHTML = '<p style="color:var(--color-danger)">Error: ' + escHtml(err.message) + '</p>';
            }
        });
    }

    // -----------------------------------------------------------------------
    // Job Detail
    // -----------------------------------------------------------------------

    async function renderJobDetail(jobId) {
        var job = await api("GET", "/drift/jobs/" + jobId);
        var featData = await api("GET", "/drift/jobs/" + jobId + "/features");
        var schemaChanges = [];
        try {
            schemaChanges = await api("GET", "/drift/jobs/" + jobId + "/schema-changes");
        } catch (e) { /* ignore if endpoint not available */ }

        var html = '';
        html += '<div class="page-header d-flex justify-between align-center">';
        html += '  <div>';
        html += '    <h1 class="page-title">Job #' + job.id + '</h1>';
        html += '    <p class="page-subtitle">' + fmtDate(job.created_at) + '</p>';
        html += '  </div>';
        html += '  <span class="' + severityClass(job.drift_severity) + '" style="font-size:1rem;padding:0.5rem 1rem">' + job.drift_severity.toUpperCase() + ' DRIFT</span>';
        html += '</div>';

        // Summary stats
        html += '<div class="stats-grid">';
        html += '  <div class="stat-card">';
        html += '    <div class="stat-value" style="color:' + severityColor(job.drift_severity) + '">' + fmtNum(job.overall_drift_score) + '</div>';
        html += '    <div class="stat-label">Overall Drift Score</div>';
        html += '    <div class="gauge-bar mt-1"><div class="gauge-fill" style="width:' + Math.min(job.overall_drift_score * 100, 100) + '%;background:' + severityColor(job.drift_severity) + '"></div></div>';
        html += '  </div>';
        html += '  <div class="stat-card"><div class="stat-value">' + job.drifted_feature_count + '/' + job.total_feature_count + '</div><div class="stat-label">Features Drifted</div></div>';
        html += '  <div class="stat-card"><div class="stat-value">' + job.schema_changes_count + '</div><div class="stat-label">Schema Changes</div></div>';
        html += '  <div class="stat-card"><div class="stat-value">' + job.status + '</div><div class="stat-label">Status</div></div>';
        html += '</div>';

        // Summary text
        html += '<div class="card mb-3">';
        html += '  <div class="card-header"><span class="card-title">Summary</span></div>';
        html += '  <p>' + escHtml(job.summary) + '</p>';
        html += '</div>';

        // Schema changes
        if (schemaChanges.length > 0) {
            html += '<div class="card mb-3">';
            html += '  <div class="card-header"><span class="card-title">Schema Changes (' + schemaChanges.length + ')</span></div>';
            html += '  <div class="table-container"><table>';
            html += '    <thead><tr><th>Type</th><th>Column</th><th>Reference</th><th>Current</th><th>Description</th></tr></thead>';
            html += '    <tbody>';
            schemaChanges.forEach(function(c) {
                html += '    <tr>';
                html += '      <td><span class="severity severity-' + (c.change_type === "removed" ? "high" : "medium") + '">' + c.change_type + '</span></td>';
                html += '      <td class="mono">' + escHtml(c.column_name) + '</td>';
                html += '      <td>' + (c.ref_value || "—") + '</td>';
                html += '      <td>' + (c.cur_value || "—") + '</td>';
                html += '      <td class="text-muted">' + escHtml(c.description) + '</td>';
                html += '    </tr>';
                });
            html += '    </tbody></table></div>';
            html += '</div>';
        }

        // Feature drifts table
        html += '<div class="card mb-3">';
        html += '  <div class="card-header"><span class="card-title">Feature Drift Results (' + featData.total + ')</span>';
        html += '  <span class="text-muted">' + featData.drifted_count + ' drifted</span></div>';

        if (featData.features.length === 0) {
            html += '  <div class="empty-state">No feature drift data.</div>';
        } else {
            html += '<div class="table-container"><table>';
            html += '  <thead><tr><th>Feature</th><th>Type</th><th>PSI</th><th>KS Stat</th><th>Mean Shift %</th><th>Std Shift %</th><th>Score</th><th>Severity</th></tr></thead>';
            html += '  <tbody>';
            featData.features.forEach(function(f) {
                html += '  <tr style="cursor:pointer" onclick="document.getElementById('feat-' + f.id + '').style.display=document.getElementById('feat-' + f.id + '').style.display==='none'?'block':'none'">';
                html += '    <td class="mono fw-bold">' + escHtml(f.feature_name) + '</td>';
                html += '    <td>' + f.feature_type + '</td>';
                html += '    <td class="mono">' + fmtNum(f.psi_score) + '</td>';
                html += '    <td class="mono">' + fmtNum(f.ks_statistic) + '</td>';
                html += '    <td class="mono">' + fmtNum(f.mean_shift_pct, 2) + '%</td>';
                html += '    <td class="mono">' + fmtNum(f.std_shift_pct, 2) + '%</td>';
                html += '    <td class="mono fw-bold">' + fmtNum(f.drift_score) + '</td>';
                html += '    <td><span class="' + severityClass(f.drift_severity) + '">' + f.drift_severity + '</span></td>';
                html += '  </tr>';

                // Expandable detail row
                html += '  <tr><td colspan="8" style="padding:0;border:none">';
                html += '    <div id="feat-' + f.id + '" style="display:none;padding:1rem;background:var(--color-surface-2)">';
                html += '      <div class="feature-metrics">';
                html += '        <div class="metric-box"><div class="metric-value">' + fmtNum(f.ref_mean, 2) + '</div><div class="metric-label">Ref Mean</div></div>';
                html += '        <div class="metric-box"><div class="metric-value">' + fmtNum(f.cur_mean, 2) + '</div><div class="metric-label">Cur Mean</div></div>';
                html += '        <div class="metric-box"><div class="metric-value">' + fmtNum(f.ref_std, 2) + '</div><div class="metric-label">Ref Std</div></div>';
                html += '        <div class="metric-box"><div class="metric-value">' + fmtNum(f.cur_std, 2) + '</div><div class="metric-label">Cur Std</div></div>';
                html += '        <div class="metric-box"><div class="metric-value">' + fmtNum(f.ks_p_value) + '</div><div class="metric-label">KS p-value</div></div>';
                html += '        <div class="metric-box"><div class="metric-value">' + (f.is_drifted ? "Yes" : "No") + '</div><div class="metric-label">Drifted?</div></div>';
                html += '      </div>';

                // Distribution chart
                if (f.ref_distribution && f.ref_distribution.length > 0) {
                    html += '    <div class="chart-container">';
                    html += '      <div class="bar-chart">';
                    var maxVal = 0;
                    f.ref_distribution.forEach(function(v) { if (v > maxVal) maxVal = v; });
                    f.cur_distribution.forEach(function(v) { if (v > maxVal) maxVal = v; });
                    maxVal = maxVal || 1;
                    for (var bi = 0; bi < f.ref_distribution.length; bi++) {
                        var refH = (f.ref_distribution[bi] / maxVal) * 100;
                        var curH = (f.cur_distribution[bi] !== undefined) ? (f.cur_distribution[bi] / maxVal) * 100 : 0;
                        html += '      <div class="bar-group">';
                        html += '        <div class="bar ref" style="height:' + refH + '%"></div>';
                        html += '        <div class="bar cur" style="height:' + curH + '%"></div>';
                        html += '      </div>';
                    }
                    html += '      </div>';
                    html += '      <div class="chart-legend">';
                    html += '        <span class="legend-item"><span class="legend-dot ref"></span>Reference</span>';
                    html += '        <span class="legend-item"><span class="legend-dot cur"></span>Current</span>';
                    html += '      </div>';
                    html += '    </div>';
                }

                html += '    </div>';
                html += '  </td></tr>';
            });
            html += '  </tbody></table></div>';
        }
        html += '</div>';

        mainEl.innerHTML = html;
    }

    // -----------------------------------------------------------------------
    // Alerts
    // -----------------------------------------------------------------------

    async function renderAlerts() {
        var data = await api("GET", "/alerts?limit=200");

        var html = '';
        html += '<div class="page-header d-flex justify-between align-center">';
        html += '  <div>';
        html += '    <h1 class="page-title">Alerts</h1>';
        html += '    <p class="page-subtitle">' + data.total + ' alerts &middot; ' + data.unacknowledged + ' unacknowledged</p>';
        html += '  </div>';
        html += '</div>';

        if (data.alerts.length === 0) {
            html += '<div class="empty-state"><div class="empty-state-icon">&#x2714;</div><p>No alerts. All clear!</p></div>';
        } else {
            data.alerts.forEach(function(a) {
                var icon = a.alert_type === "schema_change" ? "&#x26A0;" : "&#x25C9;";
                var ackClass = a.acknowledged ? " acknowledged" : "";
                html += '<div class="alert-item' + ackClass + '" id="alert-row-' + a.id + '">';
                html += '  <span class="alert-icon" style="color:' + severityColor(a.severity) + '">' + icon + '</span>';
                html += '  <div class="alert-content">';
                html += '    <div class="alert-message">' + escHtml(a.message) + '</div>';
                html += '    <div class="alert-meta">';
                html += '      <span class="' + severityClass(a.severity) + '">' + a.severity + '</span>';
                html += '      &middot; <span>' + a.alert_type + '</span>';
                html += '      &middot; <a href="#/job/' + a.job_id + '">Job #' + a.job_id + '</a>';
                html += '      &middot; ' + fmtDate(a.created_at);
                html += '    </div>';
                html += '  </div>';
                if (!a.acknowledged) {
                    html += '  <button class="btn btn-sm btn-outline ack-btn" data-id="' + a.id + '">Ack</button>';
                }
                html += '</div>';
            });
        }

        mainEl.innerHTML = html;

        // Bind acknowledge buttons
        document.querySelectorAll(".ack-btn").forEach(function(btn) {
            btn.addEventListener("click", async function(ev) {
                ev.stopPropagation();
                var alertId = this.getAttribute("data-id");
                try {
                    await api("POST", "/alerts/" + alertId + "/acknowledge");
                    var row = document.getElementById("alert-row-" + alertId);
                    if (row) row.classList.add("acknowledged");
                    this.remove();
                    updateAlertBadge();
                } catch (err) {
                    alert("Failed to acknowledge: " + err.message);
                }
            });
        });
    }

    // -----------------------------------------------------------------------
    // Init
    // -----------------------------------------------------------------------

    window.addEventListener("hashchange", handleRoute);
    window.addEventListener("DOMContentLoaded", function () {
        if (!window.location.hash) window.location.hash = "#/";
        handleRoute();
    });

})();
