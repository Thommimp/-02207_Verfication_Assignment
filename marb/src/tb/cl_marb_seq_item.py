from uvc.sdt.cl_sdt_seq_item import cl_sdt_seq_item
import vsc
from pyuvm import uvm_sequence_item
class cl_marb_seq_item(cl_sdt_seq_item):
    def __init__(self, name="cl_marb_seq_item"):
        super().__init__(name)
        self.addr = None
        self.data = None  
        self.checksum = None
        
    def __eq__(self, other) -> bool:
        # Defines how sequence items are compared
        if isinstance(other, cl_marb_seq_item):
            return self.access == other.access and self.addr == other.addr \
                and self.data == other.data and self.checksum == other.checksum
        return False

