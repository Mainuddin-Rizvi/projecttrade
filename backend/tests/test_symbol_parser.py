"""Pure unit tests for the FYERS symbol-row parser (no network)."""
from app.symbols.fyers_symbols import _detect_fyers_symbol, _record_from_row


def test_detects_nse_bse_mcx_prefixes():
    assert _detect_fyers_symbol(["1", "RELIANCE", "NSE:RELIANCE-EQ"]) == "NSE:RELIANCE-EQ"
    assert _detect_fyers_symbol(["1", "SENSEX", "BSE:SENSEX-INDEX"]) == "BSE:SENSEX-INDEX"
    # MCX was previously dropped (only NSE/BSE were recognised) — now supported.
    assert _detect_fyers_symbol(["1", "CRUDEOIL", "MCX:CRUDEOIL26JUL10000CE"]) == "MCX:CRUDEOIL26JUL10000CE"


def test_mcx_record_parsed_with_exchange():
    row = ["123", "CRUDEOIL 16 Jul 26 10000 CE", "MCX:CRUDEOIL26JUL10000CE", "100", "0.1"]
    rec = _record_from_row("MCX_COM", row)
    assert rec is not None
    assert rec.exchange == "MCX"
    assert rec.fyers_symbol == "MCX:CRUDEOIL26JUL10000CE"
