"""Wait for the reimbursement on Kaspa testnet and verify amount + recipient.

Set in .env:
  PATIENT_ADDRESS   kaspatest:... (the address that receives the reimbursement)
  KASPA_NETWORK     network id given by #help-desk (e.g. testnet-10)
  KASPA_RPC_URL     optional, a specific node (ws://host:port); otherwise the resolver is used

TODO (Kaspa person): check method names against the official demo.py from
https://docs.kaspa.org/integrate/getting-started — the Python SDK API may differ slightly.
"""
import asyncio
import os

SOMPI_PER_KAS = 100_000_000


async def wait_for_reimbursement(expected_kas: float, timeout_s: int = 120) -> dict:
    from kaspa import Resolver, RpcClient  # pip install kaspa

    address = os.environ["PATIENT_ADDRESS"]
    network = os.getenv("KASPA_NETWORK", "testnet-10")
    url = os.getenv("KASPA_RPC_URL")
    client = RpcClient(url=url, network_id=network) if url else RpcClient(resolver=Resolver(), network_id=network)
    await client.connect()

    expected_sompi = int(expected_kas * SOMPI_PER_KAS)

    async def utxos():
        resp = await client.get_utxos_by_addresses({"addresses": [address]})
        return resp.get("entries", [])

    def key(e):
        op = e.get("outpoint", {})
        return (op.get("transactionId"), op.get("index"))

    already_seen = {key(e) for e in await utxos()}  # ignore old payments

    try:
        for _ in range(timeout_s):
            for e in await utxos():
                if key(e) in already_seen:
                    continue
                amount = int(e.get("utxoEntry", {}).get("amount", 0))
                recipient = e.get("address")
                if amount == expected_sompi and recipient == address:
                    return {
                        "received": True,
                        "tx_id": key(e)[0],
                        "amount_kas": amount / SOMPI_PER_KAS,
                        "recipient": recipient,
                    }
            await asyncio.sleep(1)
        return {"received": False, "tx_id": None, "amount_kas": 0, "recipient": address}
    finally:
        await client.disconnect()


if __name__ == "__main__":
    print(asyncio.run(wait_for_reimbursement(25.0)))
