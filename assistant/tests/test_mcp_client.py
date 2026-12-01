import logging
import os
import time

import pytest
from mcp_client import MfsClientConfig, MfsError, MfsUnavailable
from mcp_client.fake import FakeMfsClient
from mcp_client.http import ALLOWED_TOOLS, HttpMfsClient

log = logging.getLogger("test.mfs")
LIVE_URL = os.environ.get("MFS_TEST_URL")  # e.g. http://localhost:8080/mcp with mfs running


def test_allowed_tools_are_the_nine() -> None:
    assert len(ALLOWED_TOOLS) == 9


@pytest.mark.anyio
async def test_tool_not_allowed_sends_nothing() -> None:
    client = HttpMfsClient(MfsClientConfig("http://127.0.0.1:1/mcp", 2), log)
    sent = []

    async def spy(name, args):  # pragma: no cover - must not run
        sent.append(name)

    client._call_once = spy  # type: ignore[method-assign]
    with pytest.raises(MfsError) as err:
        await client.call("delete_everything", {})
    assert err.value.code == "TOOL_NOT_ALLOWED"
    assert sent == []


@pytest.mark.anyio
async def test_unreachable_url_is_unavailable_after_one_retry(caplog) -> None:
    timeout = 1.0
    client = HttpMfsClient(MfsClientConfig("http://127.0.0.1:1/mcp", timeout), log)
    caplog.set_level(logging.WARNING, logger="test.mfs")
    started = time.perf_counter()
    with pytest.raises(MfsUnavailable):
        await client.list_accounts()
    assert time.perf_counter() - started < timeout * 2 + 1
    assert any("retrying" in r.getMessage() for r in caplog.records)


@pytest.mark.anyio
@pytest.mark.skipif(not LIVE_URL, reason="set MFS_TEST_URL to a running mfs /mcp")
async def test_live_list_accounts_returns_20_customers() -> None:
    client = HttpMfsClient(MfsClientConfig(LIVE_URL or "", 5), log, lambda: "test-rid")
    accounts = await client.list_accounts()
    assert len(accounts.customers) == 20


@pytest.mark.anyio
async def test_fake_find_rafiq_returns_two() -> None:
    result = await FakeMfsClient().find_accounts("rafiq")
    assert result.kind == "name"
    assert len(result.matches) == 2


@pytest.mark.anyio
async def test_fake_execute_is_idempotent() -> None:
    fake = FakeMfsClient()
    accounts = await fake.list_accounts()
    nadia = next(c for c in accounts.customers if c.name == "Nadia Akter")
    first = await fake.execute_transaction(
        nadia.id, "send_money", 10000, "01812345678", "12345", "key-1", False
    )
    again = await fake.execute_transaction(
        nadia.id, "send_money", 10000, "01812345678", "12345", "key-1", False
    )
    assert again.receipt == first.receipt
    assert (await fake.get_customer(nadia.id)).balance_poisha == 40000


@pytest.mark.anyio
async def test_fake_errors_match_contract() -> None:
    fake = FakeMfsClient()
    with pytest.raises(MfsError) as err:
        await fake.execute_transaction(
            "c-nadia", "send_money", 10000, "01812345678", "0", "k", False
        )
    assert err.value.code == "PIN_INCORRECT"
    quote = await fake.quote("c-nadia", "cash_out", 49500)
    assert quote.fee_poisha == 916 and not quote.sufficient
    with pytest.raises(MfsError) as err:
        await fake.call("delete_everything", {})
    assert err.value.code == "TOOL_NOT_ALLOWED"
