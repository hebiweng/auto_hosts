from __future__ import annotations

import threading

from flask import Blueprint, Response, current_app, jsonify, render_template, request

from .config import DNS_GROUPS, load_user_config, normalize_config, save_user_config
from .hosts import delete_invalid_local_hosts
from .state import TaskState
from .tasks import generate_hosts

bp = Blueprint("main", __name__)


def get_state() -> TaskState:
    return current_app.extensions["task_state"]


@bp.route("/")
def index():
    return render_template(
        "index.html",
        default=load_user_config(),
        dns_groups=DNS_GROUPS,
    )


@bp.route("/start", methods=["POST"])
def start():
    state = get_state()
    if state.is_running:
        return jsonify({"status": "running", "message": "任务正在运行中"}), 409

    config = normalize_config(request.get_json(silent=True))
    save_user_config(config)
    thread = threading.Thread(target=generate_hosts, args=(state, config), daemon=True)
    thread.start()
    return jsonify({"status": "ok"})


@bp.route("/status")
def status():
    state = get_state()
    return jsonify({"is_running": state.is_running})


@bp.route("/log")
def get_log():
    return Response("\n".join(get_state().task_log), content_type="text/plain; charset=utf-8")


@bp.route("/result")
def get_result():
    return Response(get_state().result_content, content_type="text/plain; charset=utf-8")


@bp.route("/cancel", methods=["POST"])
def cancel():
    state = get_state()
    if not state.is_running:
        return jsonify({"status": "idle", "message": "没有运行中的任务"}), 409
    state.cancel()
    return jsonify({"status": "ok"})


@bp.route("/write_local", methods=["POST"])
def write_local():
    state = get_state()
    if state.is_running:
        return jsonify({"ok": False, "msg": "任务正在运行中，请等待完成"}), 409
    if not state.hosts_lines:
        return jsonify({"ok": False, "msg": "暂无解析结果，请先运行查找任务"}), 400
    from .hosts import write_local_hosts

    ok = write_local_hosts(state, state.hosts_lines)
    msg = "Hosts 写入完成，请查看日志获取详情" if ok else "写入失败，请查看日志获取详情"
    return jsonify({"ok": ok, "msg": msg})


@bp.route("/delete_invalid", methods=["POST"])
def delete_invalid():
    ok = delete_invalid_local_hosts(get_state())
    msg = "失效 Hosts 删除操作完成，请查看日志获取详情" if ok else "删除失败，请查看日志获取详情"
    return jsonify({"ok": ok, "msg": msg})
