from __future__ import annotations

import argparse
import asyncio
from collections import defaultdict
from datetime import timedelta
import json
import math
import os
import platform
from pathlib import Path
import statistics
import sys
import time

import httpx

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.timezone import campus_now


def percentile(values: list[float], percentile_value: float) -> float:
    ordered = sorted(values)
    index = (len(ordered) - 1) * percentile_value
    lower = int(index)
    upper = min(lower + 1, len(ordered) - 1)
    weight = index - lower
    return round(ordered[lower] * (1 - weight) + ordered[upper] * weight, 2)


async def login(client: httpx.AsyncClient, username: str, password: str) -> str:
    response = await client.post(
        "/api/v1/auth/login",
        data={"username": username, "password": password},
    )
    response.raise_for_status()
    return response.json()["access_token"]


async def measure_group(
    name: str,
    count: int,
    concurrency: int,
    factory,
) -> dict:
    semaphore = asyncio.Semaphore(concurrency)
    latencies: list[float] = []
    errors = 0

    async def one(index: int):
        nonlocal errors
        async with semaphore:
            started = time.perf_counter()
            try:
                response = await factory(index)
                if response.status_code >= 400:
                    errors += 1
            except Exception:
                errors += 1
            finally:
                latencies.append((time.perf_counter() - started) * 1000)

    started = time.perf_counter()
    await asyncio.gather(*(one(index) for index in range(count)))
    elapsed = time.perf_counter() - started
    return {
        "requests": count,
        "concurrency": concurrency,
        "errors": errors,
        "error_rate": round(errors / count, 4),
        "throughput_rps": round(count / elapsed, 2),
        "average_ms": round(statistics.mean(latencies), 2),
        "p50_ms": percentile(latencies, 0.50),
        "p95_ms": percentile(latencies, 0.95),
        "p99_ms": percentile(latencies, 0.99),
        "max_ms": round(max(latencies), 2),
    }


async def run(base_url: str, admin_username: str, admin_password: str, user_username: str, user_password: str):
    timeout = httpx.Timeout(30)
    async with httpx.AsyncClient(base_url=base_url, timeout=timeout) as client:
        admin_token = await login(client, admin_username, admin_password)
        user_token = await login(client, user_username, user_password)
        admin_headers = {"Authorization": f"Bearer {admin_token}"}
        user_headers = {"Authorization": f"Bearer {user_token}"}
        venues_response = await client.get("/api/v1/venues", params={"page_size": 20})
        venues_response.raise_for_status()
        venues = venues_response.json()["items"]
        venue_id = venues[0]["id"]
        target_day = campus_now().date() + timedelta(days=30)

        results = {}
        results["health"] = await measure_group(
            "health", 30, 10, lambda _: client.get("/api/v1/health")
        )
        results["login"] = await measure_group(
            "login",
            8,
            2,
            lambda _: client.post(
                "/api/v1/auth/login",
                data={"username": user_username, "password": user_password},
            ),
        )
        results["venue_list"] = await measure_group(
            "venue_list",
            40,
            10,
            lambda _: client.get("/api/v1/venues", params={"page": 1, "page_size": 10}),
        )
        results["venue_detail"] = await measure_group(
            "venue_detail", 40, 10, lambda _: client.get(f"/api/v1/venues/{venue_id}")
        )
        results["availability"] = await measure_group(
            "availability",
            30,
            10,
            lambda _: client.get(
                f"/api/v1/venues/{venue_id}/availability",
                params={"date": target_day.isoformat()},
            ),
        )
        results["my_reservations"] = await measure_group(
            "my_reservations",
            30,
            10,
            lambda _: client.get(
                "/api/v1/reservations",
                params={"page": 1, "page_size": 10},
                headers=user_headers,
            ),
        )
        results["admin_reservations"] = await measure_group(
            "admin_reservations",
            30,
            10,
            lambda _: client.get(
                "/api/v1/admin/reservations",
                params={"status": "ALL", "page": 1, "page_size": 10},
                headers=admin_headers,
            ),
        )
        results["statistics"] = await measure_group(
            "statistics",
            30,
            10,
            lambda _: client.get(
                "/api/v1/admin/statistics/overview",
                headers=admin_headers,
            ),
        )

        created_ids: list[int] = []
        create_latencies: list[float] = []

        async def create_one(index: int):
            hour = 8 + index
            payload = {
                "start_at": f"{target_day.isoformat()}T{hour:02d}:00:00+08:00",
                "end_at": f"{target_day.isoformat()}T{hour + 1:02d}:00:00+08:00",
                "people_count": 10,
                "purpose": "性能测试预约",
            }
            started = time.perf_counter()
            response = await client.post(
                f"/api/v1/venues/{venue_id}/reservations",
                json=payload,
                headers=user_headers,
            )
            create_latencies.append((time.perf_counter() - started) * 1000)
            if response.status_code == 201:
                created_ids.append(response.json()["id"])
            return response

        started = time.perf_counter()
        create_responses = await asyncio.gather(*(create_one(i) for i in range(6)))
        create_elapsed = time.perf_counter() - started
        create_errors = sum(response.status_code != 201 for response in create_responses)
        results["reservation_create_unique_slots"] = {
            "requests": 6,
            "concurrency": 6,
            "errors": create_errors,
            "error_rate": round(create_errors / 6, 4),
            "throughput_rps": round(6 / create_elapsed, 2),
            "average_ms": round(statistics.mean(create_latencies), 2),
            "p50_ms": percentile(create_latencies, 0.50),
            "p95_ms": percentile(create_latencies, 0.95),
            "p99_ms": percentile(create_latencies, 0.99),
            "max_ms": round(max(create_latencies), 2),
        }
        for reservation_id in created_ids:
            await client.post(
                f"/api/v1/reservations/{reservation_id}/cancel",
                headers=user_headers,
            )

        return {
            "environment": {
                "client_platform": platform.platform(),
                "client_python": platform.python_version(),
                "cpu_logical_count": os.cpu_count(),
                "database": "MySQL 8.0 test database",
                "base_url": base_url,
            },
            "test_dataset": {
                "open_venues": len(venues),
                "planned_reservations": 6,
                "cancelled_after_measurement": len(created_ids),
            },
            "results": results,
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8001")
    parser.add_argument("--admin-username", required=True)
    parser.add_argument("--admin-password", required=True)
    parser.add_argument("--username", required=True)
    parser.add_argument("--password", required=True)
    args = parser.parse_args()
    output = asyncio.run(
        run(
            args.base_url,
            args.admin_username,
            args.admin_password,
            args.username,
            args.password,
        )
    )
    print(json.dumps(output, ensure_ascii=False, indent=2))

