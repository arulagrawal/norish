import asyncio
import socket
import unittest
from unittest.mock import AsyncMock, patch

from socks_proxy import connect_public


class PublicDestinationTest(unittest.IsolatedAsyncioTestCase):
    async def test_mixed_dns_answers_are_refused(self):
        loop = asyncio.get_running_loop()
        addresses = [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("8.8.8.8", 443)),
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 443)),
        ]
        with patch.object(loop, "getaddrinfo", AsyncMock(return_value=addresses)):
            with patch("asyncio.open_connection", new_callable=AsyncMock) as connect:
                with self.assertRaisesRegex(OSError, "Non-public"):
                    await connect_public("example.com", 443)
                connect.assert_not_awaited()

    async def test_connection_uses_the_validated_ip(self):
        loop = asyncio.get_running_loop()
        address = (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("8.8.8.8", 443))
        with patch.object(loop, "getaddrinfo", AsyncMock(return_value=[address])):
            with patch("asyncio.open_connection", new_callable=AsyncMock) as connect:
                await connect_public("example.com", 443)
                connect.assert_awaited_once_with("8.8.8.8", 443, family=socket.AF_INET)
