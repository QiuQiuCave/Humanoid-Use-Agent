"""Optional HUA-5P execution with the GEAR-SONIC G1 motion tracker."""


def check(model):
    from ..kitchen_eval import WARMUP
    from .controller import SonicPlant

    sim = SonicPlant(model)
    sim.hold(WARMUP // 20, trim=False)
    if sim.read()[0, 2] < 0.60:
        raise ValueError("SONIC standing check failed")
