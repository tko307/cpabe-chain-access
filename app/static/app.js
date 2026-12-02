const $ = (id) => document.getElementById(id);

async function api(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(body.detail || `HTTP ${response.status}`);
  }
  return body;
}

function setResult(id, value, isError = false) {
  const node = $(id);
  node.textContent = typeof value === "string" ? value : JSON.stringify(value, null, 2);
  node.style.color = isError ? "var(--danger)" : "var(--text)";
}

function jsonValue(id) {
  try {
    return JSON.parse($(id).value.trim());
  } catch {
    throw new Error("元数据必须是合法 JSON");
  }
}

function splitAttrs(value) {
  return value
    .split(",")
    .map((item) => item.trim())
    .filter(Boolean);
}

async function loadAttributes() {
  const attrs = await api("/api/attributes");
  const box = $("attribute-options");
  box.innerHTML = "";
  for (const attr of attrs) {
    const label = document.createElement("label");
    const input = document.createElement("input");
    input.type = "checkbox";
    input.value = attr;
    if (attr === "department:dispatch" || attr === "role:operator") {
      input.checked = true;
    }
    label.append(input, document.createTextNode(attr));
    box.append(label);
  }
}

async function loadRecords() {
  const records = await api("/api/records");
  const tbody = $("records-body");
  const select = $("decrypt-record");
  tbody.innerHTML = "";
  select.innerHTML = "";
  for (const record of records) {
    const tr = document.createElement("tr");
    const values = [
      record.chain_index,
      record.record_id,
      record.policy,
      record.block_hash,
    ];
    for (const value of values) {
      const td = document.createElement("td");
      td.textContent = value;
      tr.append(td);
    }
    tbody.append(tr);
    const option = document.createElement("option");
    option.value = record.record_id;
    option.textContent = `${record.chain_index} · ${record.record_id.slice(0, 12)}`;
    select.append(option);
  }
}

async function refreshHealth() {
  const health = await api("/api/health");
  $("health-status").textContent = health.chain_valid ? "链状态正常" : "链完整性异常";
  $("backend-name").textContent = `加密引擎：${health.cpabe_backend}`;
}

async function runAttack(type) {
  try {
    const result = await api("/api/attacks/simulate", {
      method: "POST",
      body: JSON.stringify({ attack_type: type }),
    });
    setResult("attack-result", result);
  } catch (error) {
    setResult("attack-result", error.message, true);
  }
}

$("issue-keys").addEventListener("click", async () => {
  const attrs = [...document.querySelectorAll("#attribute-options input:checked")].map(
    (input) => input.value
  );
  try {
    const result = await api(`/api/users/${encodeURIComponent($("user-id").value)}/keys`, {
      method: "POST",
      body: JSON.stringify({ attributes: attrs }),
    });
    setResult("decrypt-result", result);
  } catch (error) {
    setResult("decrypt-result", error.message, true);
  }
});

$("encrypt").addEventListener("click", async () => {
  try {
    const result = await api("/api/encrypt", {
      method: "POST",
      body: JSON.stringify({
        data: $("plaintext").value,
        policy: $("encrypt-policy").value,
        metadata: jsonValue("metadata"),
      }),
    });
    setResult("decrypt-result", result);
    await loadRecords();
  } catch (error) {
    setResult("decrypt-result", error.message, true);
  }
});

$("decrypt").addEventListener("click", async () => {
  try {
    const result = await api("/api/decrypt", {
      method: "POST",
      body: JSON.stringify({
        record_id: $("decrypt-record").value,
        user_id: $("decrypt-user").value,
      }),
    });
    setResult("decrypt-result", result, !result.success);
  } catch (error) {
    setResult("decrypt-result", error.message, true);
  }
});

$("verify-chain").addEventListener("click", async () => {
  const result = await api("/api/chain/verify");
  const notice = $("chain-notice");
  notice.textContent = result.valid
    ? `链完整，共 ${result.blocks} 个区块，末块 ${result.last_hash}`
    : `链异常：${result.broken_blocks.join(", ")}`;
  notice.className = `notice ${result.valid ? "ok" : "error"}`;
});

$("validate-policy-btn").addEventListener("click", async () => {
  try {
    const result = await api("/api/policy/validate", {
      method: "POST",
      body: JSON.stringify({
        policy: $("validate-policy").value,
        attributes: splitAttrs($("validate-attrs").value),
      }),
    });
    setResult("validate-result", result);
  } catch (error) {
    setResult("validate-result", error.message, true);
  }
});

$("attack-all").addEventListener("click", () => runAttack("all"));
$("attack-bypass").addEventListener("click", () => runAttack("policy_bypass"));
$("attack-forgery").addEventListener("click", () => runAttack("attribute_forgery"));
$("attack-tamper").addEventListener("click", () => runAttack("chain_tamper"));

async function init() {
  try {
    await loadAttributes();
    await loadRecords();
    await refreshHealth();
  } catch (error) {
    $("health-status").textContent = "服务未就绪";
    $("health-status").style.color = "var(--danger)";
    setResult("attack-result", error.message, true);
  }
}

init();

