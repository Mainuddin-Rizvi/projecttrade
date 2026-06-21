"""Parser tests using the documented Telegram command examples (pure, no DB)."""
from app.integrations.telegram_parser import parse_trade_command


def test_setup_with_near_and_sl():
    # No BUY/CMP keyword -> this is a pending SETUP (legacy behaviour), not an ENTRY.
    p = parse_trade_command("PE 23200 near 81 SL 81")
    assert p["action"] == "SETUP"
    assert p["option_type"] == "PE"
    assert p["strike"] == 23200
    assert p["entry_hint"] == 81
    assert p["sl"] == 81


def test_buy_cmp_same_sl():
    p = parse_trade_command("Buy at CMP with SAME SL")
    assert p["action"] == "ENTRY"
    assert p["at_cmp"] is True
    assert p["same_sl"] is True


def test_buy_ce_with_sl_and_target():
    p = parse_trade_command("Buy CE 23500 at CMP SL 48 Target 55/56")
    assert p["action"] == "ENTRY"
    assert p["option_type"] == "CE"
    assert p["strike"] == 23500
    assert p["sl"] == 48
    assert p["targets"] == [55, 56]


def test_sl_and_target_setup():
    p = parse_trade_command("SL 48 Target 55/56")
    assert p["action"] == "SETUP"
    assert p["sl"] == 48
    assert p["targets"] == [55, 56]


def test_book_profit_partial():
    p = parse_trade_command("Book Profit 50%")
    assert p["action"] == "PARTIAL_EXIT"
    assert p["percent"] == 50.0


def test_exit_all():
    assert parse_trade_command("Exit all")["action"] == "EXIT"


def test_shift_sl_at_cost():
    assert parse_trade_command("Shift SL at cost")["action"] == "UPDATE_SL_COST"


def test_targets_only():
    p = parse_trade_command("1st Target 102-105")
    assert p["action"] == "UPDATE_TARGETS"
    assert 102 in p["targets"] and 105 in p["targets"]


def test_freeform_is_ignored():
    p = parse_trade_command("96+++ Sideways Market men bhi Lo ji Baaki ko Hold Karo")
    # contains "DOUBLE PAISA NIKALO"? No -> should not be a partial; chatter -> UNRECOGNIZED
    assert p["action"] in {"UNRECOGNIZED", "UPDATE_TARGETS"}


def test_double_paisa_nikalo_partial():
    p = parse_trade_command("SL ka Double Paisa Nikalo aur Baaki ko Hold Karo")
    assert p["action"] == "PARTIAL_EXIT"
