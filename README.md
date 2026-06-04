# arc-circle-wallets-signer

Send USDC on Arc through [Circle Developer-Controlled Wallets](https://developers.circle.com/wallets)
instead of holding a private key yourself. It is a drop-in executor for the
[Arc payments stack](https://github.com/Mnorbert87): it exposes `send(to, amount) -> id`,
the same shape the guard, streaming, conditional, and x402 tools call.

## Why

The rest of the stack signs with a raw key (`eth-account`). That means a key on disk. Circle
Wallets does **server-side signing**, so there is no key on your side, plus fee abstraction
(USDC as gas on Arc) and built-in idempotency for safe retries. For autonomous agent
payments that is the safer foundation, and it removes the "funded key on disk" problem.

## Status

The signing logic is structured against Circle's official Python SDK
(`create_developer_transaction_transfer`), with the SDK call isolated in one function and an
injectable client, so it is unit-tested with a fake client and imports without the SDK. To
run it live you need a free Circle Developer Console account (no card) and credentials:

```bash
cp .env.example .env
# CIRCLE_API_KEY, CIRCLE_ENTITY_SECRET, CIRCLE_WALLET_ID, CIRCLE_USDC_TOKEN_ID
pip install -e ".[live]"
```

Verify the exact SDK method name against your installed SDK version (it is isolated in
`_create_transfer`, the one place to adjust).

## Use

```python
from cwsigner.signer import CircleWalletsSender
sender = CircleWalletsSender()          # reads config from env
tx_id = sender.send("0xRecipient", 1.5) # 1.5 USDC, returns the Circle transaction id
```

Pass `sender.send` anywhere the stack wants an executor `execute(to, amount) -> hash`.

## Tests

```bash
uv run -m pytest
```

The request building (right wallet, recipient, amount, token, fresh idempotency key) and the
response id extraction are covered with a fake transfer call, no SDK or network needed.

## License

MIT, see [LICENSE](LICENSE). Part of an agent payments stack for Arc.
