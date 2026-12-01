import cocotb
from cocotb.triggers import ReadOnly, RisingEdge

from cl_marb_common import MarbMode




class cl_marb_timing_checker:

    def __init__(self, prod_vifs=None, sdt_vif=None, ssdt_vif=None, name="cl_marb_timing_checker"):
        self.name = name

        # Interfaces for the three producers, the SDT consumer, and the SSDT consumer.
        self.prod_vifs = prod_vifs
        self.sdt_vif = sdt_vif
        self.ssdt_vif = ssdt_vif

        self.reg_model = None
        self.passed = True

    def check_assertions(self):
        cocotb.start_soon(self.single_ack_requirement())
        cocotb.start_soon(self.ack_handshake_requirement())
        cocotb.start_soon(self.crc_ack_phase_requirement())
        cocotb.start_soon(self.highest_priority_requirement())

    @staticmethod
    def bit(sig):
        return str(sig.value) == "1"

    def prod_acks(self):
        return [self.bit(vif.ack) for vif in self.prod_vifs]

    def requesting(self):
        """Return the indices of producers currently driving rd or wr."""
        return [
            i for i, vif in enumerate(self.prod_vifs)
            if self.bit(vif.rd) or self.bit(vif.wr)
        ]

    def sdt_busy(self):
        return self.bit(self.sdt_vif.rd) or self.bit(self.sdt_vif.wr)

    def priorities(self):
        return (self.reg_model.prio0, self.reg_model.prio1, self.reg_model.prio2)

    def expected_winner(self, req):
        """Pick the highest-priority producer. Static mode and ties use index order."""
        if self.reg_model.mode == MarbMode.DYNAMIC:
            prio = [p or 0 for p in self.priorities()]
            return sorted(req, key=lambda i: (-prio[i], i))[0]
        return min(req)

    # DR08: At most one producer can receive an ACK per clock cycle.
    async def single_ack_requirement(self):
        while True:
            await RisingEdge(self.sdt_vif.clk)
            await ReadOnly()

            try:
                acks = self.prod_acks()
                assert sum(acks) <= 1, (
                    f"DR08: several producers received an ACK in the same cycle: {acks}"
                )
            except AssertionError as msg:
                self.passed = False
                print(msg)

    # DR10: The SDT consumer ACK and a producer ACK must occur in the same cycle.
    async def ack_handshake_requirement(self):
        while True:
            await RisingEdge(self.sdt_vif.clk)
            await ReadOnly()

            try:
                acks = self.prod_acks()
                sdt_ack = self.bit(self.sdt_vif.ack)
                assert any(acks) == sdt_ack, (
                    f"DR10: SDT consumer ACK was {int(sdt_ack)}, producer ACKs were {acks}"
                )
            except AssertionError as msg:
                self.passed = False
                print(msg)

    # DR13: CRC valid must be high exactly when the SDT consumer ACK is high.
    async def crc_ack_phase_requirement(self):
        while True:
            await RisingEdge(self.sdt_vif.clk)
            await ReadOnly()

            try:
                sdt_ack = self.bit(self.sdt_vif.ack)
                crc_valid = self.bit(self.ssdt_vif.valid)
                assert crc_valid == sdt_ack, (
                    f"DR13: crc_valid={int(crc_valid)}, sdt_ack={int(sdt_ack)}"
                )
            except AssertionError as msg:
                self.passed = False
                print(msg)

    # DR09: The SDT consumer serves the highest-priority requesting producer.
    async def highest_priority_requirement(self):
        previous_requests = []
        was_busy = False
        expected = None

        while True:
            await RisingEdge(self.sdt_vif.clk)
            await ReadOnly()

            busy = self.sdt_busy()

            # Pick the winner when a new SDT consumer request starts.
            if busy and not was_busy and self.reg_model.enable:
                # Use the producer requests sampled on the previous cycle.
                if previous_requests:
                    expected = self.expected_winner(previous_requests)
                else:
                    self.passed = False
                    print("DR09: SDT consumer request started with no pending producer request")

            # Check the saved winner when the SDT consumer acknowledges the request.
            if expected is not None and self.bit(self.sdt_vif.ack):
                # The expected producer must receive the ACK.
                if not self.prod_acks()[expected]:
                    self.passed = False
                    print(f"DR09: expected producer {expected} to receive the ACK")
                expected = None

            previous_requests = self.requesting()
            was_busy = busy