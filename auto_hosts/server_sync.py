from __future__ import annotations

import paramiko

from .state import TaskState


def sync_server_hosts(state: TaskState, config: dict, content: str) -> None:
    if config["nas_enable"] != "1":
        state.append_log("未启用服务器 Hosts 同步")
        return

    try:
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        ssh.connect(
            config["nas_ip"],
            int(config["nas_port"]),
            config["nas_user"],
            config["nas_pwd"],
            timeout=8,
        )
        with ssh.open_sftp().open("/etc/hosts", "w") as f:
            f.write(content)
        ssh.close()
        state.append_log("服务器 Hosts 同步完成")
    except Exception as exc:
        state.append_log(f"服务器 Hosts 同步失败：{exc}")
