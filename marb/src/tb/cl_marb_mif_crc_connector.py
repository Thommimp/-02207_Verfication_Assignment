from pyuvm import uvm_component, uvm_analysis_port, uvm_tlm_analysis_fifo
from cl_marb_seq_item import cl_marb_seq_item

class cl_marb_mif_crc_connector(uvm_component):
    def __init__(self, name, parent=None):
        super().__init__(name, parent)
        self.mif_fifo = None
        self.crc_fifo = None
        self.analysis_port = None

    def build_phase(self):
        self.mif_fifo = uvm_tlm_analysis_fifo("mif_fifo", self)
        self.crc_fifo = uvm_tlm_analysis_fifo("crc_fifo", self)
        self.analysis_port = uvm_analysis_port("analysis_port", self)

    async def run_phase(self):
        while(True):
            # Get items from queues
            mif = await self.mif_fifo.get()
            checksum = await self.crc_fifo.get()

            item = cl_marb_seq_item.create("mif_crc_item")

            item.access = int(mif.access)
            item.addr = int(mif.addr)
            item.data = int(mif.data)
            item.checksum  = int(checksum.data)

            self.analysis_port.write(item)


