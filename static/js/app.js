const logBox = document.getElementById("log_content");
const resultBox = document.getElementById("result_content");
const startBtn = document.getElementById("start_btn");
let autoScrollLog = true;

logBox.addEventListener("scroll", () => {
    autoScrollLog = logBox.scrollTop + logBox.clientHeight >= logBox.scrollHeight - 10;
});

function refreshLog() {
    fetch("/log")
        .then((res) => res.text())
        .then((data) => {
            logBox.innerText = data || "暂无日志";
            if (autoScrollLog) logBox.scrollTop = logBox.scrollHeight;
        });
}

function refreshResult() {
    fetch("/result")
        .then((res) => res.text())
        .then((data) => {
            resultBox.innerText = data || "暂无结果";
        });
}

function refreshStatus() {
    fetch("/status")
        .then((res) => res.json())
        .then((data) => {
            startBtn.disabled = data.is_running;
            startBtn.innerText = data.is_running ? "运行中..." : "开始查找";
        });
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

function startTask() {
    startBtn.disabled = true;
    startBtn.innerText = "运行中...";
    fetch("/start", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(collectConfig()),
    }).then((res) => {
        if (!res.ok && res.status !== 409) {
            alert("任务启动失败，请查看日志或稍后再试");
        }
        refreshStatus();
    });
}

function deleteInvalidHosts() {
    if (!confirm("确定删除所有检测到的失效 Hosts 地址？")) return;
    fetch("/delete_invalid", { method: "POST" })
        .then((res) => res.json())
        .then((data) => alert(data.msg));
}

function copyResult() {
    navigator.clipboard.writeText(resultBox.innerText).then(() => {
        alert("已复制到剪贴板");
    });
}

refreshLog();
refreshResult();
refreshStatus();
setInterval(refreshLog, 500);
setInterval(refreshResult, 1000);
setInterval(refreshStatus, 1000);
