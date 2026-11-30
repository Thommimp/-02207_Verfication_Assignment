from pyuvm import ConfigDB, uvm_scoreboard, uvm_tlm_analysis_fifo


class cl_marb_scb(uvm_scoreboard):
    """Scoreboard for Memory Arbiter"""

    def __init__(self, name, parent):
        super().__init__(name, parent)

        self.cfg = None

        # Fifos for connecting to UVC analysis ports
        self.consumer_fifo   = None
        self.ref_fifo        = None

        # Recording number of successes and failures
        self.success  = 0
        self.failure = 0


    def build_phase(self):
        self.logger.info("Start build_phase() -> Scoreboard")
        super().build_phase()

        # self.cfg = ConfigDB().get(
        #     context    = self,
        #     inst_name  = "",
        #     field_name = "cfg",
        # )

        self.consumer_fifo  = uvm_tlm_analysis_fifo(
            name   = "consumer_fifo",
            parent = self,
        )
        self.ref_fifo       = uvm_tlm_analysis_fifo(
            name   = "ref_fifo",
            parent = self,
        )

        self.logger.info("End build_phase() -> Scoreboard")

    async def run_phase(self):
        self.logger.info("Start run_phase() -> Scoreboard")
        await super().run_phase()

        # Starting data sample for each fifo

        while True:
            # Get items for queues
            self.consumer_item = await self.consumer_fifo.get()
            self.ref_item      = await self.ref_fifo.get()

            # Log items as they arrive (only in DEBUG level)
            self.log_items(self.consumer_item, self.ref_item)

            # Compare the items
            if (self.consumer_item == self.ref_item):
                self.success += 1
                self.logger.info(f"Items are identical: {self.consumer_item}")
            else:
                self.logger.error(f"Items not identical: \n \
                    {self.consumer_item}, \n \
                    {self.ref_item}")
                self.failure += 1

        self.logger.info("End run_phase() -> Scoreboard")

    def check_phase(self):
        super().check_phase()

        self.logger.info(f"Scoreboard found {self.success} successes and {self.failure} failures")
        assert self.failure == 0, f"the test found {self.failure} failed comparisons"

    def log_items(self, consumer_item, ref_model_item):
        """Print scoreboard items."""
        separator = "-" * 35

        self.logger.debug(separator)
        self.logger.debug(" | consumer_item | ref_model_item |")
        self.logger.debug(f" |   {consumer_item.data:4d}   |   {ref_model_item.data:4d}")
        self.logger.debug(separator)
        self.logger.debug(f" | {consumer_item}  |\n | {ref_model_item}  |")
        self.logger.debug(separator)


