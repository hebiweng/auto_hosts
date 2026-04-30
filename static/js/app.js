const logBox = document.getElementById("log_content");
const resultBox = document.getElementById("result_content");
const startBtn = document.getElementById("start_btn");
const cancelBtn = document.getElementById("cancel_btn");
const writeLocalBtn = document.getElementById("write_local_btn");
let autoScrollLog = true;
let pollTimers = [];
let pollRunning = false;
let thisRunWroteLocal = false;

logBox.addEventListener("scroll", () => {
    autoScrollLog = logBox.scrollTop + logBox.clientHeight >= logBox.scrollHeight - 10;
});

function refreshLog() {
    fetch("/log")
        .then((res) => res.text())
        .then((data) => {
            logBox.innerText = data || "暂无日志";
            if (autoScrollLog) logBox.scrollTop = logBox.scrollHeight;
        })
        .catch(() => { logBox.innerText = "日志加载失败"; });
}

function refreshResult() {
    fetch("/result")
        .then((res) => res.text())
        .then((data) => {
            resultBox.innerText = data || "暂无结果";
            const hasResult = data && data !== "暂无结果" && !data.startsWith("加载");
            writeLocalBtn.hidden = !hasResult || thisRunWroteLocal;
        })
        .catch(() => { resultBox.innerText = "结果加载失败"; });
}

function refreshStatus() {
    fetch("/status")
        .then((res) => res.json())
        .then((data) => {
            const running = data.is_running;
            startBtn.disabled = running;
            cancelBtn.hidden = !running;
            startBtn.innerText = running ? "运行中..." : "开始查找";
            if (!running && pollRunning) stopPolling();
        })
        .catch(() => {});
}

function startPolling() {
    if (pollRunning) return;
    pollRunning = true;
    pollTimers.push(setInterval(refreshLog, 500));
    pollTimers.push(setInterval(refreshResult, 1000));
    pollTimers.push(setInterval(refreshStatus, 1000));
}

function stopPolling() {
    pollRunning = false;
    pollTimers.forEach(clearInterval);
    pollTimers = [];
}

document.querySelectorAll(".dns-all-check").forEach((item) => {
    item.addEventListener("change", function () {
        document.querySelectorAll(`.dns-check.${this.dataset.group}`).forEach((cb) => {
            cb.checked = this.checked;
        });
    });
});

document.querySelectorAll(".dns-check").forEach((item) => {
    item.addEventListener("change", function () {
        const group = this.dataset.group;
        const children = [...document.querySelectorAll(`.dns-check.${group}`)];
        const parent = document.querySelector(`.dns-all-check[data-group="${group}"]`);
        parent.checked = children.every((cb) => cb.checked);
        parent.indeterminate = !parent.checked && children.some((cb) => cb.checked);
    });
});

function getSelectedDns() {
    let dnsArr = [];
    document.querySelectorAll(".dns-check:checked").forEach((cb) => dnsArr.push(cb.value));
    const custom = document.getElementById("custom_dns").value.trim();
    if (custom) {
        dnsArr = dnsArr.concat(custom.split(",").map((x) => x.trim()).filter(Boolean));
    }
    return [...new Set(dnsArr)].join(",");
}

function readCheckbox(id) {
    return document.getElementById(id).checked ? "1" : "0";
}

function readValue(id) {
    return document.getElementById(id).value;
}

function collectConfig() {
    return {
        dns_servers: getSelectedDns(),
        domains: readValue("domains"),
        connect_timeout: readValue("connect_timeout"),
        write_local_hosts: readCheckbox("write_local_hosts"),
        save_local: readCheckbox("save_local"),
        save_path: readValue("save_path"),
        nas_enable: readCheckbox("nas_enable"),
        nas_ip: readValue("nas_ip"),
        nas_port: readValue("nas_port"),
        nas_user: readValue("nas_user"),
        nas_pwd: readValue("nas_pwd"),
        nas_key_file: readValue("nas_key_file"),
        nas_hosts_path: readValue("nas_hosts_path"),
        bark_enable: readCheckbox("bark_enable"),
        bark_key: readValue("bark_key"),
        bark_api: readValue("bark_api"),
        mail_enable: readCheckbox("mail_enable"),
        mail_smtp: readValue("mail_smtp"),
        mail_port: readValue("mail_port"),
        mail_user: readValue("mail_user"),
        mail_pwd: readValue("mail_pwd"),
        mail_to: readValue("mail_to"),
    };
}

function validateConfig(cfg) {
    if (!cfg.domains.trim()) {
        alert("请填写至少一个域名");
        return false;
    }
    if (!cfg.dns_servers.trim()) {
        alert("请选择至少一个 DNS 服务器");
        return false;
    }
    const timeout = parseFloat(cfg.connect_timeout);
    if (isNaN(timeout) || timeout <= 0 || timeout > 30) {
        alert("DNS 查询超时必须在 0.5~30 秒之间");
        return false;
    }
    const customDns = document.getElementById("custom_dns").value.trim();
    if (customDns) {
        const invalid = customDns.split(",").map((x) => x.trim()).filter((x) => x && !/^\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}$/.test(x));
        if (invalid.length) {
            alert("自定义 DNS 包含无效 IP: " + invalid.join(", "));
            return false;
        }
    }
    return true;
}

function startTask() {
    const cfg = collectConfig();
    if (!validateConfig(cfg)) return;
    thisRunWroteLocal = cfg.write_local_hosts === "1";
    writeLocalBtn.hidden = true;
    startBtn.disabled = true;
    cancelBtn.hidden = false;
    startBtn.innerText = "运行中...";
    startPolling();
    fetch("/start", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(cfg),
    }).then((res) => {
        if (!res.ok && res.status !== 409) {
            res.text().then((msg) => alert("任务启动失败：" + msg));
        } else if (res.status === 409) {
            res.json().then((d) => alert(d.message));
        }
        refreshStatus();
    }).catch(() => {
        alert("网络请求失败，请确认服务已启动");
        startBtn.disabled = false;
        cancelBtn.hidden = true;
        startBtn.innerText = "开始查找";
        stopPolling();
    });
}

function cancelTask() {
    fetch("/cancel", { method: "POST" })
        .then((res) => res.json())
        .then((data) => {
            if (data.status === "ok") {
                startBtn.disabled = true;
                cancelBtn.hidden = true;
            }
        })
        .catch(() => {});
}

function deleteInvalidHosts() {
    if (!confirm("确定删除所有检测到的失效 Hosts 地址？")) return;
    fetch("/delete_invalid", { method: "POST" })
        .then((res) => res.json())
        .then((data) => alert(data.msg))
        .catch(() => alert("请求失败，请确认服务已启动"));
}

function copyResult() {
    navigator.clipboard.writeText(resultBox.innerText).then(() => {
        alert("已复制到剪贴板");
    }).catch(() => {
        alert("复制失败，请手动复制");
    });
}

function writeLocalHosts() {
    if (!confirm("确定将当前解析结果写入本地系统 Hosts 文件？")) return;
    fetch("/write_local", { method: "POST" })
        .then((res) => res.json())
        .then((data) => {
            alert(data.msg);
            if (data.ok) writeLocalBtn.hidden = true;
        })
        .catch(() => alert("请求失败，请确认服务已启动"));
}

function initDnsCheckboxes() {
    if (!SAVED_DNS) return;
    const savedIps = new Set(SAVED_DNS.split(",").map(s => s.trim()).filter(Boolean));
    if (savedIps.size === 0) return;

    const allGroupIps = new Set();
    document.querySelectorAll(".dns-check").forEach(cb => {
        if (savedIps.has(cb.value)) {
            cb.checked = true;
        } else {
            cb.checked = false;
        }
        allGroupIps.add(cb.value);
    });

    const customIps = [...savedIps].filter(ip => !allGroupIps.has(ip));
    document.getElementById("custom_dns").value = customIps.join(", ");

    document.querySelectorAll(".dns-all-check").forEach(parent => {
        const group = parent.dataset.group;
        const children = [...document.querySelectorAll(`.dns-check.${group}`)];
        parent.checked = children.every(cb => cb.checked);
        parent.indeterminate = !parent.checked && children.some(cb => cb.checked);
    });
}

initDnsCheckboxes();
refreshLog();
refreshResult();
refreshStatus();
