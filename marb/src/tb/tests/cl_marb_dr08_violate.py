import cocotb
import pyuvm
from cocotb.handle import Force, Release
from cocotb.triggers import FallingEdge

from cl_marb_tb_base_test import cl_marb_tb_base_test
from cl_marb_timing_checker import cl_marb_timing_checker


@pyuvm.test(expect_fail=True)
class cl_marb_tb_dr08_violate_test(cl_marb_tb_base_test):

    async def run_phase(self):
        self.raise_objection()
        await super().run_phase()

        prod0 = self.sdt_prod0_if
        prod1 = self.sdt_prod1_if
        checker = cl_marb_timing_checker(
            cif_vifs=[prod0, prod1, self.sdt_prod2_if],
            mif_vif=self.sdt_cons_if,
        )

        await FallingEdge(prod0.clk)
        task = cocotb.start_soon(checker.single_ack_requirement())

        # DR08: At most one producer may receive an ACK per clock cycle.
        try:
            prod0.ack.value = Force(1)
            prod1.ack.value = Force(1)
            await FallingEdge(prod0.clk)
        finally:
            prod0.ack.value = Release()
            prod1.ack.value = Release()
            task.cancel()

        if checker.passed:
            raise RuntimeError("DR08 checker missed two simultaneous ACKs")

        assert checker.passed, "DR08: producer 0 and producer 1 ACKed together"
        self.drop_objection()