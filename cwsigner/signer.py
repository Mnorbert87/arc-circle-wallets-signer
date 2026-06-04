"""
Circle Wallets signer: send USDC on Arc through Circle Developer-Controlled Wallets, so the
private key is never on our side. Drop-in replacement for the raw eth-account sender used in
the rest of the stack: it exposes `send(to, amount_usdc) -> transaction id`, matching the
executor interface `execute(to, amount) -> hash`.

Why: Circle Wallets does server-side signing (no key on disk), fee abstraction (USDC as gas
on Arc), and built-in idempotency for safe retries. That removes the "funded key on disk"
gap and is the safer foundation for autonomous agent payments.

The Circle SDK handles the entity-secret ciphertext encryption for you. This module lazy
imports the SDK and accepts an injected client, so it imports without the SDK installed and
is unit-testable with a fake client. To run live you need a free Circle Developer Console
account and: CIRCLE_API_KEY, CIRCLE_ENTITY_SECRET, CIRCLE_WALLET_ID, and the USDC token id
for Arc (CIRCLE_USDC_TOKEN_ID).

NOTE: the exact SDK method name can vary by SDK version; `_create_transfer` is the single
place to adjust if your installed version differs. Verify against the SDK explorer
(create_developer_transaction_transfer) once you wire your credentials.
"""
from __future__ import annotations

import os
import uuid
from typing import Optional, Callable


def _default_client():
    # Lazy import so this module loads without the SDK present.
    from circle.web3 import utils  # type: ignore
    return utils.init_developer_controlled_wallets_client(
        api_key=os.environ["CIRCLE_API_KEY"],
        entity_secret=os.environ["CIRCLE_ENTITY_SECRET"],
    )


def _create_transfer(client, wallet_id: str, to: str, amount_usdc: float, token_id: str,
                     idempotency_key: str, fee_level: str = "MEDIUM"):
    """Call the SDK to create a developer-controlled transfer. Isolated so it is the only
    spot to adjust for an SDK version difference."""
    from circle.web3 import developer_controlled_wallets as dcw  # type: ignore
    api = dcw.DeveloperWalletTransactionsApi(client)
    body = dcw.CreateDeveloperTransactionTransferRequest.from_dict({
        "walletId": wallet_id,
        "destinationAddress": to,
        "tokenId": token_id,
        "amounts": [str(amount_usdc)],
        "feeLevel": fee_level,
        "idempotencyKey": idempotency_key,
    })
    return api.create_developer_transaction_transfer(body)


class CircleWalletsSender:
    def __init__(self, client=None, wallet_id: Optional[str] = None, token_id: Optional[str] = None,
                 create_transfer: Optional[Callable] = None):
        self._client_obj = client
        self.wallet_id = wallet_id or os.getenv("CIRCLE_WALLET_ID")
        self.token_id = token_id or os.getenv("CIRCLE_USDC_TOKEN_ID")
        self._create_transfer = create_transfer or _create_transfer

    @property
    def configured(self) -> bool:
        return bool((self._client_obj or os.getenv("CIRCLE_API_KEY")) and self.wallet_id and self.token_id)

    def _client(self):
        if self._client_obj is None:
            self._client_obj = _default_client()
        return self._client_obj

    def send(self, to: str, amount_usdc: float) -> str:
        """Send `amount_usdc` USDC to `to` via Circle Wallets. Returns the Circle transaction
        id (use it to poll status / get the on-chain tx hash). Matches the stack's executor."""
        if not self.wallet_id or not self.token_id:
            raise RuntimeError("CIRCLE_WALLET_ID and CIRCLE_USDC_TOKEN_ID must be set")
        resp = self._create_transfer(
            self._client(), self.wallet_id, to, amount_usdc, self.token_id,
            idempotency_key=str(uuid.uuid4()),
        )
        return _extract_id(resp)


def _extract_id(resp) -> str:
    """Pull the transaction id from an SDK response, tolerant of shape (object or dict)."""
    data = getattr(resp, "data", None) or (resp.get("data") if isinstance(resp, dict) else None) or resp
    if isinstance(data, dict):
        return data.get("id") or data.get("transactionId") or str(data)
    return getattr(data, "id", None) or getattr(data, "transaction_id", None) or str(data)
