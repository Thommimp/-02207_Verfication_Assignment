import cocotb
import pyuvm
from cocotb.handle import Force, Release
from cocotb.triggers import ClockCycles, Combine, ReadOnly, RisingEdge, Timer, with_timeout

from cl_marb_common import MarbMode
from cl_marb_tb_base_seq import cl_marb_tb_base_seq
from cl_marb_tb_base_test import cl_marb_tb_base_test
from uvc.sdt import AccessType, cl_sdt_single_zd_seq


@pyuvm.test(expect_fail=True)
class cl_marb_tb_dr09_violate_test(cl_marb_tb_base_test):

    async def run_phase(self):
        self.raise_objection()
        await super().run_phase()

        seqr = self.marb_tb_env.virtual_sequencer
        prod0, prod1 = self.sdt_prod0_if, self.sdt_prod1_if
        sdt = self.sdt_cons_if

        # Give producer 0 higher priority than producer 1.
        await seqr.write_ctrl_reg(enabled=False, mode=MarbMode.DYNAMIC)
        await seqr.write_dprio_reg(prio0=0xFF, prio1=0x10, prio2=0)
        await ClockCycles(sdt.clk, seqr.cfg.dprio_reg_write_delay)

        stimulus = cl_marb_tb_base_seq("dr09")
        write0 = stimulus.setup_prod_seq("write0", AccessType.WR, 0x10, 0xAA)
        write1 = stimulus.setup_prod_seq("write1", AccessType.WR, 0x20, 0xBB)
        task0 = cocotb.start_soon(write0.start(seqr.sdt_prod0_agent_sequencer))
        task1 = cocotb.start_soon(write1.start(seqr.sdt_prod1_agent_sequencer))

        try:
            # Let both writes become pending before enabling arbitration.
            await with_timeout(
                Combine(RisingEdge(prod0.wr), RisingEdge(prod1.wr)), 10, "us"
            )
            await seqr.write_ctrl_reg(enabled=True, mode=MarbMode.DYNAMIC)

            response = cl_sdt_single_zd_seq("response")
            response.randomize()
            response_task = cocotb.start_soon(
                response.start(seqr.sdt_cons_agent_sequencer)
            )

            try:
                # Give the ACK to producer 1 even though producer 0 should win.
                await with_timeout(RisingEdge(sdt.ack), 10, "us")
                prod0.ack.value = Force(0)
                prod1.ack.value = Force(1)
                await RisingEdge(sdt.clk)
                await ReadOnly()
            finally:
                # Release the ACKs in a writable simulation phase.
                await Timer(1, unit="step")
                prod0.ack.value = Release()
                prod1.ack.value = Release()
                response_task.cancel()
        finally:
            task0.cancel()
            task1.cancel()
            self.drop_objection()