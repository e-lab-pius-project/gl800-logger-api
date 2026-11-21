"""Read one GL800 sample through TCP or the measured USB bulk endpoints."""

import argparse
import json
import re
import socket
import struct
import time


COMMAND = b":MEAS:OUTP:ONE?\r\n"
TIMEOUT_SECONDS = 3


def read_sample(read, channels):
    if channels not in range(20, 201, 20):
        raise ValueError("channels must be 20..200 in steps of 20")

    def read_exact(size):
        result = bytearray()
        while len(result) < size:
            chunk = read(size - len(result))
            if not chunk:
                raise EOFError(f"response ended at {len(result)}/{size} bytes")
            result.extend(chunk)
        return result

    header = read_exact(8)
    expected = 2 * (channels + 11 + (channels + 15) // 16)
    if not re.fullmatch(rb"#6[0-9]{6}", header) or int(header[2:]) != expected:
        raise ValueError(f"invalid ONE response header {bytes(header)!r}, expected {expected} bytes")
    payload = read_exact(expected)
    return {
        "payload_bytes": len(payload),
        "analog_raw": struct.unpack_from(f">{channels}h", payload),
    }


def probe_lan(host, port, channels):
    with socket.create_connection((host, port), timeout=TIMEOUT_SECONDS) as connection:
        connection.sendall(COMMAND)
        deadline = time.monotonic() + TIMEOUT_SECONDS

        def read(size):
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("GL800 response deadline exceeded")
            connection.settimeout(remaining)
            return connection.recv(size)

        return read_sample(read, channels)


def probe_usb(channels):
    # shortcut: Linux bulk requests use measured descriptors, pending first Pi trial.
    import usb.core
    import usb.util

    devices = list(usb.core.find(find_all=True, idVendor=0x0B4D, idProduct=0x3000))
    if len(devices) != 1:
        raise ValueError(f"connect exactly one target USB device (found {len(devices)})")

    device = devices[0]
    try:
        config = device.get_active_configuration()
        interface = config[(0, 0)]
        if config.bConfigurationValue != 1 or interface.bInterfaceClass != 0xFF:
            raise ValueError("expected configuration 1 and vendor interface 0")
        endpoints = {ep.bEndpointAddress: ep for ep in interface}
        if any(addr not in endpoints or endpoints[addr].bmAttributes & 3 != 2 for addr in (1, 0x82)):
            raise ValueError("expected bulk endpoints 0x01 and 0x82")

        usb.util.claim_interface(device, 0)
        if endpoints[1].write(COMMAND, timeout=TIMEOUT_SECONDS * 1000) != len(COMMAND):
            raise OSError("short GL800 USB write")
        packet = endpoints[0x82]
        pending = bytearray()
        deadline = time.monotonic() + TIMEOUT_SECONDS

        def read(size):
            if not pending:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError("GL800 USB response deadline exceeded")
                # A USB transaction can return more than the frame parser wants.
                pending.extend(packet.read(packet.wMaxPacketSize, timeout=max(1, int(remaining * 1000))))
            chunk = pending[:size]
            del pending[:size]
            return chunk

        return read_sample(read, channels)
    finally:
        usb.util.dispose_resources(device)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="transport", required=True)
    lan = modes.add_parser("lan", help="TCP command port")
    lan.add_argument("host")
    lan.add_argument("--port", type=int, default=8023)
    usb = modes.add_parser("usb", help="experimental PyUSB direct connection")
    for mode in (lan, usb):
        mode.add_argument("--channels", type=int, choices=range(20, 201, 20), default=20)
    options = parser.parse_args()
    try:
        if options.transport == "lan":
            result = probe_lan(options.host, options.port, options.channels)
        else:
            result = probe_usb(options.channels)
    except (OSError, EOFError, ValueError, ImportError) as error:
        parser.exit(1, f"GL800: {error}\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
