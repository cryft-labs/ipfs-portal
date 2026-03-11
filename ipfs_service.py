"""
Cryft IPFS Portal — IPFS Kubo Service
Wraps the Kubo HTTP RPC API for pinning, unpinning, and stat operations.
Kubo API docs: https://docs.ipfs.tech/reference/kubo/rpc/
"""

import httpx
from pathlib import Path
from typing import Optional

from config import settings


class IPFSService:
    """Async wrapper around the Kubo HTTP API (default: localhost:5001)."""

    def __init__(self):
        self.api_url = settings.IPFS_API_URL.rstrip("/")
        self.gateway_url = settings.IPFS_GATEWAY_URL.rstrip("/")
        self.max_upload = settings.MAX_UPLOAD_SIZE

    # ════════════════════════════════════════════════════
    #                     HEALTH
    # ════════════════════════════════════════════════════

    async def is_online(self) -> bool:
        """Check if Kubo daemon is reachable."""
        try:
            async with httpx.AsyncClient(timeout=5) as client:
                resp = await client.post(f"{self.api_url}/api/v0/id")
                return resp.status_code == 200
        except Exception:
            return False

    async def node_id(self) -> dict:
        """Get IPFS node identity info."""
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.post(f"{self.api_url}/api/v0/id")
            resp.raise_for_status()
            return resp.json()

    # ════════════════════════════════════════════════════
    #                    PIN / UNPIN
    # ════════════════════════════════════════════════════

    async def add_and_pin(
        self,
        file_data: bytes,
        filename: Optional[str] = None,
    ) -> dict:
        """
        Add a file to IPFS and pin it.
        Returns { "cid": "Qm...", "size": 12345 }
        """
        if len(file_data) > self.max_upload:
            raise ValueError(
                f"File exceeds max upload size "
                f"({len(file_data):,} > {self.max_upload:,} bytes)"
            )

        fname = filename or "upload"
        async with httpx.AsyncClient(timeout=120) as client:
            resp = await client.post(
                f"{self.api_url}/api/v0/add",
                files={"file": (fname, file_data)},
                params={"pin": "true", "quieter": "true"},
            )
            resp.raise_for_status()
            data = resp.json()

        return {
            "cid": data["Hash"],
            "size": int(data.get("Size", len(file_data))),
            "name": data.get("Name", fname),
        }

    async def pin_cid(self, cid: str) -> bool:
        """Pin an existing CID (must be retrievable by the node)."""
        async with httpx.AsyncClient(timeout=300) as client:
            resp = await client.post(
                f"{self.api_url}/api/v0/pin/add",
                params={"arg": cid},
            )
            return resp.status_code == 200

    async def unpin(self, cid: str) -> bool:
        """Unpin a CID from the local node."""
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(
                f"{self.api_url}/api/v0/pin/rm",
                params={"arg": cid},
            )
            return resp.status_code == 200

    # ════════════════════════════════════════════════════
    #                     STAT
    # ════════════════════════════════════════════════════

    async def stat(self, cid: str) -> dict:
        """Get object stats (size, links, etc.) for a CID."""
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(
                f"{self.api_url}/api/v0/object/stat",
                params={"arg": cid},
            )
            resp.raise_for_status()
            return resp.json()

    async def ls(self, cid: str) -> list[dict]:
        """List links (files) inside a directory CID."""
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(
                f"{self.api_url}/api/v0/ls",
                params={"arg": cid},
            )
            resp.raise_for_status()
            data = resp.json()
            objects = data.get("Objects", [])
            if objects:
                return objects[0].get("Links", [])
            return []

    async def list_pins(self) -> list[str]:
        """List all pinned CIDs on the node."""
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(
                f"{self.api_url}/api/v0/pin/ls",
                params={"type": "recursive"},
            )
            resp.raise_for_status()
            keys = resp.json().get("Keys", {})
            return list(keys.keys())

    # ════════════════════════════════════════════════════
    #                   DIRECTORY
    # ════════════════════════════════════════════════════

    async def add_directory(self, dir_path: str) -> dict:
        """
        Add an entire directory to IPFS and pin it.
        Returns the root CID of the directory.
        """
        path = Path(dir_path)
        if not path.is_dir():
            raise ValueError(f"Not a directory: {dir_path}")

        files = []
        for file in path.rglob("*"):
            if file.is_file():
                rel = file.relative_to(path)
                files.append(
                    ("file", (str(rel), file.read_bytes()))
                )

        async with httpx.AsyncClient(timeout=300) as client:
            resp = await client.post(
                f"{self.api_url}/api/v0/add",
                files=files,
                params={
                    "pin": "true",
                    "wrap-with-directory": "true",
                    "quieter": "false",
                },
            )
            resp.raise_for_status()

        # Last line of NDJSON output is the directory root
        lines = resp.text.strip().split("\n")
        import json
        entries = [json.loads(line) for line in lines]
        # The root directory entry has an empty Name
        root = next((e for e in entries if e.get("Name") == ""), entries[-1])
        return {
            "cid": root["Hash"],
            "size": int(root.get("Size", 0)),
            "files": len(files),
        }

    def gateway_url_for(self, cid: str) -> str:
        """Build a gateway URL for a CID."""
        return f"{self.gateway_url}/ipfs/{cid}"


# Singleton
ipfs_service = IPFSService()
