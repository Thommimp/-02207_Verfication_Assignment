from uvc.sdt.cl_sdt_seq_item import cl_sdt_seq_item
import vsc
from pyuvm import uvm_sequence_item
class cl_marb_seq_item(cl_sdt_seq_item):
    def __init__(self, name="sdt_item2"):
        self.addr = None
        self.data = None  
    
    def calculate_checksum(self):
            polynomial = 0x07
            crc = 0x00

            payload = (
                self.addr.to_bytes(4, "big") +
                self.data.to_bytes(4, "big")
            )

            for byte in payload:
                crc ^= byte

                for _ in range(8):
                    if crc & 0x80:
                        crc = (crc << 1) ^ polynomial
                    else:
                        crc <<= 1

                    crc &= 0xFF

            return crc
    
    def __eq__(self, other) -> bool:
        # Defines how sequence items are compared
        if isinstance(other, cl_marb_seq_item):
            return self.access == other.access and self.addr == other.addr \
                and self.data == other.data and self.checksum == other.checksum
        return False

item = cl_marb_seq_item()

item.addr = 0xE6
item.data = 0x2D

print(hex(item.calculate_checksum()))