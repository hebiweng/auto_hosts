from __future__ import annotations

import time

from .config import csv_values
from .dns_checker import device_footer, hosts_lines_for, resolve_domain
from .hosts import check_local_hosts_invalid, write_local_hosts
from .notifications import send_notice
from .server_sync import sync_server_hosts
from .state import TaskState


def generate_hosts(state: TaskState, config: dict) -> None:
    state.reset_for_run()
    task_start = time.monotonic()

    try:
        dns_servers = csv_values(config.get("dns_servers"))
        domains = csv_values(config.get("domains"))
        query_timeout = float(config.get("connect_timeout", 5))

        state.append_log("=" * 60)
        state.append_log("启动 Hosts 解析任务")
        state.append_log("=" * 60)

        if not dns_servers:
            state.append_log("未选择 DNS 服务器，任务停止")
            return
        if not domains:
            state.append_log("未填写待检测域名，任务停止")
            return

        state.append_log("")
        state.append_log(f"DNS 服务器：{len(dns_servers)} 个")
        for dns_server in dns_servers:
            state.append_log(f"  -> {dns_server}")

        state.append_log("")
        state.append_log(f"域名：{len(domains)} 个")
        for domain in domains:
            state.append_log(f"  -> {domain}")
        state.append_log(f"DNS 查询超时：{query_timeout:g} 秒")

        state.append_log("")
        state.append_log("-" * 60)
        state.append_log("开始解析 A / AAAA 记录...")
        state.append_log("-" * 60)

        resolutions = []
        for domain in domains:
            if state.cancel_event.is_set():
                state.append_log("")
                state.append_log("任务已被用户取消")
                break
            state.append_log("")
            state.append_log(f"解析域名：{domain}")
            resolution = resolve_domain(domain, dns_servers, timeout=query_timeout, cancel_event=state.cancel_event)
            if state.cancel_event.is_set():
                state.append_log("")
                state.append_log("任务已被用户取消")
                break
            resolutions.append(resolution)

            for query in resolution.queries:
                label = f"{query.source} {query.dns_server} {query.record_type}"
                if query.error:
                    state.append_log(f"  {label}：失败，{query.error}")
                elif query.addresses:
                    state.append_log(f"  {label}：{', '.join(query.addresses)}")
                else:
                    state.append_log(f"  {label}：无记录")

            grouped = resolution.addresses_by_type()
            state.append_log(f"  汇总 A：{', '.join(grouped['A']) if grouped['A'] else '无'}")
            state.append_log(f"  汇总 AAAA：{', '.join(grouped['AAAA']) if grouped['AAAA'] else '无'}")

        result_lines = hosts_lines_for(resolutions)
        state.hosts_lines = result_lines
        result = "# 自动生成 Hosts（DNS A/AAAA 解析结果）\n" + "\n".join(result_lines) + device_footer()
        state.set_result(result)

        if config["save_local"] == "1":
            save_path = config["save_path"]
            if save_path in (r"C:\Windows\System32\drivers\etc\hosts", "/etc/hosts"):
                state.append_log("")
                state.append_log("警告：保存路径与系统 Hosts 文件路径相同，建议改用\"写入本地 Hosts\"功能以避免格式冲突")
            try:
                with open(save_path, "w", encoding="utf-8") as f:
                    f.write(result)
                state.append_log("")
                state.append_log(f"结果已保存到本地文件：{save_path}")
            except Exception as exc:
                state.append_log(f"本地文件保存失败：{exc}")

        if config["write_local_hosts"] == "1":
            state.append_log("")
            state.append_log("开始写入本地系统 Hosts...")
            write_local_hosts(state, result_lines)

        if state.cancel_event.is_set():
            state.append_log("")
            state.append_log("任务已被用户取消，跳过后续同步、通知及失效检测")
        else:
            sync_server_hosts(state, config, result)
            send_notice(config=config, state=state, title="Hosts 解析完成", content=f"解析 IP：{len(result_lines)} 个")

            if config["write_local_hosts"] == "1" or config["nas_enable"] == "1":
                check_local_hosts_invalid(state)
            else:
                state.append_log("")
                state.append_log("未启用本地 Hosts 写入或服务器同步，跳过失效 Hosts 检测")

        state.append_log("")
        state.append_log(f"任务完成，生成 Hosts 条目：{len(result_lines)} 条，总耗时 {time.monotonic() - task_start:.2f}s")
    except Exception as exc:
        state.append_log("")
        state.append_log(f"任务执行失败：{exc}")
    finally:
        state.finish_run()
