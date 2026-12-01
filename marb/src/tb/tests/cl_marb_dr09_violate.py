import cocotb
import pyuvm
from cocotb.handle import Force, Release
from cocotb.triggers import ClockCycles, FallingEdge, Timer, with_timeout

from cl_marb_common import MarbMode
from cl_marb_tb_base_seq import cl_marb_tb_base_seq
from cl_marb_tb_base_test import cl_marb_tb_base_test
from uvc.sdt import AccessType


@pyuvm.test(expect_fail=True)
class cl_marb_tb_dr09_violate_test(cl_marb_tb_base_test):

    async def run_phase(self):
        self.raise_objection()
        await super().run_phase()

        seqr = self.marb_tb_env.virtual_sequencer
        prod0, prod1 = self.sdt_prod0_if, self.sdt_prod1_if
        mif = self.sdt_cons_if

        await seqr.write_ctrl_reg(enabled=False, mode=MarbMode.DYNAMIC)
        await seqr.write_dprio_reg(prio0=0xFF, prio1=0x10, prio2=0)
        await ClockCycles(mif.clk, seqr.cfg.dprio_reg_write_delay)

        stimulus = cl_marb_tb_base_seq("dr09_stimulus")
        write0 = stimulus.setup_prod_seq("write0", AccessType.WR, 0x10, 0xAA)
        write1 = stimulus.setup_prod_seq("write1", AccessType.WR, 0x20, 0xBB)
        task0 = cocotb.start_soon(write0.start(seqr.sdt_prod0_agent_sequencer))
        task1 = cocotb.start_soon(write1.start(seqr.sdt_prod1_agent_sequencer))

        async def wait_for_writes(*signals):
            while not all(str(signal.value) == "1" for signal in signals):
                await FallingEdge(mif.clk)

        try:
            await with_timeout(wait_for_writes(prod0.wr, prod1.wr), 10, "us")
            await seqr.write_ctrl_reg(enabled=True, mode=MarbMode.DYNAMIC)
            await with_timeout(wait_for_writes(mif.wr), 10, "us")
            await FallingEdge(mif.clk)
            await Timer(1, unit="step")

            if not self.marb_timing_check.passed:
                raise RuntimeError("Timing check failed before the forced ACK")

            # Keep the ACK and CRC timing aligned while changing the winner.
            signals = (
                (mif.ack, 1),
                (prod0.ack, 0),
                (prod1.ack, 1),
                (cocotb.top.crc_valid, 1),
            )
            try:
                for signal, value in signals:
                    signal.value = Force(value)
                await FallingEdge(mif.clk)
            finally:
                await Timer(1, unit="step")
                for signal, _ in signals:
                    signal.value = Release()
        finally:
            task0.cancel()
            task1.cancel()
            self.drop_objection()