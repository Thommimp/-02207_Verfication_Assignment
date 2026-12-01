import pyuvm
from cocotb.handle import Force, Release
from cocotb.triggers import FallingEdge, Timer

from cl_marb_tb_base_test import cl_marb_tb_base_test


@pyuvm.test(expect_fail=True)
class cl_marb_tb_dr13_violate_test(cl_marb_tb_base_test):

    async def run_phase(self):
        self.raise_objection()
        await super().run_phase()

        mif = self.sdt_cons_if
        crc_valid = self.ssdt_cons_if.valid

        await FallingEdge(mif.clk)
        await Timer(1, unit="step")

        try:
            mif.ack.value = Force(0)
            crc_valid.value = Force(1)
            await FallingEdge(mif.clk)
        finally:
            await Timer(1, unit="step")
            crc_valid.value = Release()
            mif.ack.value = Release()
            self.drop_objection()