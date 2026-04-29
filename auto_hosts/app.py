from __future__ import annotations

import logging
import threading
import time
import webbrowser

from flask import Flask

from .config import DEFAULT_CONFIG
from .routes import bp
from .state import TaskState
from .system import check_admin


def create_app() -> Flask:
    app = Flask(__name__, template_folder="../templates", static_folder="../static")
    app.config["DEFAULT_CONFIG"] = DEFAULT_CONFIG
    app.extensions["task_state"] = TaskState()
    app.register_blueprint(bp)
    return app


def run_dev_server(host: str = "127.0.0.1", port: int = 5678, open_browser: bool = True) -> None:
    app = create_app()
    state: TaskState = app.extensions["task_state"]

    if not check_admin():
        print("\n" + "=" * 50)
        print("警告：当前程序无管理员权限。")
        print("写入或删除本机 Hosts 可能失败。")
        print("Windows：请以管理员身份运行。")
        print("macOS/Linux：请使用 sudo 运行。")
        print("=" * 50 + "\n")
        state.append_log("警告：当前程序无管理员权限，Hosts 写入/删除功能可能不可用")

    url = f"http://{host}:{port}"
    print(f"本地 Web 服务启动：{url}")

    if open_browser:
        def _open() -> None:
            time.sleep(1)
            webbrowser.open(url)

        threading.Thread(target=_open, daemon=True).start()

    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    app.run(host=host, port=port, debug=False)
