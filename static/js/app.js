/* IntelliContent - frontend logic (vanilla JS + Fetch API) */
const $ = (id) => document.getElementById(id);
const state = { writer: "", writerTitle: "", original: "", enhanced: "", enhanceTitle: "", keywords: [], library: [] };

/* ---------- helpers ---------- */
function esc(value) {
    const div = document.createElement("div");
    div.textContent = value == null ? "" : String(value);
    return div.innerHTML;
}

async function api(url, method = "GET", body = null) {
    const options = { method, headers: {} };
    if (body) {
        options.headers["Content-Type"] = "application/json";
        options.body = JSON.stringify(body);
    }
    let res;
    try {
        res = await fetch(url, options);
    } catch (e) {
        throw new Error("Cannot reach the server. Make sure the Flask app is running.");
    }
    let data = {};
    try { data = await res.json(); } catch (e) { /* ignore */ }
    if (res.status === 401) {
        window.location.href = "/login";
        throw new Error("Please log in to continue.");
    }
    if (!res.ok) throw new Error(data.error || "Request failed (" + res.status + ").");
    return data;
}

let toastTimer;
function toast(message, isError = false) {
    const el = $("toast");
    el.textContent = message;
    el.className = "toast show" + (isError ? " error" : "");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => (el.className = "toast"), 3000);
}

function loading(target, title, hint) {
    target.innerHTML = '<div class="loading-message"><i class="fa-solid fa-spinner fa-spin"></i><p>' +
        esc(title) + '</p><small>' + esc(hint || "This can take a few seconds...") + "</small></div>";
}

function showError(target, message) {
    target.innerHTML = '<div class="error-message"><i class="fa-solid fa-circle-exclamation"></i>' + esc(message) + "</div>";
}

function emptyState(icon, title, text) {
    return '<div class="empty-state"><i class="fa-solid ' + icon + '"></i><h3>' + esc(title) + "</h3><p>" + esc(text) + "</p></div>";
}

function setBusy(button, busy) {
    if (busy) { button.dataset.label = button.innerHTML; button.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Please wait...'; }
    else if (button.dataset.label) { button.innerHTML = button.dataset.label; }
    button.disabled = busy;
}

async function copyText(text) {
    if (!text) return toast("Nothing to copy yet.", true);
    try {
        await navigator.clipboard.writeText(text);
    } catch (e) {
        const area = document.createElement("textarea");
        area.value = text;
        document.body.appendChild(area);
        area.select();
        document.execCommand("copy");
        area.remove();
    }
    toast("Copied to clipboard.");
}

function downloadText(text, name) {
    if (!text) return toast("Nothing to download yet.", true);
    const blob = new Blob([text], { type: "text/plain;charset=utf-8" });
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = name.replace(/[^\w\- ]+/g, "").trim().replace(/\s+/g, "_").slice(0, 60) + ".txt";
    link.click();
    URL.revokeObjectURL(link.href);
}

async function saveContent(title, content, type) {
    if (!content) return toast("Nothing to save yet.", true);
    try {
        const res = await api("/api/save", "POST", { title: title, content: content, content_type: type });
        toast(res.message);
        $("logoutBtn").addEventListener("click", async () => {
    try { await fetch("/api/logout", { method: "POST" }); } catch (e) { /* ignore */ }
    window.location.href = "/login";
});

loadStats();
    } catch (e) {
        toast(e.message, true);
    }
}

/* ---------- navigation ---------- */
const titles = { dashboard: "Dashboard", writer: "AI Content Writer", seo: "SEO Analyzer", keywords: "Keyword Research", enhancer: "Content Enhancer", library: "Content Library" };

function showSection(name) {
    document.querySelectorAll(".content-section").forEach((s) => s.classList.toggle("active", s.id === name));
    document.querySelectorAll(".nav-link").forEach((l) => l.classList.toggle("active", l.dataset.section === name));
    $("pageTitle").textContent = titles[name];
    $("sidebar").classList.remove("show");
    if (name === "dashboard") $("logoutBtn").addEventListener("click", async () => {
    try { await fetch("/api/logout", { method: "POST" }); } catch (e) { /* ignore */ }
    window.location.href = "/login";
});

loadStats();
    if (name === "library") loadLibrary();
}

document.querySelectorAll(".nav-link").forEach((link) =>
    link.addEventListener("click", (e) => { e.preventDefault(); showSection(link.dataset.section); })
);
$("menuToggle").addEventListener("click", () => $("sidebar").classList.toggle("show"));

/* ---------- module 1: writer ---------- */
$("writerForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const payload = {
        topic: $("wTopic").value.trim(), content_type: $("wType").value, audience: $("wAudience").value.trim(),
        tone: $("wTone").value, keyword: $("wKeyword").value.trim(), length: $("wLength").value,
    };
    if (!payload.topic || !payload.audience || !payload.keyword) return showError($("writerOutput"), "Please fill in the topic, target audience and focus keyword.");
    const btn = $("writerBtn");
    setBusy(btn, true);
    loading($("writerOutput"), "Writing your content...");
    try {
        const res = await api("/api/generate", "POST", payload);
        state.writer = res.content;
        state.writerTitle = payload.topic;
        $("writerOutput").innerHTML = '<div class="generated-content">' + esc(res.content) + "</div>";
    } catch (err) {
        showError($("writerOutput"), err.message);
    }
    setBusy(btn, false);
});
$("writerCopy").addEventListener("click", () => copyText(state.writer));
$("writerDownload").addEventListener("click", () => downloadText(state.writer, state.writerTitle || "content"));
$("writerSave").addEventListener("click", () => saveContent(state.writerTitle, state.writer, $("wType").value));

/* ---------- module 2: SEO analyzer ---------- */
function metricCard(icon, label, value) {
    return '<div class="stat-card"><i class="fa-solid ' + icon + '"></i><h3>' + label + "</h3><h2>" + esc(value) + "</h2></div>";
}

function renderSeo(d) {
    $("seoResults").innerHTML =
        '<div class="seo-report">' +
        '<div class="seo-score"><h3>SEO Score</h3><div class="score-circle">' + d.score + "<small>/100</small></div><p>" + esc(d.category) + "</p></div>" +
        '<h3 class="seo-metrics-title">Keyword &amp; Length Metrics</h3>' +
        '<div class="seo-stat-grid">' +
        metricCard("fa-file-word", "Word Count", d.word_count) +
        metricCard("fa-hashtag", "Keyword Count", d.keyword_count) +
        metricCard("fa-percent", "Keyword Density", d.keyword_density + "%") + "</div>" +
        '<h3 class="seo-metrics-title">Structure &amp; Readability</h3>' +
        '<div class="seo-stat-grid">' +
        metricCard("fa-heading", "Headings", d.heading_count) +
        metricCard("fa-ruler-horizontal", "Avg Sentence", d.avg_sentence_length + " words") +
        metricCard("fa-book-open", "Readability", d.readability_score + " (" + d.readability_label + ")") + "</div>" +
        '<div class="seo-suggestions"><h3><i class="fa-solid fa-lightbulb"></i>Improvement Suggestions</h3>' +
        d.suggestions.map((s) => '<div class="suggestion-item"><i class="fa-solid fa-circle-check"></i><span>' + esc(s) + "</span></div>").join("") + "</div>" +
        '<div class="seo-suggestions"><h3><i class="fa-solid fa-list-check"></i>Score Breakdown</h3>' +
        d.breakdown.map((b) => '<div class="suggestion-item"><i class="fa-solid fa-star"></i><span>' + esc(b.label) + ": <strong>" + b.points + " / " + b.max + "</strong></span></div>").join("") + "</div>" +
        '<div class="notice"><i class="fa-solid fa-circle-info"></i> ' + esc(d.disclaimer) + "</div></div>";
}

$("seoForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const content = $("seoContent").value.trim();
    const keyword = $("seoKeyword").value.trim();
    if (!content || !keyword) return showError($("seoResults"), "Please enter both the content and the target keyword.");
    const btn = $("seoBtn");
    setBusy(btn, true);
    loading($("seoResults"), "Analyzing your content...", "Calculating SEO metrics...");
    try {
        renderSeo(await api("/api/analyze", "POST", { content: content, keyword: keyword }));
    } catch (err) {
        showError($("seoResults"), err.message);
    }
    setBusy(btn, false);
});

/* ---------- module 3: keyword research ---------- */
function chipGroup(title, items) {
    if (!items.length) return "";
    return '<div class="keyword-group"><h4>' + title + '</h4><div class="keyword-chips">' +
        items.map((k) => '<button type="button" class="keyword-chip" data-kw="' + esc(k).replace(/"/g, "&quot;") + '" title="Click to copy">' + esc(k) + "</button>").join("") + "</div></div>";
}

$("keywordForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const payload = { topic: $("kTopic").value.trim(), audience: $("kAudience").value.trim(), industry: $("kIndustry").value.trim() };
    if (!payload.topic || !payload.audience) return showError($("keywordOutput"), "Please enter a topic and a target audience.");
    const btn = $("keywordBtn");
    setBusy(btn, true);
    loading($("keywordOutput"), "Researching keywords...");
    try {
        const d = await api("/api/keywords", "POST", payload);
        state.keywords = [].concat(d.primary, d.secondary, d.long_tail, d.related);
        $("keywordOutput").innerHTML =
            chipGroup("Primary Keywords", d.primary) + chipGroup("Secondary Keywords", d.secondary) +
            chipGroup("Long-tail Keywords", d.long_tail) + chipGroup("Related Keyword Ideas", d.related) +
            (d.search_intent ? '<div class="keyword-group"><h4>Search Intent</h4><p class="keyword-text">' + esc(d.search_intent) + "</p></div>" : "") +
            (d.usage_tips.length ? '<div class="keyword-group"><h4>Keyword Usage Suggestions</h4><div class="keyword-text"><ul>' + d.usage_tips.map((t) => "<li>" + esc(t) + "</li>").join("") + "</ul></div></div>" : "") +
            '<div class="notice"><i class="fa-solid fa-circle-info"></i> ' + esc(d.disclaimer) + " Click a keyword to copy it.</div>";
    } catch (err) {
        showError($("keywordOutput"), err.message);
    }
    setBusy(btn, false);
});
$("keywordOutput").addEventListener("click", (e) => {
    const chip = e.target.closest(".keyword-chip");
    if (chip) copyText(chip.dataset.kw);
});
$("keywordCopyAll").addEventListener("click", () => copyText(state.keywords.join("\n")));

/* ---------- module 4: enhancer ---------- */
$("enhanceForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const payload = { content: $("eContent").value.trim(), keyword: $("eKeyword").value.trim(), tone: $("eTone").value, objective: $("eObjective").value };
    if (!payload.content) return showError($("enhanceOutput"), "Please paste the content you want to improve.");
    const btn = $("enhanceBtn");
    setBusy(btn, true);
    loading($("enhanceOutput"), "Enhancing your content...");
    try {
        const d = await api("/api/enhance", "POST", payload);
        state.original = d.original;
        state.enhanced = d.enhanced;
        state.enhanceTitle = "Enhanced: " + d.original.split(/\s+/).slice(0, 6).join(" ");
        $("enhanceOutput").innerHTML =
            '<div class="summary-box"><h4>Improvement Summary</h4><ul>' + d.summary.map((s) => "<li>" + esc(s) + "</li>").join("") + "</ul></div>" +
            '<div class="compare-grid"><div class="compare-col"><h4>Original Content</h4><div class="generated-content">' + esc(d.original) +
            '</div></div><div class="compare-col"><h4>Enhanced Content</h4><div class="generated-content">' + esc(d.enhanced) + "</div></div></div>";
    } catch (err) {
        showError($("enhanceOutput"), err.message);
    }
    setBusy(btn, false);
});
$("enhanceCopy").addEventListener("click", () => copyText(state.enhanced));
$("enhanceDownload").addEventListener("click", () => downloadText(state.enhanced, "enhanced_content"));
$("enhanceSave").addEventListener("click", () => saveContent(state.enhanceTitle, state.enhanced, "Enhanced Content"));

/* ---------- module 5: library + dashboard ---------- */
function itemHtml(item, full) {
    const preview = item.content.length > 180 ? item.content.slice(0, 180) + "..." : item.content;
    return '<div class="content-item" data-id="' + item.id + '"><h3>' + esc(item.title) + '</h3>' +
        '<p class="item-meta"><i class="fa-regular fa-calendar"></i> ' + esc(item.created_at) + " &nbsp;&bull;&nbsp; " + esc(item.content_type) + "</p>" +
        "<p>" + esc(preview) + "</p>" +
        (full ? '<div class="item-actions"><button class="secondary-btn" data-act="view"><i class="fa-regular fa-eye"></i> View</button>' +
            '<button class="secondary-btn" data-act="copy"><i class="fa-regular fa-copy"></i> Copy</button>' +
            '<button class="secondary-btn danger-btn" data-act="delete"><i class="fa-regular fa-trash-can"></i> Delete</button></div>' : "") + "</div>";
}

async function loadLibrary() {
    const box = $("libraryList");
    loading(box, "Loading your library...", "");
    try {
        const d = await api("/api/library");
        state.library = d.items;
        box.innerHTML = d.items.length
            ? d.items.map((i) => itemHtml(i, true)).join("")
            : emptyState("fa-folder-open", "Your library is empty", "Save generated or enhanced content and it will appear here.");
    } catch (err) {
        showError(box, err.message);
    }
}

$("libraryList").addEventListener("click", async (e) => {
    const button = e.target.closest("button[data-act]");
    if (!button) return;
    const card = button.closest(".content-item");
    const id = Number(card.dataset.id);
    const item = state.library.find((i) => i.id === id);
    if (!item) return;
    if (button.dataset.act === "copy") return copyText(item.content);
    if (button.dataset.act === "view") {
        const existing = card.querySelector(".item-full");
        if (existing) { existing.remove(); button.innerHTML = '<i class="fa-regular fa-eye"></i> View'; return; }
        const full = document.createElement("div");
        full.className = "item-full generated-content";
        full.textContent = item.content;
        card.appendChild(full);
        button.innerHTML = '<i class="fa-regular fa-eye-slash"></i> Hide';
        return;
    }
    if (button.dataset.act === "delete") {
        if (!window.confirm('Delete "' + item.title + '"? This cannot be undone.')) return;
        try {
            await api("/api/library/" + id, "DELETE");
            toast("Deleted.");
            loadLibrary();
        } catch (err) {
            toast(err.message, true);
        }
    }
});

async function loadStats() {
    try {
        const d = await api("/api/stats");
        $("statTotal").textContent = d.total;
        $("statGenerated").textContent = d.generated;
        $("statEnhanced").textContent = d.enhanced;
        $("recentList").innerHTML = d.recent.length
            ? d.recent.map((i) => itemHtml(i, false)).join("")
            : emptyState("fa-inbox", "No content yet", "Generate something with the AI Content Writer to get started.");
    } catch (err) {
        showError($("recentList"), err.message);
    }
}

$("logoutBtn").addEventListener("click", async () => {
    try { await fetch("/api/logout", { method: "POST" }); } catch (e) { /* ignore */ }
    window.location.href = "/login";
});

loadStats();
