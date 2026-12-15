"""Tests for MCP mutating tools (G7)."""

import json
import os
from copy import deepcopy

import pytest

from voltengine.cgm.models import VoltGrid
from voltengine.mcp_server import (
    handle_add_element,
    handle_update_element,
    handle_remove_element,
    handle_message,
    TOOLS,
    TOOL_HANDLERS,
)


@pytest.fixture
def factory_grid():
    """Load the factory substation grid for testing."""
    grid_path = os.path.join(
        os.path.dirname(__file__), "..", "..", "examples", "factory_substation.volt.json"
    )
    with open(grid_path, encoding="utf-8") as f:
        return json.load(f)


@pytest.fixture
def factory_grid_obj(factory_grid):
    """Factory grid as VoltGrid object."""
    return VoltGrid.model_validate(factory_grid)


def test_tools_list_includes_mutating_tools():
    """Test that mutating tools are in the TOOLS list."""
    tool_names = {t["name"] for t in TOOLS}
    assert "add_element" in tool_names
    assert "update_element" in tool_names
    assert "remove_element" in tool_names


def test_mutating_tools_registered_in_handlers():
    """Test that mutating tools are registered in TOOL_HANDLERS."""
    assert "add_element" in TOOL_HANDLERS
    assert "update_element" in TOOL_HANDLERS
    assert "remove_element" in TOOL_HANDLERS


def test_write_disabled_by_default(factory_grid):
    """Test that write operations are rejected when env var is not set."""
    # Ensure env var is not set
    os.environ.pop("VOLTENGINE_MCP_ALLOW_WRITE", None)
    
    # Test add_element
    args = {
        "grid": factory_grid,
        "kind": "buses",
        "fields": {"id": "bus-new", "vn_kv": 0.4},
    }
    with pytest.raises(ValueError, match="Write operations disabled"):
        handle_add_element(args)
    
    # Test update_element
    args = {
        "grid": factory_grid,
        "id": "bus-11kv",
        "fields": {"name": "Updated"},
    }
    with pytest.raises(ValueError, match="Write operations disabled"):
        handle_update_element(args)
    
    # Test remove_element
    args = {
        "grid": factory_grid,
        "id": "bus-11kv",
    }
    with pytest.raises(ValueError, match="Write operations disabled"):
        handle_remove_element(args)


def test_write_enabled_round_trip(factory_grid):
    """Test add/update/remove round-trip when write is enabled."""
    os.environ["VOLTENGINE_MCP_ALLOW_WRITE"] = "1"
    try:
        # Add a new bus
        args = {
            "grid": factory_grid,
            "kind": "buses",
            "fields": {"id": "bus-new", "vn_kv": 0.4, "name": "New Bus"},
        }
        result = handle_add_element(args)
        assert "grid" in result
        assert result["id"] == "bus-new"
        new_grid = result["grid"]
        assert any(b["id"] == "bus-new" for b in new_grid["buses"])
        
        # Update the bus
        args = {
            "grid": new_grid,
            "id": "bus-new",
            "fields": {"name": "Updated Bus"},
        }
        result = handle_update_element(args)
        assert "grid" in result
        updated_grid = result["grid"]
        updated_bus = next(b for b in updated_grid["buses"] if b["id"] == "bus-new")
        assert updated_bus["name"] == "Updated Bus"
        
        # Remove the bus
        args = {
            "grid": updated_grid,
            "id": "bus-new",
        }
        result = handle_remove_element(args)
        assert "grid" in result
        final_grid = result["grid"]
        assert not any(b["id"] == "bus-new" for b in final_grid["buses"])
    finally:
        os.environ.pop("VOLTENGINE_MCP_ALLOW_WRITE", None)


def test_invalid_element_rejected(factory_grid):
    """Test that invalid element (failing VoltGrid validation) is rejected."""
    os.environ["VOLTENGINE_MCP_ALLOW_WRITE"] = "1"
    try:
        # Missing required field vn_kv for bus
        args = {
            "grid": factory_grid,
            "kind": "buses",
            "fields": {"id": "bus-invalid"},  # missing vn_kv
        }
        with pytest.raises(ValueError):
            handle_add_element(args)
    finally:
        os.environ.pop("VOLTENGINE_MCP_ALLOW_WRITE", None)


def test_unknown_id_error(factory_grid):
    """Test that unknown element id returns an error."""
    os.environ["VOLTENGINE_MCP_ALLOW_WRITE"] = "1"
    try:
        # Try to update non-existent element
        args = {
            "grid": factory_grid,
            "id": "non-existent-id",
            "fields": {"name": "Won't work"},
        }
        with pytest.raises(ValueError, match="not found"):
            handle_update_element(args)
        
        # Try to remove non-existent element
        args = {
            "grid": factory_grid,
            "id": "non-existent-id",
        }
        with pytest.raises(ValueError, match="not found"):
            handle_remove_element(args)
    finally:
        os.environ.pop("VOLTENGINE_MCP_ALLOW_WRITE", None)


def test_kind_filtering(factory_grid):
    """Test that kind parameter filters element search."""
    os.environ["VOLTENGINE_MCP_ALLOW_WRITE"] = "1"
    try:
        # Add a load with a unique id
        args = {
            "grid": factory_grid,
            "kind": "loads",
            "fields": {"id": "load-new", "bus": "bus-11kv", "p_mw": 0.1},
        }
        result = handle_add_element(args)
        new_grid = result["grid"]
        assert any(l["id"] == "load-new" for l in new_grid["loads"])
        
        # Update with kind specified
        args = {
            "grid": new_grid,
            "id": "load-new",
            "kind": "loads",
            "fields": {"p_mw": 0.2},
        }
        result = handle_update_element(args)
        updated_grid = result["grid"]
        updated_load = next(l for l in updated_grid["loads"] if l["id"] == "load-new")
        assert updated_load["p_mw"] == 0.2
        
        # Remove with kind specified
        args = {
            "grid": updated_grid,
            "id": "load-new",
            "kind": "loads",
        }
        result = handle_remove_element(args)
        final_grid = result["grid"]
        load_ids = [l["id"] for l in final_grid["loads"]]
        assert "load-new" not in load_ids
    finally:
        os.environ.pop("VOLTENGINE_MCP_ALLOW_WRITE", None)


def test_mcp_protocol_tools_call(factory_grid):
    """Test that mutating tools work through the JSON-RPC protocol."""
    os.environ["VOLTENGINE_MCP_ALLOW_WRITE"] = "1"
    try:
        # Test add_element via protocol
        msg = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {
                "name": "add_element",
                "arguments": {
                    "grid": factory_grid,
                    "kind": "buses",
                    "fields": {"id": "bus-protocol", "vn_kv": 0.4},
                },
            },
        }
        response = handle_message(msg)
        assert response is not None
        assert "result" in response
        result = json.loads(response["result"]["content"][0]["text"])
        assert result["id"] == "bus-protocol"
        assert "grid" in result
        
        # Test update_element via protocol
        new_grid = result["grid"]
        msg = {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {
                "name": "update_element",
                "arguments": {
                    "grid": new_grid,
                    "id": "bus-protocol",
                    "fields": {"name": "Via Protocol"},
                },
            },
        }
        response = handle_message(msg)
        assert response is not None
        assert "result" in response
        result = json.loads(response["result"]["content"][0]["text"])
        assert "grid" in result
        updated_grid = result["grid"]
        updated_bus = next(b for b in updated_grid["buses"] if b["id"] == "bus-protocol")
        assert updated_bus["name"] == "Via Protocol"
        
        # Test remove_element via protocol
        msg = {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {
                "name": "remove_element",
                "arguments": {
                    "grid": updated_grid,
                    "id": "bus-protocol",
                },
            },
        }
        response = handle_message(msg)
        assert response is not None
        assert "result" in response
        result = json.loads(response["result"]["content"][0]["text"])
        final_grid = result["grid"]
        assert not any(b["id"] == "bus-protocol" for b in final_grid["buses"])
    finally:
        os.environ.pop("VOLTENGINE_MCP_ALLOW_WRITE", None)


def test_mcp_protocol_rejects_when_disabled(factory_grid):
    """Test that mutating tools are rejected via protocol when disabled."""
    os.environ.pop("VOLTENGINE_MCP_ALLOW_WRITE", None)
    
    msg = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {
            "name": "add_element",
            "arguments": {
                "grid": factory_grid,
                "kind": "buses",
                "fields": {"id": "bus-test", "vn_kv": 0.4},
            },
        },
    }
    response = handle_message(msg)
    assert response is not None
    assert "error" in response
    assert "Write operations disabled" in response["error"]["message"]


def test_tools_list_excludes_when_disabled(factory_grid):
    """Test that tools/list still includes mutating tools (they're registered but gated at call time)."""
    os.environ.pop("VOLTENGINE_MCP_ALLOW_WRITE", None)
    
    msg = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/list",
        "params": {},
    }
    response = handle_message(msg)
    assert response is not None
    assert "result" in response
    tool_names = {t["name"] for t in response["result"]["tools"]}
    # Tools are still listed but gated at call time
    assert "add_element" in tool_names
    assert "update_element" in tool_names
    assert "remove_element" in tool_names
