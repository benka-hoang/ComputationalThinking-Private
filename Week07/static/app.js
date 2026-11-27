const state = {
  languages: [],
  popular: [],
  categories: [],
  posts: [],
  activeCategory: "All",
  search: "",
  targetLang: localStorage.getItem("pf_target_lang") || "vi",
  percent: Number(localStorage.getItem("pf_percent") ?? 30),
  autoImmerse: localStorage.getItem("pf_auto_immerse") !== "false",
  token: localStorage.getItem("pf_token") || null,
  guestId: localStorage.getItem("pf_guest_id") || initGuestId(),
  user: null,
  activePostId: null,
  activePostData: null,
  detailPercentOverride: null,
  // Cache of immersion payloads keyed by `${postId}:${destLang}` and `text:${hash}`
  postImmersionCache: new Map(),
  feedTextCache: new Map(),
  vocab: [],
  flashcardIdx: 0,
  flashcardRevealed: false,
  authMode: "login",
};

function initGuestId() {
  const id = "g_" + Math.random().toString(36).slice(2, 12);
  localStorage.setItem("pf_guest_id", id);
  return id;
}

async function api(path, options = {}) {
  const headers = { "Content-Type": "application/json", "X-Guest-Id": state.guestId, ...(options.headers || {}) };
  if (state.token) {
    headers["Authorization"] = `Bearer ${state.token}`;
  }
  const res = await fetch(path, { ...options, headers });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || `Request failed (${res.status})`);
  }
  return data;
}

function showToast(message) {
  const el = document.getElementById("toast");
  el.textContent = message;
  el.classList.remove("hidden");
  clearTimeout(showToast._timer);
  showToast._timer = setTimeout(() => el.classList.add("hidden"), 2600);
}

// Render tokens safely into a container with interactive hover & click-to-save words
function renderImmersionInto(container, payload, percent, contextSentence) {
  container.textContent = "";
  if (!payload) return;

  const pct = Math.max(0, Math.min(100, Number(percent)));
  if (payload.same_language || pct === 0 || payload.total_translatable === 0) {
    container.textContent = payload.tokens.map((t) => t.text).join("");
    return { translatedCount: 0, total: payload.total_translatable };
  }

  if (pct === 100 && payload.full_translation) {
    container.textContent = payload.full_translation;
    return { translatedCount: payload.total_translatable, total: payload.total_translatable };
  }

  let cutoff = Math.round((payload.total_translatable * pct) / 100);
  if (pct > 0 && cutoff === 0) cutoff = 1;

  let translatedCount = 0;
  const frag = document.createDocumentFragment();

  for (const tok of payload.tokens) {
    const shouldTranslate =
      tok.is_translatable &&
      tok.rank !== null &&
      tok.rank < cutoff &&
      tok.translated &&
      tok.translated.toLowerCase() !== tok.text.toLowerCase();

    if (shouldTranslate) {
      translatedCount += 1;
      const span = document.createElement("span");
      span.className = "immersion-word";
      span.textContent = tok.translated;
      span.tabIndex = 0;
      span.dataset.original = tok.text;
      span.dataset.translated = tok.translated;
      span.dataset.srcLang = payload.src_lang;
      span.dataset.destLang = payload.dest_lang;
      span.dataset.pron = tok.pronunciation || "";
      span.dataset.context = contextSentence || "";

      span.addEventListener("mouseenter", (e) => showTooltip(e.currentTarget));
      span.addEventListener("mouseleave", hideTooltip);
      span.addEventListener("focus", (e) => showTooltip(e.currentTarget));
      span.addEventListener("blur", hideTooltip);
      span.addEventListener("click", (e) => {
        e.stopPropagation();
        saveWordToVocab(e.currentTarget.dataset);
      });
      frag.appendChild(span);
    } else {
      frag.appendChild(document.createTextNode(tok.text));
    }
  }

  container.appendChild(frag);
  return { translatedCount, total: payload.total_translatable };
}

function showTooltip(el) {
  const tip = document.getElementById("wordTooltip");
  const d = el.dataset;
  tip.textContent = "";
  const line1 = document.createElement("div");
  line1.textContent = `Original (${d.srcLang}): ${d.original}`;
  tip.appendChild(line1);
  if (d.pron) {
    const line2 = document.createElement("div");
    line2.textContent = `Pronunciation: ${d.pron}`;
    tip.appendChild(line2);
  }
  const line3 = document.createElement("div");
  line3.style.color = "#93c5fd";
  line3.textContent = "Click to save to Vocab Bank";
  tip.appendChild(line3);

  const rect = el.getBoundingClientRect();
  tip.style.left = `${Math.min(window.innerWidth - 270, Math.max(8, rect.left))}px`;
  tip.style.top = `${Math.max(8, rect.top - 64)}px`;
  tip.classList.remove("hidden");
}

function hideTooltip() {
  document.getElementById("wordTooltip").classList.add("hidden");
}

async function saveWordToVocab(dataset) {
  try {
    await api("/api/vocab", {
      method: "POST",
      body: JSON.stringify({
        original_word: dataset.original,
        translated_word: dataset.translated,
        src_lang: dataset.srcLang,
        dest_lang: dataset.destLang,
        pronunciation: dataset.pron || "",
        context_sentence: dataset.context || "",
      }),
    });
    await loadVocab();
    showToast(`Saved "${dataset.original} → ${dataset.translated}" to Vocab Bank`);
  } catch (err) {
    showToast(err.message);
  }
}

// ---- Initialization ----

async function init() {
  await Promise.all([loadMeta(), loadCurrentUser()]);
  syncControlsUI();
  await Promise.all([loadPosts(), loadVocab()]);
  bindEvents();
}

async function loadMeta() {
  const meta = await api("/api/languages");
  state.languages = meta.languages;
  state.popular = meta.popular;
  state.categories = meta.categories;

  const select = document.getElementById("targetLangSelect");
  select.textContent = "";

  const popGroup = document.createElement("optgroup");
  popGroup.label = "Popular Languages";
  for (const code of state.popular) {
    const lang = state.languages.find((l) => l.code === code);
    if (lang) {
      const opt = document.createElement("option");
      opt.value = lang.code;
      opt.textContent = `${lang.name} (${lang.code})`;
      popGroup.appendChild(opt);
    }
  }
  select.appendChild(popGroup);

  const allGroup = document.createElement("optgroup");
  allGroup.label = "All Supported Languages (107)";
  for (const lang of state.languages) {
    const opt = document.createElement("option");
    opt.value = lang.code;
    opt.textContent = `${lang.name} (${lang.code})`;
    allGroup.appendChild(opt);
  }
  select.appendChild(allGroup);

  const catList = document.getElementById("categoryList");
  catList.textContent = "";
  for (const cat of ["All", ...state.categories]) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "category-btn" + (cat === state.activeCategory ? " active" : "");
    btn.textContent = cat;
    btn.addEventListener("click", () => {
      state.activeCategory = cat;
      renderCategoriesActive();
      if (state.activePostId !== null) backToFeed();
      loadPosts();
    });
    catList.appendChild(btn);
  }

  const postCatSelect = document.getElementById("postCategorySelect");
  postCatSelect.textContent = "";
  for (const cat of state.categories) {
    const opt = document.createElement("option");
    opt.value = cat;
    opt.textContent = cat;
    postCatSelect.appendChild(opt);
  }
}

function renderCategoriesActive() {
  document.querySelectorAll(".category-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.textContent === state.activeCategory);
  });
  document.getElementById("feedHeading").textContent =
    state.activeCategory === "All" ? "All Discussions" : state.activeCategory;
}

async function loadCurrentUser() {
  if (!state.token) {
    updateAuthUI();
    return;
  }
  try {
    const res = await api("/api/auth/me");
    state.user = res.user;
    if (state.user) {
      state.targetLang = state.user.target_lang;
      state.percent = state.user.default_percent;
    } else {
      state.token = null;
      localStorage.removeItem("pf_token");
    }
  } catch {
    state.token = null;
    localStorage.removeItem("pf_token");
  }
  updateAuthUI();
}

function updateAuthUI() {
  const openAuthBtn = document.getElementById("openAuthBtn");
  const userChip = document.getElementById("userChip");
  const postAuthorRow = document.getElementById("postAuthorRow");
  const commentAuthorRow = document.getElementById("commentAuthorRow");

  if (state.user) {
    openAuthBtn.classList.add("hidden");
    userChip.classList.remove("hidden");
    document.getElementById("userNameDisplay").textContent = `@${state.user.username}`;
    postAuthorRow.classList.add("hidden");
    commentAuthorRow.classList.add("hidden");
  } else {
    openAuthBtn.classList.remove("hidden");
    userChip.classList.add("hidden");
    postAuthorRow.classList.remove("hidden");
    commentAuthorRow.classList.remove("hidden");
  }
}

function syncControlsUI() {
  document.getElementById("targetLangSelect").value = state.targetLang;
  document.getElementById("percentSlider").value = state.percent;
  document.getElementById("percentBadge").textContent = `${state.percent}%`;
  document.getElementById("autoImmerseToggle").checked = state.autoImmerse;
  document.querySelectorAll("#presetPills button").forEach((btn) => {
    btn.classList.toggle("active", Number(btn.dataset.pct) === state.percent);
  });
}

async function savePreferencesIfLoggedIn() {
  localStorage.setItem("pf_target_lang", state.targetLang);
  localStorage.setItem("pf_percent", String(state.percent));
  if (state.user && state.token) {
    try {
      await api("/api/auth/preferences", {
        method: "PATCH",
        body: JSON.stringify({ target_lang: state.targetLang, default_percent: state.percent }),
      });
    } catch {
      // ignore non-fatal pref sync error
    }
  }
}

// ---- Feed & Post Immersion ----

async function loadPosts() {
  const params = new URLSearchParams();
  if (state.activeCategory !== "All") params.set("category", state.activeCategory);
  if (state.search.trim()) params.set("search", state.search.trim());
  const data = await api(`/api/posts?${params.toString()}`);
  state.posts = data.posts;
  renderFeed();
}

function renderFeed() {
  const list = document.getElementById("postsList");
  list.textContent = "";
  document.getElementById("feedCount").textContent = `${state.posts.length} thread(s)`;

  if (state.posts.length === 0) {
    const empty = document.createElement("div");
    empty.className = "panel muted";
    empty.textContent = "No discussions match this filter yet. Start a new thread!";
    list.appendChild(empty);
    return;
  }

  for (const post of state.posts) {
    const card = document.createElement("article");
    card.className = "post-card";

    const meta = document.createElement("div");
    meta.className = "post-meta";
    meta.innerHTML = `<span class="badge badge-cat"></span><span class="lang-badge"></span><span class="meta-author"></span>`;
    meta.querySelector(".badge-cat").textContent = post.category;
    meta.querySelector(".lang-badge").textContent = `Source: ${post.src_lang_name}`;
    meta.querySelector(".meta-author").textContent = `by ${post.author_name} • ${post.created_at} • ${post.comment_count} replies`;

    const title = document.createElement("h3");
    title.className = "post-title";
    title.textContent = post.title;
    title.addEventListener("click", () => openPostDetail(post.id));

    const body = document.createElement("p");
    body.className = "post-body";
    body.textContent = post.body;

    const footer = document.createElement("div");
    footer.className = "post-footer";

    const stats = document.createElement("span");
    stats.className = "immersion-stats";

    const actions = document.createElement("div");
    actions.style.display = "flex";
    actions.style.gap = "8px";

    const immerseBtn = document.createElement("button");
    immerseBtn.type = "button";
    immerseBtn.className = "btn btn-secondary btn-sm";
    immerseBtn.textContent = "Immerse Now";
    immerseBtn.addEventListener("click", () => applyFeedCardImmersion(post, title, body, stats, immerseBtn));

    const openBtn = document.createElement("button");
    openBtn.type = "button";
    openBtn.className = "btn btn-primary btn-sm";
    openBtn.textContent = `Open Thread (${post.comment_count})`;
    openBtn.addEventListener("click", () => openPostDetail(post.id));

    actions.append(immerseBtn, openBtn);
    footer.append(stats, actions);
    card.append(meta, title, body, footer);
    list.appendChild(card);

    if (state.autoImmerse && state.percent > 0 && post.src_lang !== state.targetLang) {
      applyFeedCardImmersion(post, title, body, stats, immerseBtn);
    } else if (post.src_lang === state.targetLang) {
      stats.textContent = "Already in your target language";
    }
  }
}

async function applyFeedCardImmersion(post, titleEl, bodyEl, statsEl, btnEl) {
  const cacheKey = `${post.id}:${state.targetLang}`;
  let cached = state.postImmersionCache.get(cacheKey);
  if (!cached) {
    btnEl.disabled = true;
    btnEl.textContent = "Translating...";
    try {
      cached = await api(`/api/translate/post/${post.id}`, {
        method: "POST",
        body: JSON.stringify({ dest_lang: state.targetLang, percent: state.percent, include_comments: false }),
      });
      state.postImmersionCache.set(cacheKey, cached);
    } catch (err) {
      statsEl.textContent = err.message;
      btnEl.disabled = false;
      btnEl.textContent = "Retry Immerse";
      return;
    }
    btnEl.disabled = false;
  }

  btnEl.textContent = "Immersed";
  renderImmersionInto(titleEl, cached.title, state.percent, post.title);
  const res = renderImmersionInto(bodyEl, cached.body, state.percent, post.body);
  if (cached.body.same_language) {
    statsEl.textContent = "Already in your target language";
  } else {
    statsEl.textContent = `${res.translatedCount}/${res.total} words immersed (${state.percent}%)`;
  }
}

// ---- Thread Detail View ----

async function openPostDetail(postId) {
  state.activePostId = postId;
  state.detailPercentOverride = null;
  document.getElementById("feedView").classList.add("hidden");
  document.getElementById("detailView").classList.remove("hidden");

  const data = await api(`/api/posts/${postId}`);
  state.activePostData = data.post;
  await renderPostDetail();
}

function backToFeed() {
  state.activePostId = null;
  state.activePostData = null;
  document.getElementById("detailView").classList.add("hidden");
  document.getElementById("feedView").classList.remove("hidden");
  renderFeed();
}

async function renderPostDetail() {
  const post = state.activePostData;
  if (!post) return;
  const activePct = state.detailPercentOverride ?? state.percent;
  const cacheKey = `${post.id}:${state.targetLang}`;

  let immersion = state.postImmersionCache.get(cacheKey);
  if (!immersion || (post.comments.length > 0 && Object.keys(immersion.comments || {}).length < post.comments.length)) {
    try {
      immersion = await api(`/api/translate/post/${post.id}`, {
        method: "POST",
        body: JSON.stringify({ dest_lang: state.targetLang, percent: activePct, include_comments: true }),
      });
      state.postImmersionCache.set(cacheKey, immersion);
    } catch (err) {
      showToast(err.message);
      immersion = null;
    }
  }

  const card = document.getElementById("postDetailCard");
  card.textContent = "";

  const meta = document.createElement("div");
  meta.className = "post-meta";
  meta.innerHTML = `<span class="badge badge-cat"></span><span class="lang-badge"></span><span class="meta-author"></span>`;
  meta.querySelector(".badge-cat").textContent = post.category;
  meta.querySelector(".lang-badge").textContent = `Detected: ${post.src_lang_name}`;
  meta.querySelector(".meta-author").textContent = `Posted by ${post.author_name} • ${post.created_at}`;

  const title = document.createElement("h2");
  title.style.margin = "6px 0 10px";

  const body = document.createElement("div");
  body.className = "post-body";

  const controls = document.createElement("div");
  controls.className = "detail-controls";

  const statsSpan = document.createElement("span");
  statsSpan.className = "immersion-stats";

  const quickToggles = document.createElement("div");
  quickToggles.style.display = "flex";
  quickToggles.style.gap = "6px";
  [
    { label: "Original (0%)", val: 0 },
    { label: `Global (${state.percent}%)`, val: null },
    { label: "Full (100%)", val: 100 },
  ].forEach((opt) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "btn btn-sm " + (state.detailPercentOverride === opt.val ? "btn-primary" : "btn-secondary");
    btn.textContent = opt.label;
    btn.addEventListener("click", () => {
      state.detailPercentOverride = opt.val;
      renderPostDetail();
    });
    quickToggles.appendChild(btn);
  });

  controls.append(statsSpan, quickToggles);

  if (immersion) {
    renderImmersionInto(title, immersion.title, activePct, post.title);
    const bodyStats = renderImmersionInto(body, immersion.body, activePct, post.body);
    if (immersion.body.same_language) {
      statsSpan.textContent = `Post is already in ${immersion.body.dest_lang_name}`;
    } else {
      statsSpan.textContent = `${bodyStats.translatedCount} / ${bodyStats.total} words translated (${activePct}%)`;
    }
  } else {
    title.textContent = post.title;
    body.textContent = post.body;
    statsSpan.textContent = "Showing original text";
  }

  card.append(meta, title, controls, body);

  // Render comments
  const commentsList = document.getElementById("commentsList");
  commentsList.textContent = "";
  if (post.comments.length === 0) {
    const none = document.createElement("p");
    none.className = "muted";
    none.textContent = "No replies yet. Be the first to respond!";
    commentsList.appendChild(none);
  } else {
    for (const c of post.comments) {
      const cCard = document.createElement("div");
      cCard.className = "comment-card";
      const cMeta = document.createElement("div");
      cMeta.className = "post-meta";
      cMeta.innerHTML = `<span class="lang-badge"></span><span class="c-author"></span>`;
      cMeta.querySelector(".lang-badge").textContent = c.src_lang_name;
      cMeta.querySelector(".c-author").textContent = `${c.author_name} • ${c.created_at}`;

      const cBody = document.createElement("p");
      cBody.className = "post-body";
      cBody.style.marginBottom = "0";

      const cImm = immersion?.comments?.[String(c.id)];
      if (cImm) {
        renderImmersionInto(cBody, cImm, activePct, c.body);
      } else {
        cBody.textContent = c.body;
      }
      cCard.append(cMeta, cBody);
      commentsList.appendChild(cCard);
    }
  }
}

// ---- Vocab Bank & Flashcards ----

async function loadVocab() {
  const data = await api("/api/vocab");
  state.vocab = data.items;
  document.getElementById("vocabCount").textContent = String(state.vocab.length);
  renderVocabList();
}

function renderVocabList() {
  const list = document.getElementById("vocabList");
  const summary = document.getElementById("vocabSummary");
  list.textContent = "";
  summary.textContent = `${state.vocab.length} saved word(s)`;

  if (state.vocab.length === 0) {
    const empty = document.createElement("p");
    empty.className = "muted";
    empty.textContent = "No saved words yet. Click any yellow highlighted word in a post to save it here!";
    list.appendChild(empty);
    document.getElementById("flashcardArea").classList.add("hidden");
    return;
  }

  for (const item of state.vocab) {
    const row = document.createElement("div");
    row.className = "vocab-row";

    const info = document.createElement("div");
    const pair = document.createElement("strong");
    pair.textContent = `${item.original_word} → ${item.translated_word}`;
    const langTag = document.createElement("span");
    langTag.className = "lang-badge";
    langTag.style.marginLeft = "8px";
    langTag.textContent = `${item.src_lang} → ${item.dest_lang}`;
    info.append(pair, langTag);

    if (item.context_sentence) {
      const ctx = document.createElement("div");
      ctx.className = "muted-small";
      ctx.textContent = `"${item.context_sentence.slice(0, 110)}"`;
      info.appendChild(ctx);
    }

    const delBtn = document.createElement("button");
    delBtn.type = "button";
    delBtn.className = "btn btn-ghost btn-sm";
    delBtn.textContent = "Remove";
    delBtn.addEventListener("click", async () => {
      await api(`/api/vocab/${item.id}`, { method: "DELETE" });
      await loadVocab();
    });

    row.append(info, delBtn);
    list.appendChild(row);
  }
}

function updateFlashcardView() {
  if (state.vocab.length === 0) return;
  const idx = ((state.flashcardIdx % state.vocab.length) + state.vocab.length) % state.vocab.length;
  state.flashcardIdx = idx;
  const item = state.vocab[idx];
  document.getElementById("flashcardFront").textContent = `${item.translated_word} (${item.dest_lang})`;
  document.getElementById("flashcardBack").textContent = `${item.original_word} (${item.src_lang})`;
  document.getElementById("flashcardBack").classList.toggle("hidden", !state.flashcardRevealed);
  document.getElementById("cardCounter").textContent = `${idx + 1} / ${state.vocab.length}`;
}

// ---- Events ----

function bindEvents() {
  document.getElementById("brandHome").addEventListener("click", () => {
    if (state.activePostId !== null) backToFeed();
  });

  document.getElementById("targetLangSelect").addEventListener("change", (e) => {
    state.targetLang = e.target.value;
    savePreferencesIfLoggedIn();
    if (state.activePostId !== null) renderPostDetail();
    else renderFeed();
  });

  const slider = document.getElementById("percentSlider");
  slider.addEventListener("input", (e) => {
    state.percent = Number(e.target.value);
    syncControlsUI();
    if (state.activePostId !== null) {
      state.detailPercentOverride = null;
      renderPostDetail();
    } else if (state.autoImmerse) {
      renderFeed();
    }
  });
  slider.addEventListener("change", () => savePreferencesIfLoggedIn());

  document.querySelectorAll("#presetPills button").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.percent = Number(btn.dataset.pct);
      state.detailPercentOverride = null;
      syncControlsUI();
      savePreferencesIfLoggedIn();
      if (state.activePostId !== null) renderPostDetail();
      else renderFeed();
    });
  });

  document.getElementById("autoImmerseToggle").addEventListener("change", (e) => {
    state.autoImmerse = e.target.checked;
    localStorage.setItem("pf_auto_immerse", String(state.autoImmerse));
    renderFeed();
  });

  let searchTimer = null;
  document.getElementById("searchInput").addEventListener("input", (e) => {
    state.search = e.target.value;
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => loadPosts(), 220);
  });

  // Sandbox quick tester
  document.getElementById("sandboxBtn").addEventListener("click", async () => {
    const text = document.getElementById("sandboxInput").value.trim();
    if (!text) return;
    const out = document.getElementById("sandboxOutput");
    const meta = document.getElementById("sandboxMeta");
    meta.textContent = "Translating...";
    try {
      const payload = await api("/api/translate/text", {
        method: "POST",
        body: JSON.stringify({ text, dest_lang: state.targetLang, percent: state.percent, seed_key: "sandbox" }),
      });
      out.classList.remove("hidden");
      const stats = renderImmersionInto(out, payload, state.percent, text);
      meta.textContent = `${payload.src_lang_name} → ${payload.dest_lang_name} (${stats.translatedCount}/${stats.total})`;
    } catch (err) {
      meta.textContent = err.message;
    }
  });

  // Modal helpers
  document.querySelectorAll("[data-close]").forEach((btn) => {
    btn.addEventListener("click", () => document.getElementById(btn.dataset.close).classList.add("hidden"));
  });

  document.getElementById("openNewPostBtn").addEventListener("click", () => {
    document.getElementById("newPostModal").classList.remove("hidden");
  });

  // Live language detect in New Post & Comment
  wireLiveDetect("postBodyInput", "postDetectBadge");
  wireLiveDetect("commentBodyInput", "commentDetectBadge");

  document.getElementById("newPostForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const res = await api("/api/posts", {
        method: "POST",
        body: JSON.stringify({
          author_name: document.getElementById("postAuthorInput").value,
          category: document.getElementById("postCategorySelect").value,
          title: document.getElementById("postTitleInput").value,
          body: document.getElementById("postBodyInput").value,
        }),
      });
      document.getElementById("newPostForm").reset();
      document.getElementById("postDetectBadge").classList.add("hidden");
      document.getElementById("newPostModal").classList.add("hidden");
      showToast(`Published (${res.post.src_lang_name} detected)`);
      await loadPosts();
      openPostDetail(res.post.id);
    } catch (err) {
      showToast(err.message);
    }
  });

  document.getElementById("backToFeedBtn").addEventListener("click", backToFeed);

  document.getElementById("commentForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!state.activePostId) return;
    try {
      await api(`/api/posts/${state.activePostId}/comments`, {
        method: "POST",
        body: JSON.stringify({
          author_name: document.getElementById("commentAuthorInput").value,
          body: document.getElementById("commentBodyInput").value,
        }),
      });
      document.getElementById("commentBodyInput").value = "";
      document.getElementById("commentDetectBadge").classList.add("hidden");
      state.postImmersionCache.delete(`${state.activePostId}:${state.targetLang}`);
      await openPostDetail(state.activePostId);
      showToast("Reply posted!");
    } catch (err) {
      showToast(err.message);
    }
  });

  // Auth modal
  document.getElementById("openAuthBtn").addEventListener("click", () => {
    document.getElementById("authModal").classList.remove("hidden");
  });
  document.getElementById("loginTabBtn").addEventListener("click", () => setAuthMode("login"));
  document.getElementById("registerTabBtn").addEventListener("click", () => setAuthMode("register"));

  document.getElementById("authForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const errEl = document.getElementById("authError");
    errEl.classList.add("hidden");
    const endpoint = state.authMode === "login" ? "/api/auth/login" : "/api/auth/register";
    try {
      const res = await api(endpoint, {
        method: "POST",
        body: JSON.stringify({
          username: document.getElementById("authUsername").value,
          password: document.getElementById("authPassword").value,
          target_lang: state.targetLang,
          default_percent: state.percent,
        }),
      });
      state.token = res.token;
      state.user = res.user;
      localStorage.setItem("pf_token", state.token);
      if (state.authMode === "login") {
        state.targetLang = res.user.target_lang;
        state.percent = res.user.default_percent;
        syncControlsUI();
      }
      updateAuthUI();
      await loadVocab();
      document.getElementById("authForm").reset();
      document.getElementById("authModal").classList.add("hidden");
      showToast(`Signed in as @${res.user.username}`);
    } catch (err) {
      errEl.textContent = err.message;
      errEl.classList.remove("hidden");
    }
  });

  document.getElementById("logoutBtn").addEventListener("click", async () => {
    await api("/api/auth/logout", { method: "POST" }).catch(() => {});
    state.token = null;
    state.user = null;
    localStorage.removeItem("pf_token");
    updateAuthUI();
    await loadVocab();
    showToast("Logged out");
  });

  // Vocab modal & flashcards
  document.getElementById("openVocabBtn").addEventListener("click", async () => {
    await loadVocab();
    document.getElementById("vocabModal").classList.remove("hidden");
  });

  document.getElementById("flashcardToggleBtn").addEventListener("click", () => {
    if (state.vocab.length === 0) return;
    const area = document.getElementById("flashcardArea");
    area.classList.toggle("hidden");
    state.flashcardRevealed = false;
    updateFlashcardView();
  });

  document.getElementById("flashcardBox").addEventListener("click", () => {
    state.flashcardRevealed = !state.flashcardRevealed;
    updateFlashcardView();
  });

  document.getElementById("prevCardBtn").addEventListener("click", () => {
    state.flashcardIdx -= 1;
    state.flashcardRevealed = false;
    updateFlashcardView();
  });

  document.getElementById("nextCardBtn").addEventListener("click", () => {
    state.flashcardIdx += 1;
    state.flashcardRevealed = false;
    updateFlashcardView();
  });
}

function setAuthMode(mode) {
  state.authMode = mode;
  document.getElementById("loginTabBtn").classList.toggle("active", mode === "login");
  document.getElementById("registerTabBtn").classList.toggle("active", mode === "register");
  const label = mode === "login" ? "Sign In" : "Create Account";
  document.getElementById("authModalTitle").textContent = label;
  document.getElementById("authSubmitBtn").textContent = label;
}

function wireLiveDetect(textareaId, badgeId) {
  let timer = null;
  document.getElementById(textareaId).addEventListener("input", (e) => {
    const val = e.target.value.trim();
    const badge = document.getElementById(badgeId);
    if (val.length < 8) {
      badge.classList.add("hidden");
      return;
    }
    clearTimeout(timer);
    timer = setTimeout(async () => {
      try {
        const res = await api("/api/detect", { method: "POST", body: JSON.stringify({ text: val }) });
        badge.textContent = `Detected: ${res.name}`;
        badge.classList.remove("hidden");
      } catch {
        badge.classList.add("hidden");
      }
    }, 450);
  });
}

init();
