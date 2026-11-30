import cocotb
from cocotb.triggers import ReadOnly, RisingEdge

from cl_marb_common import MarbMode

SORT_CYCLES = 6   # spec: internal priority update takes 6 clock cycles (DR07)


class cl_marb_timing_checker:

    def __init__(self, cif_vifs = None, mif_vif = None, name = "cl_marb_timing_checker"):

        self.name = name

        # Handles to the 3 CIFs (producers) and the MIF (consumer)
        self.cif_vifs = cif_vifs
        self.mif_vif  = mif_vif

        # Register model mirror, set in the env connect_phase
        self.reg_model = None

        # Set as false if any assertion fail
        self.passed = True

    def check_assertions(self):
        cocotb.start_soon(self.single_ack_requirement())
        cocotb.start_soon(self.ack_handshake_requirement())
        cocotb.start_soon(self.crc_ack_phase_requirement())
        cocotb.start_soon(self.disabled_arbiter_requirement())
        cocotb.start_soon(self.priority_change_requirement())
        cocotb.start_soon(self.sorting_finished_requirement())
        cocotb.start_soon(self.highest_priority_requirement())

    # Some helper methods
    @staticmethod
    def bit(sig):
        return str(sig.value) == "1"

    def in_reset(self):
        return self.bit(self.mif_vif.rst)

    def cif_acks(self):
        return [self.bit(v.ack) for v in self.cif_vifs]

    def requesting(self):
        """Indices of the CIFs currently driving rd or wr."""
        return [i for i, v in enumerate(self.cif_vifs) if self.bit(v.rd) or self.bit(v.wr)]

    def mif_busy(self):
        return self.bit(self.mif_vif.rd) or self.bit(self.mif_vif.wr)

    def priorities(self):
        return (self.reg_model.prio0, self.reg_model.prio1, self.reg_model.prio2)

    def expected_winner(self, req):
        """Highest priority requesting CIF; ties and static mode -> lowest index."""
        if self.reg_model.mode == MarbMode.DYNAMIC:
            prio = [p or 0 for p in self.priorities()]
            return sorted(req, key=lambda i: (-prio[i], i))[0]
        return min(req)

    # Assertions

    #(DR08): Two or more CIFs cannot be acked in the same clock cycle
    async def single_ack_requirement(self):
        while True:
            await RisingEdge(self.mif_vif.clk)
            await ReadOnly()

            try:
                acks = self.cif_acks()
                assert sum(acks) <= 1, \
                    f"DR08: several CIFs acked in the same cycle: {acks}"
            except AssertionError as msg:
                self.passed = False
                print(msg)

    #(DR10): A CIF is acked only together with the MIF ack, and every MIF ack acks a CIF
    async def ack_handshake_requirement(self):
        while True:
            await RisingEdge(self.mif_vif.clk)
            await ReadOnly()

            try:
                acks  = self.cif_acks()
                m_ack = self.bit(self.mif_vif.ack)
                assert any(acks) == m_ack, \
                    f"DR10: m_ack was {int(m_ack)} but CIF acks were {acks}"
            except AssertionError as msg:
                self.passed = False
                print(msg)

    #(DR13): The CRC is broadcast (crc_valid high) exactly in the MIF ack phase
    async def crc_ack_phase_requirement(self):
        while True:
            await RisingEdge(self.mif_vif.clk)
            await ReadOnly()

            try:
                m_ack = self.bit(self.mif_vif.ack)
                assert self.bit(cocotb.top.crc_valid) == m_ack, \
                    f"DR13: crc_valid was {cocotb.top.crc_valid.value} but m_ack was {int(m_ack)}"
            except AssertionError as msg:
                self.passed = False
                print(msg)

    #(Enable): No new MIF request may start while the arbiter is disabled
    async def disabled_arbiter_requirement(self):
        prev_busy = False
        while True:
            await RisingEdge(self.mif_vif.clk)
            await ReadOnly()

            try:
                busy = self.mif_busy()
                if busy and not prev_busy and not self.in_reset():
                    assert self.reg_model.enable, \
                        "ENABLE: MIF request started while the arbiter was disabled"
            except AssertionError as msg:
                self.passed = False
                print(msg)
            finally:
                prev_busy = busy

    #(DR06): The dynamic priorities may only change while the arbiter is disabled
    async def priority_change_requirement(self):
        prev_prio = None
        while True:
            await RisingEdge(self.mif_vif.clk)
            await ReadOnly()

            try:
                prio = self.priorities()
                if prev_prio is not None and prio != prev_prio:
                    assert not self.reg_model.enable, \
                        f"DR06: priorities changed while enabled: {prev_prio} -> {prio}"
            except AssertionError as msg:
                self.passed = False
                print(msg)
            finally:
                prev_prio = prio

    #(DR07): No arbitration within the sorting window after a change in dynamic mode
    async def sorting_finished_requirement(self):
        prev_cfg  = None
        prev_busy = False
        cycles_since_sort = SORT_CYCLES
        while True:
            await RisingEdge(self.mif_vif.clk)
            await ReadOnly()

            try:
                cfg  = (self.reg_model.mode,) + self.priorities()
                busy = self.mif_busy()

                # restart the window on any change that lands in dynamic mode
                if prev_cfg is not None and cfg != prev_cfg and self.reg_model.mode == MarbMode.DYNAMIC:
                    cycles_since_sort = 0
                else:
                    cycles_since_sort += 1

                if busy and not prev_busy and not self.in_reset():
                    assert cycles_since_sort > SORT_CYCLES, \
                        f"DR07: arbitration {cycles_since_sort} cycles after a priority change (< {SORT_CYCLES})"
            except AssertionError as msg:
                self.passed = False
                print(msg)
            finally:
                prev_cfg, prev_busy = cfg, busy

    #(DR09): The MIF serves the requesting CIF with the highest priority
    async def highest_priority_requirement(self):
        prev_req, prev_busy = [], False
        pending_winner, req_at_decision = None, []
        while True:
            await RisingEdge(self.mif_vif.clk)
            await ReadOnly()

            try:
                if self.in_reset():
                    pending_winner = None
                    continue

                busy  = self.mif_busy()
                m_ack = self.bit(self.mif_vif.ack)

                # new MIF request: the arbiter decided on last cycle's requests
                if busy and not prev_busy and self.reg_model.enable:
                    assert prev_req, "DR09: MIF request started but no CIF was requesting"
                    pending_winner  = self.expected_winner(prev_req)
                    req_at_decision = prev_req

                # on the ack: the served CIF must be the expected winner
                if m_ack and pending_winner is not None:
                    acks   = self.cif_acks()
                    served = acks.index(True) if any(acks) else None
                    expected, pending_winner = pending_winner, None
                    assert served == expected, \
                        f"DR09: served CIF{served}, expected CIF{expected} " \
                        f"(requests={req_at_decision}, mode={self.reg_model.mode}, prio={self.priorities()})"
            except AssertionError as msg:
                self.passed = False
                print(msg)
            finally:
                prev_req, prev_busy = self.requesting(), self.mif_busy()