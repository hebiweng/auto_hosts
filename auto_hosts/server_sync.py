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
        state.append_log("警告：SSH 主机密钥验证已跳过，存在中间人攻击风险")
        key_file = config.get("nas_key_file", "")
        if key_file:
            key = paramiko.RSAKey.from_private_key_file(key_file)
            ssh.connect(
                config["nas_ip"],
                int(config["nas_port"]),
                config["nas_user"],
                pkey=key,
                timeout=8,
            )
        else:
            ssh.connect(
                config["nas_ip"],
                int(config["nas_port"]),
                config["nas_user"],
                config["nas_pwd"],
                timeout=8,
            )
        sftp = ssh.open_sftp()
        try:
            remote_path = config.get("nas_hosts_path") or "/etc/hosts"
            with sftp.open(remote_path, "w") as f:
                f.write(content)
        finally:
            sftp.close()
        ssh.close()
        state.append_log("服务器 Hosts 同步完成")
    except Exception as exc:
        state.append_log(f"服务器 Hosts 同步失败：{exc}")
