from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from datetime import datetime

import dns.exception
import dns.resolver
import requests


RECORD_TYPES = ("A", "AAAA")

DOH_PROVIDERS = (
    ("Cloudflare DoH", "https://cloudflare-dns.com/dns-query"),
    ("Google DoH", "https://dns.google/resolve"),
    ("AliDNS DoH", "https://dns.alidns.com/resolve"),
    ("DNSPod DoH", "https://doh.pub/dns-query"),
)


@dataclass(frozen=True)
class DnsQuery:
    dns_server: str
    record_type: str
    addresses: list[str] = field(default_factory=list)
    error: str = ""
    source: str = "DNS"

    @property
    def ok(self) -> bool:
        return not self.error


@dataclass(frozen=True)
class DomainResolution:
    domain: str
    queries: list[DnsQuery]

    def addresses_by_type(self) -> dict[str, list[str]]:
        grouped: dict[str, list[str]] = {record_type: [] for record_type in RECORD_TYPES}
        seen: dict[str, set[str]] = {record_type: set() for record_type in RECORD_TYPES}

        for query in self.queries:
            for address in query.addresses:
                if address not in seen[query.record_type]:
                    grouped[query.record_type].append(address)
                    seen[query.record_type].add(address)

        return grouped

    def all_addresses(self) -> list[str]:
        grouped = self.addresses_by_type()
        return grouped["A"] + grouped["AAAA"]


def resolve_domain(domain: str, dns_servers: list[str], timeout: float, cancel_event: threading.Event | None = None) -> DomainResolution:
    calls: list[tuple[str, str, str, str]] = []
    for dns_server in dns_servers:
        for record_type in RECORD_TYPES:
            calls.append(("dns", dns_server, "", record_type))
    for provider_name, endpoint in DOH_PROVIDERS:
        for record_type in RECORD_TYPES:
            calls.append(("doh", provider_name, endpoint, record_type))

    results: dict[tuple[str, str, str], DnsQuery] = {}
    cancel_event = cancel_event or threading.Event()

    def _run(call_type: str, arg1: str, arg2: str, rt: str) -> None:
        if cancel_event.is_set():
            return
        if call_type == "dns":
            results[(call_type, arg1, rt)] = resolve_record(domain, arg1, rt, timeout)
        else:
            results[(call_type, arg1, rt)] = resolve_doh_record(domain, arg1, arg2, rt, timeout)

    with ThreadPoolExecutor(max_workers=min(len(calls), 10)) as executor:
        futures = []
        for call_type, arg1, arg2, rt in calls:
            if cancel_event.is_set():
                break
            futures.append(executor.submit(_run, call_type, arg1, arg2, rt))
        for future in as_completed(futures):
            future.result()

    queries: list[DnsQuery] = []
    for call_type, arg1, arg2, rt in calls:
        key = (call_type, arg1, rt)
        if key in results:
            queries.append(results[key])
        elif cancel_event.is_set():
            queries.append(DnsQuery(arg1, rt, error="任务已取消", source="DNS" if call_type == "dns" else "DoH"))
        else:
            if call_type == "dns":
                queries.append(DnsQuery(arg1, rt, error="查询失败", source="DNS"))
            else:
                queries.append(DnsQuery(arg1, rt, error="查询失败", source="DoH"))

    return DomainResolution(domain=domain, queries=queries)


def resolve_record(domain: str, dns_server: str, record_type: str, timeout: float) -> DnsQuery:
    resolver = dns.resolver.Resolver(configure=False)
    resolver.nameservers = [dns_server]
    resolver.timeout = timeout
    resolver.lifetime = timeout * 2

    try:
        answers = resolver.resolve(domain, record_type)
        addresses = [str(answer) for answer in answers]
        return DnsQuery(dns_server=dns_server, record_type=record_type, addresses=addresses, source="DNS")
    except dns.resolver.NoAnswer:
        return DnsQuery(dns_server=dns_server, record_type=record_type, addresses=[], source="DNS")
    except dns.resolver.NXDOMAIN:
        return DnsQuery(dns_server=dns_server, record_type=record_type, error="域名不存在", source="DNS")
    except dns.resolver.LifetimeTimeout:
        return DnsQuery(dns_server=dns_server, record_type=record_type, error=f"查询超时（{timeout:g}s）", source="DNS")
    except dns.exception.DNSException as exc:
        return DnsQuery(dns_server=dns_server, record_type=record_type, error=str(exc), source="DNS")
    except OSError as exc:
        return DnsQuery(dns_server=dns_server, record_type=record_type, error=str(exc), source="DNS")


def resolve_doh_record(domain: str, provider_name: str, endpoint: str, record_type: str, timeout: float) -> DnsQuery:
    headers = {"accept": "application/dns-json"}
    params = {"name": domain, "type": record_type}
    try:
        response = requests.get(endpoint, params=params, headers=headers, timeout=timeout)
        response.raise_for_status()
        payload = response.json()
        status = payload.get("Status", 0)
        if status != 0:
            return DnsQuery(provider_name, record_type, error=f"DoH 状态码 {status}", source="DoH")

        addresses = []
        for answer in payload.get("Answer", []) or []:
            if answer.get("type") == (1 if record_type == "A" else 28):
                data = answer.get("data", "")
                if data:
                    addresses.append(data)
        return DnsQuery(provider_name, record_type, addresses=addresses, source="DoH")
    except Exception as exc:
        return DnsQuery(provider_name, record_type, error=str(exc), source="DoH")


def filter_alive_ips(ips: list[str], timeout: float = 3.0) -> list[str]:
    if not ips:
        return []
    from .hosts import check_https_alive

    alive: dict[str, bool] = {}
    with ThreadPoolExecutor(max_workers=min(len(ips), 15)) as executor:
        futures = {executor.submit(check_https_alive, ip, timeout): ip for ip in ips}
        for future in as_completed(futures):
            ip = futures[future]
            try:
                if future.result():
                    alive[ip] = True
            except Exception:
                pass
    return [ip for ip in ips if ip in alive]


def hosts_lines_for(resolutions: list[DomainResolution], check_alive: bool = True) -> list[str]:
    lines: list[str] = []
    seen_pairs: set[tuple[str, str]] = set()

    for resolution in resolutions:
        addresses = resolution.all_addresses()
        if check_alive:
            addresses = filter_alive_ips(addresses)
        for address in addresses:
            pair = (address, resolution.domain)
            if pair in seen_pairs:
                continue
            lines.append(f"{address}\t{resolution.domain}")
            seen_pairs.add(pair)

    if check_alive and not lines:
        import logging
        logging.getLogger("auto_hosts").warning("All resolved IPs failed HTTPS connectivity check")

    return lines


def device_footer() -> str:
    return f"\n# 时间：{datetime.now().strftime('%Y-%m-%d %H:%M')}"
