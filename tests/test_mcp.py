"""Step 11 tests: the synthetic ERP served over MCP — the same "plug" the real Dynamics 365 ERP MCP server uses."""

import os
import sys

import pytest
from agent_framework import MCPStdioTool

from ap_investigator.security import Principal
from ap_investigator.workflow import investigate

CLERK = Principal.of("cem", "AP.Clerk")
EXPECTED_TOOLS = {"get_invoice", "get_purchase_order", "get_goods_receipts", "get_matching_details",
                  "find_similar_invoices", "get_vendor", "get_vendor_change_log", "get_vendor_messages",
                  "search_policy"}


def erp_server():
    """Start the MCP server as a separate program, talking to this test's ERP copy."""
    return MCPStdioTool(name="erp", command=sys.executable, args=["-m", "erp_mcp_server.server"],
                        env=dict(os.environ), load_prompts=False)


def pick(cases, scenario, n=0):
    return [c for c in cases if c["scenario"] == scenario][n]


async def test_server_offers_the_same_nine_read_only_tools():
    async with erp_server() as erp:
        assert {f.name for f in erp.functions} == EXPECTED_TOOLS


async def test_server_rejects_a_badly_formatted_id():
    async with erp_server() as erp:
        get_invoice = next(f for f in erp.functions if f.name == "get_invoice")
        with pytest.raises(Exception, match="pattern"):              # rejected by the format rule...
            await get_invoice.invoke(arguments={"invoice_id": "invoice 1001"})
        with pytest.raises(Exception, match="not found"):            # ...while a well-formed ID is looked up
            await get_invoice.invoke(arguments={"invoice_id": "INV-0001"})


async def test_agent_gives_the_same_answer_through_mcp(cases):
    c = pick(cases, "mixed_price_bank")                      # INV-1213: bank change + price variance
    async with erp_server() as erp:
        out = await investigate(c["question"], CLERK, provider="scripted", tools=[erp])
    assert [x.value for x in out.investigation.root_causes] == c["root_causes"]
    assert set(c["required_records"]) <= set(out.records_retrieved)
    assert out.review.approved