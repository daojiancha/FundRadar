"use strict";
const $ = (id) => document.getElementById(id);
const providers = {
  rules: ["本地规则"],
  deepseek: ["DeepSeek", "deepseek-flash", "deepseek-v4-pro"],
  qwen: ["通义千问", "qwen-plus", "qwen3.5-flash", "qwen3.7-plus"],
  ollama: ["Ollama", "qwen2.5:0.5b", "qwen3:8b", "deepseek-r1:7b"],
};
const names = {
  "SZ.000333": "美的集团",
  "SZ.000001": "平安银行",
  "SZ.300502": "新易盛",
  "SH.601998": "中信银行",
  "SH.601988": "中国银行",
  "SH.600519": "贵州茅台",
  "SH.600036": "招商银行",
  "SH.601318": "中国平安",
  "SH.601398": "工商银行",
  "SH.600000": "浦发银行",
  "SH.600900": "长江电力",
  "SH.603288": "海天味业",
  "F.110022": "易方达消费行业股票 A",
};
let state,
  keys,
  toastTimer,
  busy = false,
  reportFile;
function element(tag, text, cls) {
  const el = document.createElement(tag);
  if (text !== undefined) el.textContent = text;
  if (cls) el.className = cls;
  return el;
}
function toast(text, error = false) {
  clearTimeout(toastTimer);
  $("toast").textContent = text;
  $("toast").classList.toggle("error", error);
  $("toast").hidden = false;
  toastTimer = setTimeout(() => ($("toast").hidden = true), error ? 6000 : 3500);
}
async function post(action, payload = {}) {
  const res = await fetch("/api/" + action, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-FundRadar": document.querySelector("meta[name=csrf]").content,
    },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || "请求未通过，请刷新页面后重试");
  return data;
}
async function task(fn) {
  if (busy) return;
  busy = true;
  document.querySelector("main").inert = true;
  $("scheduleTab").disabled = true;
  $("reportTab").disabled = true;
  $("toast").hidden = true;
  try {
    await fn();
  } catch (e) {
    toast(e instanceof TypeError ? "请检查本机服务是否仍在运行" : e.message, true);
  } finally {
    busy = false;
    document.querySelector("main").inert = false;
    $("scheduleTab").disabled = false;
    $("reportTab").disabled = false;
  }
}
function summary() {
  const span = { 24: "24 小时", 72: "3 天", 168: "7 天" }[state.hours];
  $("summary").textContent =
    state.stocks.length +
    " 只股票 · " +
    (state.funds.length + state.chinaamc.length + state.bosera.length + state.public.length) +
    " 只基金　/　近 " +
    span +
    "　/　" +
    providers[state.provider][0];
  for (const b of $("hours").children) {
    b.classList.toggle("selected", Number(b.dataset.hours) === state.hours);
    b.setAttribute("aria-pressed", b.classList.contains("selected"));
  }
}
function drawList() {
  const box = $("assets");
  box.replaceChildren();
  for (const kind of ["stocks", "public", "funds", "chinaamc", "bosera"]) {
    state[kind].forEach((id) => {
      const line = element("div", undefined, "row");
      const fund = kind !== "stocks";
      const sz = id.startsWith("SZ.");
      const manager = {public:"天天基金", funds:"易方达基金", chinaamc:"华夏基金", bosera:"博时基金"}[kind];
      const name = kind === "bosera" ? (id === "F.050001" ? "博时价值增长" : manager) :
        kind === "chinaamc" && id === "F.000001"
          ? "华夏成长混合"
          : kind === "chinaamc"
            ? manager
            : names[id];
      line.append(
        element(
          "span",
          fund ? "基" : sz ? "深" : "沪",
          fund ? "badge fund" : sz ? "badge sz" : "badge",
        ),
        element("strong", name || (fund ? manager : sz ? "深市股票" : "沪市股票")),
        element("code", id.slice(-6)),
      );
      const remove = element("button", undefined, "plain");
      remove.innerHTML = '<svg><use href="#close"/></svg>';
      remove.setAttribute("aria-label", "移除 " + id);
      remove.onclick = () => {
        state[kind] = state[kind].filter((v) => v !== id);
        drawList();
      };
      if (fund) {
        const changes = element("button", "两季变化", "plain quarterButton");
        changes.onclick = () => showChanges(id.slice(-6), false);
        line.append(changes);
      }
      line.append(remove);
      box.append(line);
    });
  }
  $("count").textContent = box.childElementCount;
  if (!box.childElementCount)
    box.append(element("p", "还没有自选，输入代码添加第一只股票或基金。", "muted"));
  $("sourceHint").textContent =
    state.funds.length + state.chinaamc.length + state.bosera.length + state.public.length
      ? "生成时同步基金前十大持仓，匹配其中的沪深公告。"
      : "支持沪深 A 股。通用基金通过天天基金核对沪深前十持仓。";
  summary();
}
$("kind").onchange = () => {
  $("ticker").placeholder = {
    stocks: "输入 6 位股票代码",
    public: "通用代码，如 161725",
    funds: "易方达代码，如 110022",
    chinaamc: "华夏代码，如 000001",
    bosera: "博时代码，如 050001",
  }[$("kind").value];
  $("ticker").focus();
};
$("addForm").onsubmit = (e) => {
  e.preventDefault();
  const code = $("ticker").value.trim(),
    kind = $("kind").value,
    stock = kind === "stocks";
  if (!/^\d{6}$/.test(code) || (stock && !/^(6|00|30)/.test(code)))
    return toast(
      stock ? "请填写 6、00 或 30 开头的 6 位股票代码" : "请填写所选基金公司的 6 位基金代码",
      true,
    );
  const id = (stock ? (code.startsWith("6") ? "SH." : "SZ.") : "F.") + code;
  const current = stock ? state.stocks : [...state.funds, ...state.chinaamc, ...state.bosera, ...state.public];
  if (current.includes(id)) return toast("已在自选列表中", true);
  if (current.length >= (stock ? 20 : 5)) return toast("最多添加 20 只股票和 5 只基金", true);
  state[kind].push(id);
  $("ticker").value = "";
  drawList();
  $("assets").scrollTop = $("assets").scrollHeight;
};
$("pdf").onchange = () => {
  $("bodyHint").hidden = $("pdf").checked;
  $("issuerPdf").disabled = !$("pdf").checked;
  if (!$("pdf").checked) $("issuerPdf").checked = false;
};
function drawModel() {
  $("bodyHint").hidden = $("pdf").checked;
  const p = state.provider,
    cloud = p === "deepseek" || p === "qwen";
  for (const btn of $("models").children) {
    const selected = btn.dataset.provider === p;
    btn.classList.toggle("selected", selected);
    btn.setAttribute("aria-pressed", selected);
  }
  $("rulesInfo").hidden = p !== "rules";
  $("aiSettings").hidden = p === "rules";
  $("cloud").hidden = !cloud;
  $("local").hidden = p !== "ollama";
  $("modelList").replaceChildren(...providers[p].slice(1).map((name) => new Option(name, name)));
  $("model").value = state.model;
  $("consent").checked = state.consent;
  $("getKey").href =
    p === "deepseek"
      ? "https://platform.deepseek.com/api_keys"
      : "https://bailian.console.aliyun.com/";
  $("terms").textContent =
    "同意将有权处理的公告候选句（含补充正文）和核对主题发送给" +
    providers[p][0] +
    "。测试和解读可能计费，不附持仓表。";
  $("apiKey").value = "";
  $("apiKey").type = "password";
  $("reveal").setAttribute("aria-label", "显示密钥");
  $("apiKey").placeholder = keys[p] ? "已检测到环境变量，可留空" : "密钥仅本页使用，刷新后需重填";
  $("result").textContent = "";
  summary();
}
for (const btn of $("models").children)
  btn.onclick = () => {
    const provider = btn.dataset.provider;
    if (provider === state.provider) return;
    Object.assign(state, { provider, model: providers[provider][1] || "", consent: false });
    drawModel();
  };
$("reveal").onclick = () => {
  const hide = $("apiKey").type === "text";
  $("apiKey").type = hide ? "password" : "text";
  $("reveal").setAttribute("aria-label", hide ? "显示密钥" : "隐藏密钥");
};
for (const field of ["apiKey", "model", "consent"])
  $(field).oninput = () => {
    $("result").textContent = "";
  };
for (const b of $("hours").children)
  b.onclick = () => {
    state.hours = Number(b.dataset.hours);
    summary();
  };
function configure(action) {
  return task(async () => {
    const isCloud = !$("cloud").hidden;
    state.model = $("model").value.trim();
    state.pdf = $("pdf").checked;
    state.issuer_pdf = state.pdf && $("issuerPdf").checked;
    state.ocr = $("ocr").checked;
    state.consent = isCloud && $("consent").checked;
    if (action !== "test" && !(state.stocks.length + state.funds.length + state.chinaamc.length + state.bosera.length + state.public.length))
      throw new Error("请先添加至少一个关注标的");
    if (/^(sk[-_]|bearer )/i.test(state.model))
      throw new Error("模型名称疑似密钥，请填入 API Key 栏");
    if (state.provider !== "rules" && !state.model) throw new Error("请填写模型名称");
    if (isCloud && !state.consent) throw new Error("使用云模型前，请先确认发送范围和费用");
    const payload = { settings: state };
    if (action !== "save" && isCloud) payload.key = $("apiKey").value.trim();
    if (action === "save") {
      await post("save", payload);
      $("welcome").hidden = true;
      toast("配置已保存在本机。如修改了采集范围，请重新确认定时设置。");
      return;
    }
    if (action === "test") {
      $("result").textContent = "正在发送虚构测试句…";
      try {
        await post("test", payload);
        $("result").textContent = "连接成功，选句校验通过";
      } catch (e) {
        $("result").textContent = "测试未通过";
        throw e;
      }
      return;
    }
    const label = $("summary").textContent;
    $("summary").textContent = "正在查询公告并核对持仓，可能需要几分钟…";
    const btn = $("generate");
    btn.disabled = true;
    btn.firstChild.textContent = "生成中…";
    try {
      await showReport(await post("run", payload));
      $("welcome").hidden = true;
    } finally {
      btn.disabled = false;
      btn.firstChild.textContent = "保存并生成";
      $("summary").textContent = label;
    }
  });
}
$("quit").onclick = async () => {
  if (busy || !confirm("停止本机服务？已保存的配置和日报会保留。")) return;
  try {
    await post("quit", {});
    document.body.replaceChildren(element("p", "FundRadar 已停止。现在可以关闭此页面。", "stopped"));
  } catch {
    toast("退出失败，请检查启动窗口", true);
  }
};
$("saveSettings").onclick = () => configure("save");
$("check").onclick = () => configure("test");
$("generate").onclick = () => configure("run");
function navigate(daily, auto = false) {
  if (!auto) {
    $("hook").value = "";
    $("notifyConsent").checked = false;
  }
  $("automatic").hidden = !auto;
  $("scheduleTab").classList.toggle("active", auto);
  $("setup").hidden = daily || auto;
  $("daily").hidden = !daily;
  $("settingsTab").classList.toggle("active", !daily && !auto);
  $("reportTab").classList.toggle("active", daily);
  window.scrollTo(0, 0);
}
function attach(url) {
  const picker = element("input");
  picker.type = "file";
  picker.accept = ".pdf,.txt";
  picker.onchange = () =>
    task(async () => {
      const file = picker.files[0];
      if (!file) return;
      if (file.size > 8000000)
        throw new Error("文件过大，请选择 8 MB 以内的 PDF 或 2 MB 以内的文本");
      if (
        !confirm(
          "确认文件与该公告一致，且有权保存其文本？下次生成将优先使用此文本。授权云模型后，候选句可能发送至服务商。",
        )
      )
        return;
      const data = await new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(reader.result.split(",")[1]);
        reader.onerror = () => reject(new Error("读取失败"));
        reader.readAsDataURL(file);
      });
      await post("import", { url, data });
      toast("已在本机保存正文，请回到配置页重新生成");
    });
  picker.click();
}
async function showReport(data, keepPage = false) {
  if (!keepPage) {
    $("historyDay").value = "";
    archivePage = 1;
  }
  await timeline(data.id);
  navigate(true);
  reportFile = data;
  const r = data.report,
    box = $("content");
  box.replaceChildren();
  $("downloadReport").hidden = $("jsonDownload").hidden = !r;
  $("filters").hidden = !r?.events.length;
  $("query").value = "";
  $("pdfOnly").checked = false;
  $("freshOnly").checked = false;
  $("freshFilter").hidden = !Array.isArray(r?.new_events);
  $("noMatch").hidden = true;
  $("reportTitle").textContent = r?.mode === "demo" ? "示例日报" : data.historical ? "历史日报" : "我的日报";
  if (!r) {
    $("caption").textContent = "还没有生成日报。";
    const card = element("section", undefined, "card");
    const button = element("button", "预览示例");
    button.onclick = () => $("demo").click();
    card.append(
      element("h2", "先看看日报的样子"),
      element("p", "离线示例使用虚构数据，不会连接模型或访问公告来源。"),
      button,
    );
    box.append(card);
    return;
  }
  const demo = r.mode === "demo",
    timestamp = r.as_of.slice(0, 16).replace("T", " ");
  $("caption").textContent =
    timestamp + "（北京时间） · 近 " + r.hours + " 小时 · " + r.events.length + " 条关联公告";
  const intro = element("section", undefined, "card");
  if (r.new_events) $("caption").textContent += " · 本机新增 " + r.new_events.length + " 条";
  const incomplete =
    r.warnings.some((s) => s.includes("持仓同步失败")) ||
    r.uncovered.length ||
    r.missing_funds.length ||
    Object.values(r.source_status).some((v) => v.includes("failure"));
  intro.append(
    element(
      "h2",
      demo ? "离线示例 · 以下数据均为虚构" : incomplete ? "覆盖不完整，请核对来源" : "已完成采集",
    ),
  );
  if (!demo) {
    intro.append(
      element(
        "p",
        "沪市按入库时间、深市按公告时间筛选，零点记录可能只有日期。历史披露不代表实时持仓。",
      ),
    );
    if (r.events.length && !r.events.some((e) => e.excerpt)) {
      intro.append(element("p", "本次仅有标题，没有可供摘录的正文，未调用模型。"));
    }
    const details = element("details");
    details.open = Boolean(incomplete || r.warnings.length);
    details.append(element("summary", "来源状态与核对提醒"));
    const labels = {
      success: "正常",
      empty: "无记录",
      failure: "失败",
      partial_failure: "部分失败",
    };
    details.append(
      element(
        "p",
        Object.entries(r.source_status)
          .map(([s, v]) => s.replace("sse:", "") + " " + labels[v])
          .join(" · "),
      ),
    );
    for (const w of r.warnings) details.append(element("p", w, "warning"));
    intro.append(details);
  }
  box.append(intro);
  if (!r.events.length)
    intro.append(
      element(
        "p",
        incomplete ? "已覆盖范围内无匹配公告，请核对未覆盖的标的。" : "窗口内没有匹配公告。",
      ),
    );
  for (const e of r.events) {
    const card = element("section", undefined, "card");
    const when = new Date(e.published_at).toLocaleString("zh-CN", {
      timeZone: "Asia/Shanghai",
      hour12: false,
    });
    const type =
      e.mode === "ai_excerpt"
        ? "AI 辅助选句"
        : e.excerpt
          ? "规则摘录"
          : e.pdf_text
            ? "PDF 已解析，无可用摘录"
            : "仅标题";
    card.append(
      element(
        "small",
        [
          r.new_events?.includes(e.event_key) ? "● 新增" : "",
          e.stock_id,
          when,
          e.category,
          type,
          e.pdf_text && e.pages?.length
            ? "PDF 第 " + e.pages.join("、") + " 页"
            : e.local_text
              ? "本地正文"
              : "",
          e.source_date ? "公告日 " + e.source_date : "",
        ]
          .filter(Boolean)
          .join(" · "),
      ),
    );
    const title = element("h3"),
      link = element("a", e.title + (demo ? "" : " ↗"));
    if (!demo && e.url.startsWith("https://")) {
      link.href =
        (e.issuer_pdf_url || e.url) + (e.pdf_text && !e.local_text && e.pages?.length ? "#page=" + e.pages[0] : "");
      link.target = "_blank";
      link.rel = "noreferrer";
    }
    title.append(link);
    card.append(title);
    if (e.issuer_pdf_url) {
      const original = element("a", "上交所记录 ↗");
      original.href = e.url;
      original.rel = "noreferrer";
      original.target = "_blank";
      const source = element("p", "正文来自发行人官网 · ");
      source.append(original);
      card.append(source);
    }
    if (e.ocr_pages?.length)
      card.append(element("strong", "OCR 识别结果可能有误，请核对原图。", "warning"));
    if (e.direct) card.append(element("p", "来自我的自选股"));
    for (const h of e.holdings)
      card.append(
        element("p", h.fund_id + " · " + h.period_end + " 期末占基金净资产 " + h.weight_pct + "%"),
      );
    if (e.excerpt) card.append(element("blockquote", e.excerpt));
    if (e.numbers?.length)
      card.append(element("p", "原句数值 · " + e.numbers.join("、") + "（请核对主体和单位）"));
    if (e.previous) {
      const details = element("details");
      details.append(element("summary", "往期对照 · " + e.previous.title));
      details.append(element("blockquote", e.previous.excerpt));
      if (e.previous.url.startsWith("https://")) {
        const prior = element("a", "核对往期原文 ↗");
        prior.href = e.previous.url;
        prior.rel = "noreferrer";
        prior.target = "_blank";
        details.append(prior);
      }
      card.append(details);
    }
    if (e.related_correction)
      card.append(element("strong", "存在后发更正，请并列核对原文。", "warning"));
    card.append(element("p", "核对建议 · " + e.review));
    if (!demo && !data.historical && !e.conflict) {
      const button = element("button", "补充 PDF / TXT");
      button.onclick = () => attach(e.url);
      card.append(button);
    }
    card.classList.add("notice");
    box.append(card);
  }
  filterReport();
}
$("downloadReport").onclick = () => {
  const link = element("a");
  link.href = URL.createObjectURL(
    new Blob([reportFile.markdown], { type: "text/markdown;charset=utf-8" }),
  );
  link.download = downloadName(".md");
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 2000);
};
$("settingsTab").onclick = $("back").onclick = () => navigate(false);
$("demo").onclick = () => task(async () => showReport(await post("demo")));
$("reportTab").onclick = () => task(async () => showReport(await post("latest")));
$("guide").onclick = () => $("manual").showModal();
$("dismiss").onclick = () => $("manual").close();
task(async () => {
  const data = await post("load");
  $("welcome").hidden = !data.first;
  state = data.settings;
  drawGroups(data.profiles);
  keys = data.keys;
  $("pdf").checked = state.pdf;
  $("issuerPdf").checked = state.issuer_pdf;
  $("issuerPdf").disabled = !state.pdf;
  $("ocr").checked = data.ocr_ready && state.ocr;
  $("ocr").disabled = !data.ocr_ready;
  if (!data.ocr_ready) $("ocrInfo").textContent = "识别扫描件需以 --ocr 启动，详见使用指南。";

  drawList();
  drawModel();
});

let archivePage = 1;
const timestamp = (iso) => iso.slice(0, 16).replace("T", " ");
async function timeline(id, page = archivePage) {
  const list = await post("archive", { day: $("historyDay").value, page });
  archivePage = list.page;
  $("total").textContent = "共 " + list.total + " 份";
  $("pager").hidden = !list.more && archivePage === 1;
  $("older").disabled = archivePage === 1;
  $("newer").disabled = !list.more;
  $("pageNo").textContent = archivePage;
  const box = $("timeline");
  box.replaceChildren();
  if (!list.items.length) box.append(element("p", "暂无匹配的日报"));
  for (const item of list.items) {
    const btn = element("button");
    if (item.damaged) {
      btn.disabled = true;
      btn.textContent = item.id.slice(0, 8) + " · 文件损坏";
    } else {
      btn.setAttribute("aria-current", String(item.id === id));
      const note = item.demo ? "示例" : item.partial ? "覆盖不全" : "PDF " + item.pdf;
      btn.append(
        element("strong", timestamp(item.as_of)),
        element("small", item.hours + " 小时 · " + item.count + " 条 · " + note),
      );
      btn.onclick = () => task(async () => showReport(await post("read", { id: item.id }), true));
    }
    box.append(btn);
  }
}
function listPage(page) {
  return task(() => timeline(reportFile.id, page));
}
$("older").onclick = () => listPage(archivePage - 1);
$("newer").onclick = () => listPage(archivePage + 1);
$("historyDay").onchange = () => listPage(1);
$("allDays").onclick = () => {
  $("historyDay").value = "";
  listPage(1);
};
$("refreshList").onclick = $("openLatest").onclick = $("reportTab").onclick;
function filterReport() {
  const query = $("query").value.trim().toLowerCase();
  const events = reportFile.report.events;
  let hits = 0;
  document.querySelectorAll("#content .notice").forEach((card, index) => {
    const e = events[index];
    const fields = [e.title, e.stock_id, ...e.holdings.map((h) => h.fund_id)];
    card.hidden = ($("freshOnly").checked && !reportFile.report.new_events?.includes(e.event_key)) || ($("pdfOnly").checked && !e.pdf_text) ||
      !fields.some((field) => field.toLowerCase().includes(query));
    if (!card.hidden) hits++;
  });
  $("hits").textContent = hits + " / " + events.length;
  $("noMatch").hidden = !events.length || hits > 0;
}
$("query").oninput = $("freshOnly").onchange = $("pdfOnly").onchange = filterReport;
function downloadName(suffix) {
  return "FundRadar-" + (reportFile.id || "demo") + suffix;
}
$("jsonDownload").onclick = () => {
  const link = element("a");
  link.href = URL.createObjectURL(
    new Blob([JSON.stringify(reportFile.report, null, 2)], { type: "application/json" }),
  );
  link.download = downloadName(".json");
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 2000);
};

$("startDemo").onclick = $("demo").onclick;
$("skipIntro").onclick = () => task(async () => {
  await post("dismiss");
  $("welcome").hidden = true;
});
$("starter").onclick = () => {
  const stocks = [...new Set([...state.stocks, "SH.601988", "SH.601998", "SZ.000333"])];
  if (stocks.length > 20) return toast("最多添加 20 只股票，请先移除部分自选", true);
  state.stocks = stocks;
  state.hours = 168;
  $("pdf").checked = true;
  $("pdf").onchange();
  drawList();
  $("welcome").hidden = true;
  toast("已填入示例，回看近 7 天并提取 PDF。确认后可保存或生成。");
};

let savedPlan;
function enableFields() {
  const on = $("enablePlan").checked;
  $("at").disabled = $("weekdays").disabled = $("notify").disabled = !on;
  if (!on) $("notify").checked = false;
  $("botFields").hidden = !$("notify").checked;
  if (!$("notify").checked) {
    $("hook").value = "";
    $("notifyConsent").checked = false;
  }
  $("savePlan").disabled = on && !savedPlan.watch;
}
function applyPlan(data) {
  savedPlan = data;
  const { plan, watch, last } = data;
  $("enablePlan").checked = plan.enabled;
  $("at").value = plan.at;
  $("weekdays").value = plan.weekdays ? "week" : "all";
  $("notify").checked = plan.notify;
  $("notifyConsent").checked = false;
  $("hook").value = "";
  $("hookHint").textContent = (data.has_hook ? "留空使用已配置的地址。" : "请输入飞书机器人地址。") +
    "页面输入的地址仅本次服务有效。重启后请重新填写，或预设 FUNDRADAR_FEISHU_URL。";
  $("watchSummary").textContent = watch
    ? "已保存 · 近 " + data.hours + " 小时　" + [...watch.stocks, ...watch.funds].join("、")
    : "请先在雷达配置页保存自选，再启用定时。";
  $("planBadge").textContent = data.paused ? "待确认" : !plan.enabled ? "未启用" :
    data.missing_hook ? "通知待配置" : plan.notify ? "已启用通知" : "仅生成日报";
  $("due").textContent = data.paused ? "设置已变更，请重新保存" :
    data.next ? timestamp(data.next) : "暂无计划";
  const result = {claimed:"执行中或已中断",success:"完成",partial:"部分完成，请核对来源与通知",outage:"来源不可用",failed:"失败"};
  const delivery = {sent:"飞书已发送",failed:"发送失败",unknown:"回执不明",skipped:"未发送",unavailable:"缺少地址"};
  $("previous").textContent = last ? "上次 " + timestamp(last.at) + " · " +
    [result[last.result], delivery[last.delivery]].filter(Boolean).join(" · ") : "暂无定时运行记录";
  if (data.missing_hook) $("previous").textContent += "。原地址不可用，仅生成本地日报。";
  enableFields();
}
$("enablePlan").onchange = $("notify").onchange = enableFields;
$("scheduleTab").onclick = $("refreshPlan").onclick = () => task(async () => {
  applyPlan(await post("schedule"));
  navigate(false, true);
});
$("editWatch").onclick = $("settingsTab").onclick;
$("previewMessage").onclick = () => task(async () => {
  $("exampleMessage").textContent = "虚构示例 · 不会发送\n\n" + (await post("preview_digest")).text;
  $("exampleMessage").hidden = false;
});
$("savePlan").onclick = () => task(async () => {
  const enabled = $("enablePlan").checked,
    notify = enabled && $("notify").checked;
  if (enabled && !$("at").reportValidity()) return;
  if (notify && !$("notifyConsent").checked) return toast("请先确认群成员的接收范围", true);
  const webhook = $("hook").value.trim();
  $("hook").value = "";
  const data = await post("save_schedule", {
    revision: savedPlan.revision, enabled, at: enabled ? $("at").value : savedPlan.plan.at,
    weekdays: $("weekdays").value === "week",
    notify, consent: notify && $("notifyConsent").checked, webhook,
  });
  applyPlan(data);
  toast(enabled ? "已保存定时设置" : "已关闭定时和通知");
});

let groups = {};
function drawGroups(data, selected) {
  groups = data;
  const select = $("groupChoice");
  select.replaceChildren();
  for (const [name, portfolio] of Object.entries(groups)) {
    const size = Object.values(portfolio).flat().length;
    select.add(new Option(name + " · " + size + " 只", name, false, name === selected));
  }
  $("groupList").hidden = !select.length;
}
$("storeGroup").onclick = () => task(async () => {
  const name = $("groupName").value.trim();
  if (!name) throw new Error("请先填写组合名");
  const {stocks, funds, public: general, chinaamc, bosera} = state;
  const saved = await post("profile_save", {name, settings: {stocks, funds, public: general, chinaamc, bosera}});
  drawGroups(saved.profiles, name);
  $("groupName").value = "";
  toast("已保存组合。当前监控范围不变。");
});
$("useGroup").onclick = () => {
  const name = $("groupChoice").value;
  if (!Object.hasOwn(groups, name)) return;
  Object.assign(state, structuredClone(groups[name]));
  drawList();
  toast("已载入「" + name + "」。保存配置后重新确认定时计划。");
};
$("dropGroup").onclick = () => task(async () => {
  const name = $("groupChoice").value;
  if (!confirm("删除「" + name + "」的组合副本？已保存的监控配置和日报将保留。")) return;
  drawGroups((await post("profile_delete", {name})).profiles);
});
$("quarterClose").onclick = () => $("quarterPanel").close();
$("quarterDemo").onclick = () => showChanges("000011", true);
function showChanges(fund_code, demo) {
  if (!demo && !confirm("将向新浪财经发送基金代码 " + fund_code + "，核对该基金最近两个季度的前十名单。继续？")) return;
  task(async () => {
    const panel = $("quarterPanel"), body = $("quarterBody");
    $("quarterTitle").textContent = (demo ? "虚构演示 · " : "") + fund_code + " · 重仓股变化";
    body.replaceChildren(element("p", "正在核对两个季度的名单…"));
    panel.showModal();
    let data;
    try {
      data = await post("quarters", {fund_code, demo, network: !demo});
    } catch (error) {
      panel.close();
      throw error;
    }
    body.replaceChildren();
    if (data.partial) {
      body.append(element("p", data.warning));
      return;
    }
    const {entered, exited, retained} = data.counts;
    body.append(element("p", data.periods.join("  →  "), "muted"));
    const band = element("div", undefined, "quarterStats");
    for (const [title, count] of [["进入前十",entered],["退出前十",exited],["两期均在",retained]]) {
      const cell = element("div", title);
      cell.append(element("strong", count));
      band.append(cell);
    }
    body.append(band);
    const table = element("table");
    const header = table.insertRow();
    for (const title of ["股票", "名单", "上期", "本期", "百分点"]) header.append(element("th", title));
    for (const item of data.items) {
      const tr = table.insertRow();
      const percent = (v) => v === null ? "—" : v + "%";
      const pp = item.delta_pp;
      for (const txt of [item.stock_id, {entered:"进入",exited:"退出",retained:"均在"}[item.status],
        percent(item.before_pct), percent(item.after_pct), pp === null ? "—" : (+pp > 0 ? "+" : "") + pp])
        tr.insertCell().textContent = txt;
    }
    body.append(table, element("p", data.warning,"muted"));
    if (!demo) {
      const link = element("a", "新浪财经 · 核对原始持仓表 ↗");
      link.href = data.source;
      link.target = "_blank";
      link.rel = "noreferrer";
      body.append(link);
    }
  });
}
