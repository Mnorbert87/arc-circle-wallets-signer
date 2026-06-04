"""
Tests for the Circle Wallets signer using an injected fake transfer call and a fake client,
so the SDK is not needed and no network is touched. They verify the request is built with
the right wallet, recipient, amount, token, and a fresh idempotency key, and that the
transaction id is extracted from various response shapes.
"""
import pytest

from cwsigner.signer import CircleWalletsSender, _extract_id

TO = "0x" + "b" * 40


def test_send_builds_request_and_returns_id():
    calls = []

    def fake_transfer(client, wallet_id, to, amount_usdc, token_id, idempotency_key, fee_level="MEDIUM"):
        calls.append({"wallet_id": wallet_id, "to": to, "amount": amount_usdc,
                      "token_id": token_id, "idem": idempotency_key})
        return {"data": {"id": "tx-123", "state": "INITIATED"}}

    s = CircleWalletsSender(client=object(), wallet_id="w1", token_id="usdc-arc", create_transfer=fake_transfer)
    tx_id = s.send(TO, 1.5)
    assert tx_id == "tx-123"
    assert calls[0]["wallet_id"] == "w1"
    assert calls[0]["to"] == TO
    assert calls[0]["amount"] == 1.5
    assert calls[0]["token_id"] == "usdc-arc"
    # a UUIDv4 idempotency key
    assert len(calls[0]["idem"]) == 36 and calls[0]["idem"].count("-") == 4


def test_each_send_uses_a_fresh_idempotency_key():
    seen = []

    def fake_transfer(client, wallet_id, to, amount_usdc, token_id, idempotency_key, fee_level="MEDIUM"):
        seen.append(idempotency_key)
        return {"data": {"id": "x"}}

    s = CircleWalletsSender(client=object(), wallet_id="w1", token_id="t", create_transfer=fake_transfer)
    s.send(TO, 1)
    s.send(TO, 1)
    assert seen[0] != seen[1]


def test_send_requires_wallet_and_token():
    s = CircleWalletsSender(client=object(), wallet_id=None, token_id=None, create_transfer=lambda *a, **k: {})
    with pytest.raises(RuntimeError):
        s.send(TO, 1)


def test_configured_flag():
    assert CircleWalletsSender(client=object(), wallet_id="w", token_id="t").configured is True
    assert CircleWalletsSender(client=object(), wallet_id=None, token_id="t").configured is False


def test_extract_id_handles_shapes():
    assert _extract_id({"data": {"id": "a"}}) == "a"
    assert _extract_id({"id": "b"}) == "b"

    class R:
        class data:
            id = "c"
    assert _extract_id(R()) == "c"
