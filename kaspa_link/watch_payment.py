"""Wait for the reimbursement on Kaspa testnet and verify amount + recipient.

Set in .env:
  PATIENT_ADDRESS   kaspatest:... (the address that receives the reimbursement)
  KASPA_NETWORK     network id given by #help-desk (e.g. testnet-10)
  KASPA_RPC_URL     optional, a specific node (ws://host:port); otherwise the resolver is used

Checked against the installed `kaspa` SDK stubs: RpcClient(resolver, url, network_id),
get_utxos_by_addresses({"addresses": [...]}) -> {"entries": [{address, outpoint{transactionId,index}, utxoEntry{amount}}]}.
Amounts are in sompi (1 KAS = 100,000,000 sompi).

Usage:
  python kaspa_link/watch_payment.py --check     # test the connection + show current balance
  python kaspa_link/watch_payment.py 25          # wait for a 25 KAS reimbursement
"""
import asyncio
import os

SOMPI_PER_KAS = 100_000_000


def _client():
    from kaspa import Resolver, RpcClient  # pip install kaspa

    network = os.getenv("KASPA_NETWORK", "testnet-10")
    url = os.getenv("KASPA_RPC_URL")
    if url:
        return RpcClient(url=url, network_id=network)
    return RpcClient(resolver=Resolver(), network_id=network)


async def check_connection() -> None:
    client = _client()
    await client.connect()
    try:
        info = await client.get_server_info()
        print("Connected to", client.url, "| network:", info.get("networkId"), "| synced:", info.get("isSynced"))
        address = os.getenv("PATIENT_ADDRESS")
        if address:
            resp = await client.get_utxos_by_addresses({"addresses": [address]})
            total = sum(int(e["utxoEntry"]["amount"]) for e in resp.get("entries", []))
            print(f"{address} holds {total / SOMPI_PER_KAS} KAS in {len(resp.get('entries', []))} UTXO(s)")
    finally:
        await client.disconnect()


async def wait_for_reimbursement(expected_kas: float, timeout_s: int = 120) -> dict:
    address = os.environ["PATIENT_ADDRESS"].strip()
    client = _client()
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
    import sys

    try:
        from dotenv import load_dotenv

        load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))
    except ImportError:
        pass

    if len(sys.argv) > 1 and sys.argv[1] == "--check":
        asyncio.run(check_connection())
    else:
        kas = float(sys.argv[1]) if len(sys.argv) > 1 else 25.0
        print(f"Waiting for {kas} KAS on {os.environ.get('PATIENT_ADDRESS')} ... send it now.")
        print(asyncio.run(wait_for_reimbursement(kas)))
