"""Loopback-only SOCKS5 CONNECT proxy for Firefox's public web traffic."""

import asyncio
import ipaddress
import socket
import struct

LOOPBACK = "127.0.0.1"
PORT = 3128
REPLY_ADDRESS = b"\x00\x01" + b"\x00" * 6


def public_address(address):
    ip = ipaddress.ip_address(address)
    return ip.is_global and not ip.is_multicast


async def connect_public(host, port):
    if port not in (80, 443):
        raise OSError("Unsupported destination port")

    addresses = await asyncio.get_running_loop().getaddrinfo(
        host, port, type=socket.SOCK_STREAM
    )
    if not addresses or any(not public_address(address[0]) for *_, address in addresses):
        raise OSError("Non-public destination")

    # Connect to the checked IP. Resolving the hostname again can reach a different address.
    for family, _, _, _, address in addresses:
        try:
            async with asyncio.timeout(3):
                return await asyncio.open_connection(address[0], port, family=family)
        except (OSError, TimeoutError):
            continue
    raise OSError("Unable to connect to a public address")


async def read_destination(reader):
    version, command, reserved, address_type = await reader.readexactly(4)
    if (version, command, reserved) != (5, 1, 0):
        raise ValueError("Only SOCKS5 CONNECT is supported")

    if address_type == 3:
        size = (await reader.readexactly(1))[0]
        host = (await reader.readexactly(size)).decode("ascii")
    elif address_type in (1, 4):
        size = 4 if address_type == 1 else 16
        host = str(ipaddress.ip_address(await reader.readexactly(size)))
    else:
        raise ValueError("Invalid address type")
    port = struct.unpack("!H", await reader.readexactly(2))[0]
    return host, port


async def relay(reader, writer):
    while data := await reader.read(65536):
        writer.write(data)
        await writer.drain()
    writer.write_eof()


async def handle(reader, writer):
    upstream_writer = None
    try:
        async with asyncio.timeout(10):
            version, count = await reader.readexactly(2)
            methods = await reader.readexactly(count)
            if version != 5 or 0 not in methods:
                return
            writer.write(b"\x05\x00")
            await writer.drain()
            host, port = await read_destination(reader)
            try:
                upstream_reader, upstream_writer = await connect_public(host, port)
            except OSError:
                writer.write(b"\x05\x02" + REPLY_ADDRESS)
                await writer.drain()
                return
            writer.write(b"\x05\x00" + REPLY_ADDRESS)
            await writer.drain()

        async with asyncio.TaskGroup() as tasks:
            tasks.create_task(relay(reader, upstream_writer))
            tasks.create_task(relay(upstream_reader, writer))
    except* (OSError, ValueError, TimeoutError, asyncio.IncompleteReadError):
        pass
    finally:
        if upstream_writer is not None:
            upstream_writer.close()
        writer.close()


async def start_proxy():
    connections = set()

    def accept(reader, writer):
        task = asyncio.create_task(handle(reader, writer))
        connections.add(task)
        task.add_done_callback(connections.discard)

    server = await asyncio.start_server(accept, LOOPBACK, PORT)

    async def close():
        server.close()
        await server.wait_closed()
        for task in connections:
            task.cancel()
        await asyncio.gather(*connections, return_exceptions=True)

    return close
