from omega_omarchy.sim import GameSim

def _probe_controller_style_credits(sim, inp):
    sim.start_credits(return_scene="installer")
GameSim._step_installer = _probe_controller_style_credits
