"""Copy to user_flash_adapter.py and connect your unchanged physical calculator.

No FN/DT/PF/TAT formula is supplied here. Reusing existing engine validation and
intermediate outputs is mandatory. See docs/ORACLE_CONTRACT.md for the schema.
"""


class FlashAdapter:
    def describe(self):
        raise NotImplementedError(
            "Supply engine_id/version/evidence_level, documented variables/units/bounds, "
            "fixed pulse/temperature/retention conditions, 1 Å profile mapping, and "
            "pgm/ers/retention_e/retention_h/memory_window metric definitions. "
            "Do not copy the fixture's nonphysical bounds or units.")

    def validate(self, candidate, profile, conditions):
        raise NotImplementedError("Call existing thickness/N/trap/radius/pulse validation; return violation records")

    def evaluate(self, candidate, profile, conditions):
        raise NotImplementedError("Call the unchanged compact/TCAD oracle; return metrics, violations, and available raw intermediates with units")


def create():
    return FlashAdapter()
