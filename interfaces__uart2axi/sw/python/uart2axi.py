from enum import IntEnum

from fpga_modules.bus import Bus
from fpga_modules.utils import bytes2int, int2bytes
from serial import Serial


################################################################################
class ResponsePacketException(Exception):
    def __init__(self):
        self.message = 'Response packet has wrong ID. Must be 0 or 3'
        super().__init__(self.message)


class AxiResponseError(Exception):
    def __init__(self):
        self.message = 'Transaction ended with AXI response error'
        super().__init__(self.message)


################################################################################
class Uart2Axi(Bus):

    class PacketId(IntEnum):
        READ_ADDR = 2
        READ_RESP = 3
        WRITE_ADDR = 1
        WRITE_DATA = 4
        WRITE_RESP = 0

    def __init__(self, name, baud_rate, timeout=1.0):
        self.serial: Serial = Serial(name, baud_rate, timeout=timeout)

        self.start_byte = 0x7D
        self.stop_byte = 0x7E
        self.escape_byte = 0x7F

        self.axi_prot = 0
        self.axi_size = 0b010
        self.axi_burst = 0b01
        self.axi_cache = 0
        self.axi_lock = 0
        self.axi_id = 0

        self.bytes_per_beat = 2**self.axi_size

    ############################################################################
    def make_address_packet(self, packet_id: PacketId, address: int, length: int) -> bytes:
        val = (self.axi_id & 0x01) << 21 | (self.axi_lock & 0x01) << 20 | \
              (length - 1 & 0xFF) << 12 | (self.axi_cache & 0x0F) << 8 | \
              (self.axi_burst & 0x03) << 6 | (self.axi_size & 0x07) << 3 | \
              (self.axi_prot & 0x07) << 0
        # val += qos & 0xF << 25
        return bytes([packet_id]) + int2bytes(address, 4) + int2bytes(val, 4)

    def pack_data(self, packet_id: PacketId, data: bytes, offset: int) -> list[bytes]:
        bpb = self.bytes_per_beat

        # Realign data and pad it to a whole number of beats
        nof_beats = (offset + len(data) + bpb - 1) // bpb
        padding = nof_beats * bpb - offset - len(data)
        aligned = bytes(offset) + data + bytes(padding)

        # Create a packet for each data beat
        pkt_queue = []
        for beat in range(nof_beats):
            start = beat * bpb
            # One strobe bit per byte in this beat that carries real data
            axi_strb = 0
            for i in range(bpb):
                if offset <= start + i < offset + len(data):
                    axi_strb |= 1 << i
            axi_last = int(beat == nof_beats - 1)
            val = (axi_last & 0x01) << 4 | (axi_strb & 0x0F) << 0
            pkt_queue.append(bytes([packet_id]) + aligned[start:start + bpb] + int2bytes(val, 1))

        return pkt_queue

    def unpack_write_response(self, data: bytes) -> int:
        if not data or data[0] != self.PacketId.WRITE_RESP:
            raise ResponsePacketException()

        val = bytes2int(data[1:])
        axi_resp = (val >> 0) & 0x3
        # axi_id = (val >> 2) & 0x1
        return axi_resp

    def unpack_read_response(self, data: list[bytes]) -> tuple[bytes, int]:
        data_bytes = bytearray()
        axi_resp = 0
        for beat in data:
            if not beat or beat[0] != self.PacketId.READ_RESP:
                raise ResponsePacketException()

            data_bytes += beat[1:5]
            val = bytes2int(beat[5:6])
            axi_resp = (val >> 0) & 0x3
            # axi_last = (val >> 2) & 0x1
            # axi_id = (val >> 3) & 0xF
            # axi_user = (val >> 6) & 0xF
        return bytes(data_bytes), axi_resp

    ############################################################################
    def add_escape_chars(self, data_bytes: bytes) -> bytes:
        escaped = bytearray()
        for data_byte in data_bytes:
            if data_byte in (self.start_byte, self.stop_byte, self.escape_byte):
                escaped.append(self.escape_byte)
            escaped.append(data_byte)

        return bytes(escaped)

    def remove_escape_chars(self, data_bytes: bytes) -> bytes:
        unescaped = bytearray()
        prev_was_escape = False
        for data_byte in data_bytes:
            if data_byte == self.escape_byte and not prev_was_escape:
                prev_was_escape = True
            else:
                unescaped.append(data_byte)
                prev_was_escape = False

        return bytes(unescaped)

    def add_framing(self, data_bytes: bytes) -> bytes:
        return bytes([self.start_byte]) + data_bytes + bytes([self.stop_byte])

    ############################################################################
    def fetch_response(self, nof_packets: int=1) -> list[bytes]:
        resp_queue = []
        for _ in range(nof_packets):
            resp_pkt = bytearray()
            running = False
            while True:
                resp_byte = self.serial.read(1)
                if not resp_byte:
                    break
                byte = resp_byte[0]
                if byte == self.start_byte:
                    running = True
                if running:
                    resp_pkt.append(byte)
                if byte == self.stop_byte:
                    break
            resp_queue.append(bytes(resp_pkt))

        return resp_queue

    def start_transaction(self, pkt_queue: list[bytes], resp_length: int=1) -> list[bytes]:
        # Escape, frame and concatenate all packets
        pkt_bytes = b''.join(self.add_framing(self.add_escape_chars(pkt)) for pkt in pkt_queue)

        self.serial.write(pkt_bytes)

        # Fetch response packets, then remove framing and escape characters
        resp_queue = self.fetch_response(resp_length)
        return [self.remove_escape_chars(resp_pkt[1:-1]) for resp_pkt in resp_queue]

    ############################################################################
    def write(self, address: int, data: bytes | list[int]) -> None:
        data = bytes(data)
        pkt_queue = []

        offset = address % self.bytes_per_beat
        aligned_address = address - offset

        # Add write address packet to queue
        nof_packets = int((len(data)+offset-1) / self.bytes_per_beat) + 1
        addr_pkt = self.make_address_packet(self.PacketId.WRITE_ADDR, aligned_address, nof_packets)
        pkt_queue.append(addr_pkt)

        # Add write data packet to queue
        data_pkt = self.pack_data(self.PacketId.WRITE_DATA, data, offset)
        pkt_queue.extend(data_pkt)

        # Send pkt_queue and receive resp_queue
        resp_queue = self.start_transaction(pkt_queue)

        resp_pkt = resp_queue[0]
        resp = self.unpack_write_response(resp_pkt)
        if resp:
            raise AxiResponseError()

    def read(self, address: int, length: int) -> bytes:
        pkt_queue = []

        offset = address % self.bytes_per_beat
        aligned_address = address - offset

        # Add read address packet to queue
        nof_packets = int((length+offset-1) / self.bytes_per_beat) + 1
        addr_pkt = self.make_address_packet(self.PacketId.READ_ADDR, aligned_address, nof_packets)
        pkt_queue.append(addr_pkt)

        # Send pkt_queue and receive resp_queue
        resp_queue = self.start_transaction(pkt_queue, nof_packets)

        value, resp = self.unpack_read_response(resp_queue)
        value = value[offset:offset + length]

        if resp:
            raise AxiResponseError()
        return value
