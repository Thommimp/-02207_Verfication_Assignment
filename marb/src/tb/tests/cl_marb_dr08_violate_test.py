import pyuvm
from cocotb.handle import Force, Release
from cocotb.triggers import FallingEdge, Timer

from cl_marb_tb_base_test import cl_marb_tb_base_test


@pyuvm.test(expect_fail=True)
class cl_marb_tb_dr08_violate_test(cl_marb_tb_base_test):

    async def run_phase(self):
        self.raise_objection()
        await super().run_phase()

        prod0 = self.sdt_prod0_if
        prod1 = self.sdt_prod1_if

        await FallingEdge(prod0.clk)
        await Timer(1, unit="step")

        try:
            # DR08: Force both ACKs high across the same rising edge.
            prod0.ack.value = Force(1)
            prod1.ack.value = Force(1)
            await FallingEdge(prod0.clk)
        finally:
            await Timer(1, unit="step")
            prod0.ack.value = Release()
            prod1.ack.value = Release()
            self.drop_objection()