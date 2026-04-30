from __future__ import annotations

import json
import os

DEFAULT_CONFIG = {
    "dns_servers": "",
    "domains": "api.themoviedb.org,api.tmdb.org,github.com,u2.dmhy.org,hdbits.org",
    "connect_timeout": "5",
    "save_local": "0",
    "save_path": "./可用IPHosts.txt",
    "write_local_hosts": "0",
    "nas_enable": "0",
    "nas_ip": "192.168.1.50",
    "nas_port": "22",
    "nas_user": "admin",
    "nas_pwd": "",
    "nas_key_file": "",
    "nas_hosts_path": "/etc/hosts",
    "bark_enable": "0",
    "bark_key": "",
    "bark_api": "https://api.day.app",
    "mail_enable": "0",
    "mail_smtp": "smtp.qq.com",
    "mail_port": "465",
    "mail_user": "",
    "mail_pwd": "",
    "mail_to": "",
}

DNS_GROUPS = [
    {
        "id": "chinaPublic",
        "name": "国内公共 DNS",
        "items": [
            ("223.5.5.5", "阿里 DNS"),
            ("223.6.6.6", "阿里 DNS"),
            ("119.29.29.29", "腾讯 DNSPod"),
            ("119.28.28.28", "腾讯 DNSPod"),
            ("114.114.114.114", "114 DNS"),
            ("114.114.115.115", "114 DNS"),
            ("180.76.76.76", "百度 DNS"),
            ("101.226.4.6", "360 安全 DNS"),
            ("101.226.4.7", "360 安全 DNS"),
            ("123.125.81.6", "百度公共 DNS"),
        ],
    },
    {
        "id": "isp",
        "name": "运营商 DNS",
        "items": [
            ("211.137.191.26", "移动"),
            ("211.137.130.3", "移动"),
            ("221.6.4.66", "电信"),
            ("221.6.4.67", "电信"),
            ("115.159.157.26", "联通"),
        ],
    },
    {
        "id": "foreign",
        "name": "境外 DNS",
        "items": [
            ("8.8.8.8", "Google DNS"),
            ("8.8.4.4", "Google DNS"),
            ("1.1.1.1", "Cloudflare DNS"),
            ("1.0.0.1", "Cloudflare DNS"),
            ("9.9.9.9", "Quad9 DNS"),
            ("149.112.112.112", "Quad9 DNS"),
            ("208.67.222.222", "OpenDNS"),
            ("208.67.220.220", "OpenDNS"),
            ("8.26.56.26", "Comodo DNS"),
            ("8.20.247.20", "Comodo DNS"),
            ("209.244.0.3", "Level3 DNS"),
            ("209.244.0.4", "Level3 DNS"),
            ("198.153.192.1", "Norton DNS"),
            ("198.153.194.1", "Norton DNS"),
            ("64.6.64.6", "Verisign DNS"),
            ("64.6.65.6", "Verisign DNS"),
            ("77.88.8.8", "Yandex DNS"),
            ("77.88.8.1", "Yandex DNS"),
            ("1.1.1.2", "Cloudflare Family DNS"),
            ("1.0.0.2", "Cloudflare Family DNS"),
            ("94.140.14.14", "AdGuard DNS"),
            ("94.140.15.15", "AdGuard DNS"),
        ],
    },
]

CONFIG_FILE = "user_config.json"

SENSITIVE_KEYS = {"nas_pwd", "mail_pwd", "bark_key", "mail_user", "mail_to", "nas_ip", "nas_user"}

_ENV_MAP = {
    "nas_pwd": "AUTO_HOSTS_NAS_PWD",
    "mail_pwd": "AUTO_HOSTS_MAIL_PWD",
    "bark_key": "AUTO_HOSTS_BARK_KEY",
    "mail_user": "AUTO_HOSTS_MAIL_USER",
    "mail_to": "AUTO_HOSTS_MAIL_TO",
    "nas_ip": "AUTO_HOSTS_NAS_IP",
    "nas_user": "AUTO_HOSTS_NAS_USER",
}


def csv_values(value: str | None) -> list[str]:
    if not value:
        return []
    return [item.strip() for item in value.split(",") if item.strip()]


def normalize_config(payload: dict | None) -> dict:
    config = DEFAULT_CONFIG | (payload or {})
    config["dns_servers"] = ",".join(dict.fromkeys(csv_values(config.get("dns_servers", ""))))
    config["domains"] = ",".join(dict.fromkeys(csv_values(config.get("domains", ""))))
    config["bark_api"] = (config.get("bark_api") or DEFAULT_CONFIG["bark_api"]).rstrip("/")
    try:
        timeout = float(config.get("connect_timeout", DEFAULT_CONFIG["connect_timeout"]))
        if timeout <= 0:
            timeout = float(DEFAULT_CONFIG["connect_timeout"])
    except (TypeError, ValueError):
        timeout = float(DEFAULT_CONFIG["connect_timeout"])
    config["connect_timeout"] = str(timeout)
    return config


def apply_env_overrides(config: dict) -> dict:
    for key, env_var in _ENV_MAP.items():
        val = os.environ.get(env_var, "")
        if val:
            config[key] = val
    return config


def load_user_config() -> dict:
    if not os.path.exists(CONFIG_FILE):
        return apply_env_overrides(dict(DEFAULT_CONFIG))
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            saved = json.load(f)
    except Exception as exc:
        print(f"加载用户配置失败：{exc}")
        saved = {}
    config = DEFAULT_CONFIG | saved
    return apply_env_overrides(config)


def save_user_config(config: dict) -> None:
    safe = {k: v for k, v in config.items() if k not in SENSITIVE_KEYS}
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(safe, f, ensure_ascii=False, indent=2)
    except Exception as exc:
        print(f"保存用户配置失败：{exc}")
