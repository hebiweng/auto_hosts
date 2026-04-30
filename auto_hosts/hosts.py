from __future__ import annotations

import os
import platform
import socket
import ssl
from ipaddress import ip_address

from .state import TaskState


def get_system_hosts_path() -> str | None:
    system = platform.system()
    if system == "Windows":
        return r"C:\Windows\System32\drivers\etc\hosts"
    if system in {"Darwin", "Linux"}:
        return "/etc/hosts"
    return None


def parse_hosts_lines(lines: list[str]) -> list[tuple[str, str, str]]:
    valid = []
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        parts = stripped.split()
        if len(parts) >= 2:
            valid.append((parts[0], parts[1], stripped))
    return valid


def _check_port(args: tuple[str, int, float, int]) -> int | None:
    ip, port, timeout, family = args
    target = (ip, port, 0, 0) if family == socket.AF_INET6 else (ip, port)
    try:
        with socket.socket(family, socket.SOCK_STREAM) as sock:
            sock.settimeout(timeout)
            if sock.connect_ex(target) == 0:
                return port
    except OSError:
        pass
    return None


def check_https_alive(ip: str, timeout: float = 3.0) -> bool:
    try:
        parsed = ip_address(ip)
    except ValueError:
        return False
    family = socket.AF_INET6 if parsed.version == 6 else socket.AF_INET
    sock = socket.socket(family, socket.SOCK_STREAM)
    sock.settimeout(timeout)
    try:
        if sock.connect_ex((ip, 443)) != 0:
            return False
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        with ctx.wrap_socket(sock, server_hostname=None) as ssock:
            ssock.do_handshake()
            return True
    except (OSError, ValueError, ssl.SSLError):
        return False
    finally:
        sock.close()


def check_ip_alive(ip: str, timeout: float = 2) -> bool:
    try:
        parsed_ip = ip_address(ip)
    except ValueError:
        return False

    family = socket.AF_INET6 if parsed_ip.version == 6 else socket.AF_INET
    ports = (22, 80, 443, 8080, 8443)

    from concurrent.futures import ThreadPoolExecutor, as_completed

    with ThreadPoolExecutor(max_workers=len(ports)) as executor:
        futures = {
            executor.submit(_check_port, (ip, port, timeout, family)): port
            for port in ports
        }
        for future in as_completed(futures):
            if future.result() is not None:
                return True
    return False


def _check_entry(entry: tuple[str, str, str]) -> dict | None:
    ip, domain, raw_line = entry
    try:
        parsed = ip_address(ip)
        if parsed.is_loopback or parsed.is_multicast or parsed.is_unspecified or ip == "255.255.255.255":
            return None
    except ValueError:
        return None
    if not check_ip_alive(ip):
        return {"type": "local", "ip": ip, "domain": domain, "raw": raw_line}
    return None


def check_local_hosts_invalid(state: TaskState) -> None:
    state.invalid_hosts = []
    hosts_path = get_system_hosts_path()
    if not hosts_path or not os.path.exists(hosts_path):
        state.append_log("未找到本地 Hosts 文件，跳过失效检测")
        return

    state.append_log("")
    state.append_log("开始检测本地 Hosts 中失效的 IP 地址...")
    with open(hosts_path, "r", encoding="utf-8") as f:
        entries = parse_hosts_lines(f.readlines())

    if not entries:
        state.append_log("本地 Hosts 中无有效条目")
        return

    from concurrent.futures import ThreadPoolExecutor, as_completed

    with ThreadPoolExecutor(max_workers=min(len(entries), 20)) as executor:
        futures = {executor.submit(_check_entry, entry): entry for entry in entries}
        for future in as_completed(futures):
            result = future.result()
            if result:
                state.invalid_hosts.append(result)
                state.append_log(f"失效地址：{result['ip']} -> {result['domain']}")

    if state.invalid_hosts:
        state.append_log(f"检测完成：共发现 {len(state.invalid_hosts)} 个失效 Hosts 地址")
    else:
        state.append_log("本地 Hosts 所有 IP 地址均可连通")


def delete_invalid_local_hosts(state: TaskState) -> bool:
    hosts_path = get_system_hosts_path()
    if not hosts_path or not os.path.exists(hosts_path):
        state.append_log("未找到本地 Hosts 文件，删除失败")
        return False

    try:
        with open(hosts_path, "r", encoding="utf-8") as f:
            lines = f.readlines()

        invalid_raw = {item["raw"] for item in state.invalid_hosts if item["type"] == "local"}
        new_lines = []
        for line in lines:
            stripped = line.strip()
            if stripped in invalid_raw:
                continue
            if stripped.startswith("#=====") and stripped.endswith("====="):
                continue
            new_lines.append(line)

        with open(hosts_path, "w", encoding="utf-8") as f:
            f.writelines(new_lines)

        state.append_log("已删除检测到的失效 Hosts 地址")
        return True
    except PermissionError:
        state.append_log("权限不足，无法删除失效 Hosts 地址，未执行删除操作")
        state.append_log("Windows 请以管理员身份运行；macOS/Linux 请使用 sudo 运行")
        return False
    except Exception as exc:
        state.append_log(f"删除失效 Hosts 失败：{exc}")
        return False


def write_local_hosts(state: TaskState, new_hosts_lines: list[str]) -> bool:
    hosts_path = get_system_hosts_path()
    if not hosts_path:
        state.append_log("不支持的操作系统，无法写入本地 Hosts")
        return False

    state.append_log(f"检测系统：{platform.system()}，Hosts 路径：{hosts_path}")

    domains_to_write = set()
    for line in new_hosts_lines:
        parts = line.strip().split()
        if len(parts) >= 2:
            domains_to_write.add(parts[1])

    if not domains_to_write:
        state.append_log("无有效域名，无需写入本地 Hosts")
        return True

    MARKER = "# ===== 自动写入可用 Hosts ====="

    try:
        keep_lines: list[str] = []
        updated_count = 0
        if os.path.exists(hosts_path):
            with open(hosts_path, "r", encoding="utf-8") as f:
                for line in f:
                    stripped = line.strip()
                    if stripped == MARKER:
                        continue
                    if stripped and not stripped.startswith("#"):
                        parts = stripped.split()
                        if len(parts) >= 2 and parts[1] in domains_to_write:
                            updated_count += 1
                            continue
                    keep_lines.append(line.rstrip("\n"))

        if updated_count > 0:
            state.append_log(f"更新已有 Hosts 条目：{updated_count} 个域名")

        with open(hosts_path, "w", encoding="utf-8") as f:
            for line in keep_lines:
                f.write(line + "\n")
            f.write(f"\n{MARKER}\n")
            for line in new_hosts_lines:
                f.write(line.strip() + "\n")

        state.append_log(f"本地 Hosts 写入完成：{len(new_hosts_lines)} 条")
        return True
    except PermissionError:
        state.append_log("权限不足，无法写入本地 Hosts，未执行写入操作")
        state.append_log("Windows 请以管理员身份运行；macOS/Linux 请使用 sudo 运行")
        return False
    except Exception as exc:
        state.append_log(f"写入本地 Hosts 失败：{exc}")
        return False
