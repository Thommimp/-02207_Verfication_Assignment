import pyuvm
from cocotb.handle import Force, Release
from cocotb.triggers import FallingEdge, Timer

from cl_marb_tb_base_test import cl_marb_tb_base_test


@pyuvm.test(expect_fail=True)
class cl_marb_tb_dr10_violate_test(cl_marb_tb_base_test):

    async def run_phase(self):
        self.raise_objection()
        await super().run_phase()

        prod0 = self.sdt_prod0_if
        mif = self.sdt_cons_if

        await FallingEdge(mif.clk)
        await Timer(1, unit="step")
        try:
            mif.ack.value = Force(0)
            prod0.ack.value = Force(1)
            await FallingEdge(mif.clk)
        finally:
            await Timer(1, unit="step")
            prod0.ack.value = Release()
            mif.ack.value = Release()
            self.drop_objection()