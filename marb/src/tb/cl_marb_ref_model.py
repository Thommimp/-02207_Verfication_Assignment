
""" Saturation Filter Reference Model
"""

from pyuvm import uvm_analysis_port, uvm_subscriber


class cl_marb_ref_model(uvm_subscriber):
    """ Handler for Reference Model."""

    def __init__(self, name="cl_marb_ref_model", parent=None):
        super().__init__(name, parent)

        # Analysis port for sending ref model item
        self.analysis_port = uvm_analysis_port(
            name = f"{self.get_name()}_analysis_port",
            parent = self,
        )

    def write(self, item):
        # This is the write function of the analysis export from the uvm_subscriber
        self.logger.info(f"Ref. model recieved {item}")

        def calculate_checksum(self, addr, data):
                # Note: This is currently hardcoded for 8-bit data and address widths
                polynomial = 0x07 # based off of the SMBus 0b00000111 
                crc = 0x00

                payload = (addr << 8) | data

                for i in range(15, -1, -1):
                    bit = (payload >> i) & 1
                    feedback = ((crc >> 7) & 1) ^ bit

                    crc = (crc << 1) & 0xFF

                    if feedback:
                        crc ^= polynomial

                return crc

        output_item = item.clone()

        out_value = calculate_output(addr=item.addr, data=item.data)

        output_item.checksum = out_value

        self.logger.debug(f"Ref. model sending: {output_item}")
        self.analysis_port.write(output_item)


