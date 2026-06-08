"""
诊断 fetch_concept_board_snapshot 失败原因
直接测试东方财富 API 请求
"""
import asyncio
import httpx
import json

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/148.0.0.0 Safari/537.36 Edg/148.0.0.0"
UT = "fa5fd1943c7b386f172d6893dbfba10b"
BASE_SPOT = "https://push2.eastmoney.com/webguest/api/qt/clist/get"
BASE_KLINE = "https://push2his.eastmoney.com/api/qt/stock/kline/get"


async def test_concept_board_snapshot():
    """测试概念板块快照API"""
    print("=" * 60)
    print("诊断1: 概念板块快照 API")
    print("=" * 60)

    params = {
        "pn": "1", "pz": "10", "po": "1", "np": "1",
        "fltt": "2", "invt": "2",
        "fid": "f3",
        "fs": "m:90+t:3+f:!50",
        "fields": "f2,f3,f4,f8,f12,f14,f20,f104,f105,f128,f136,f140",
        "ut": UT,
    }

    async with httpx.AsyncClient(
        headers={"User-Agent": UA, "Referer": "https://data.eastmoney.com/"},
        timeout=httpx.Timeout(15.0),
    ) as client:
        try:
            resp = await client.get(BASE_SPOT, params=params)
            print(f"  HTTP状态码: {resp.status_code}")
            print(f"  响应长度: {len(resp.text)}")
            data = resp.json()
            print(f"  rc字段: {data.get('rc')}")
            if data.get("rc") == 0:
                total = data.get("data", {}).get("total", 0)
                diff = data.get("data", {}).get("diff", [])
                print(f"  total: {total}")
                print(f"  diff条数: {len(diff)}")
                if diff:
                    print(f"  第一条: {json.dumps(diff[0], ensure_ascii=False)}")
            else:
                print(f"  完整响应: {json.dumps(data, ensure_ascii=False)[:500]}")
        except Exception as e:
            print(f"  请求异常: {e}")


async def test_board_kline():
    """测试板块K线API"""
    print("\n" + "=" * 60)
    print("诊断2: 板块K线 API (BK0890)")
    print("=" * 60)

    params = {
        "secid": "90.BK0890",
        "fields1": "f1,f2,f3,f4,f5,f6",
        "fields2": "f51,f52,f53,f54,f55,f56,f57,f61",
        "klt": "101",
        "fqt": "1",
        "beg": "20260501",
        "end": "20260608",
        "lmt": "10",
        "ut": UT,
    }

    async with httpx.AsyncClient(
        headers={"User-Agent": UA, "Referer": "https://data.eastmoney.com/"},
        timeout=httpx.Timeout(15.0),
    ) as client:
        try:
            resp = await client.get(BASE_KLINE, params=params)
            print(f"  HTTP状态码: {resp.status_code}")
            data = resp.json()
            print(f"  rc字段: {data.get('rc')}")
            if data.get("rc") == 0 and data.get("data"):
                klines = data["data"].get("klines", [])
                name = data["data"].get("name", "")
                print(f"  板块名: {name}")
                print(f"  K线条数: {len(klines)}")
                if klines:
                    print(f"  第一条: {klines[0]}")
            else:
                print(f"  完整响应: {json.dumps(data, ensure_ascii=False)[:500]}")
        except Exception as e:
            print(f"  请求异常: {e}")


async def test_board_constituent():
    """测试成分股API"""
    print("\n" + "=" * 60)
    print("诊断3: 成分股 API (BK0890)")
    print("=" * 60)

    params = {
        "pn": "1", "pz": "10", "po": "1", "np": "1",
        "fltt": "2", "invt": "2",
        "fid": "f3",
        "fs": "b:BK0890+f:!50",
        "fields": "f2,f3,f8,f12,f14,f20,f21,f100,f102",
        "ut": UT,
    }

    async with httpx.AsyncClient(
        headers={"User-Agent": UA, "Referer": "https://data.eastmoney.com/"},
        timeout=httpx.Timeout(15.0),
    ) as client:
        try:
            resp = await client.get(BASE_SPOT, params=params)
            print(f"  HTTP状态码: {resp.status_code}")
            data = resp.json()
            print(f"  rc字段: {data.get('rc')}")
            if data.get("rc") == 0:
                total = data.get("data", {}).get("total", 0)
                diff = data.get("data", {}).get("diff", [])
                print(f"  total: {total}")
                print(f"  diff条数: {len(diff)}")
                if diff:
                    print(f"  第一条: {json.dumps(diff[0], ensure_ascii=False)}")
            else:
                print(f"  完整响应: {json.dumps(data, ensure_ascii=False)[:500]}")
        except Exception as e:
            print(f"  请求异常: {e}")


async def main():
    await test_concept_board_snapshot()
    await test_board_kline()
    await test_board_constituent()


if __name__ == "__main__":
    asyncio.run(main())
