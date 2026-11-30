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